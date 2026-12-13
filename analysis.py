"""
Run the SQL models, build the health score, back-test it against real renewal outcomes in the
data, and save the numbers and charts the report uses.
"""
import json
import os

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, SQL, OUT = (os.path.join(HERE, p) for p in ("data", "sql", "output"))
os.makedirs(OUT, exist_ok=True)

con = duckdb.connect()
for t in ("customers", "monthly_usage", "subscription_events"):
    con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv_auto('{os.path.join(DATA, t + '.csv')}', all_varchar=false)")
# keep months as text 'YYYY-MM'
for t, cols in {"customers": ["signup_month", "crm_connected_month", "first_partner_invited_month",
                              "first_deal_month", "first_payout_month"],
                "monthly_usage": ["month"], "subscription_events": ["month"]}.items():
    for c in cols:
        con.execute(f"ALTER TABLE {t} ALTER {c} TYPE VARCHAR")
        con.execute(f"UPDATE {t} SET {c} = strftime(strptime({c}, '%Y-%m-%d'), '%Y-%m') WHERE {c} LIKE '____-__-__'")

for f in sorted(os.listdir(SQL)):
    con.execute(open(os.path.join(SQL, f), encoding="utf-8").read())

ret = con.execute("SELECT * FROM retention_monthly").df()
funnel = con.execute("SELECT * FROM activation_funnel").df()
ttfd = con.execute("SELECT * FROM retention_by_time_to_first_deal").df()
feat = con.execute("SELECT * FROM renewal_features").df()

COMP = ["partner_activity", "product_adoption", "value_delivered", "relationship"]
W1 = np.array([0.35, 0.25, 0.25, 0.15])


def auc(score, y_churn):
    """Probability a churned account scores lower than a retained one (higher = better early warning)."""
    s = pd.Series(score).rank().values
    pos = y_churn.astype(bool)
    n1, n0 = pos.sum(), (~pos).sum()
    return 1 - (s[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def band(s):
    return np.where(s >= 70, "Green (70+)", np.where(s >= 40, "Yellow (40-69)", "Red (<40)"))


X = feat[COMP].values / 100
y = feat["churned"].values.astype(float)
feat["score_v1"] = X @ W1 * 100
feat["band_v1"] = band(feat["score_v1"])

# Calibrate: simple logistic regression (no extra libraries), then turn coefficients into weights
Xs = (X - X.mean(0)) / X.std(0)
w, b = np.zeros(4), 0.0
for _ in range(4000):
    p = 1 / (1 + np.exp(-(Xs @ w + b)))
    g = p - y
    w -= 0.1 * (Xs.T @ g / len(y) + 0.01 * w)
    b -= 0.1 * g.mean()
raw = np.clip(-w / X.std(0), 0, None)          # protective effect of each component
W2 = raw / raw.sum()
feat["score_v2"] = X @ W2 * 100
lo, hi = np.percentile(feat["score_v2"], [2, 98])
feat["score_v2"] = np.clip((feat["score_v2"] - lo) / (hi - lo) * 100, 0, 100)
feat["band_v2"] = band(feat["score_v2"])

by_band = (feat.groupby("band_v2").agg(renewals=("churned", "size"), churn_rate=("churned", "mean"))
           .reindex(["Green (70+)", "Yellow (40-69)", "Red (<40)"]).reset_index())
by_band_v1 = (feat.groupby("band_v1").agg(renewals=("churned", "size"), churn_rate=("churned", "mean"))
              .reindex(["Green (70+)", "Yellow (40-69)", "Red (<40)"]).reset_index())

# Score today's customers whose renewal falls in the next 90 days (Dec 2026 - Feb 2027)
cur = con.execute("""
WITH active AS (
    SELECT customer_id, plan FROM arr_by_month WHERE month = '2026-11' AND arr > 0
),
nxt AS (
    SELECT a.customer_id, a.plan, c.stripe_connected,
           (SELECT arr FROM arr_by_month x WHERE x.customer_id = a.customer_id AND x.month = '2026-11') AS arr,
           c.signup_month
    FROM active a JOIN customers c USING (customer_id)
    WHERE (CAST(substr(c.signup_month, 6, 2) AS INT) IN (12, 1, 2))
),
w AS (
    SELECT n.*, AVG(u.active_partners) ap, AVG(u.deals_registered + u.referrals_submitted) dr,
           AVG(u.admin_logins) lg, AVG(u.ai_agent_runs) ai, AVG(u.payouts_processed) po,
           AVG(u.partner_sourced_revenue) pr, AVG(u.support_tickets) tk, AVG(u.active_seats) st
    FROM nxt n JOIN monthly_usage u USING (customer_id)
    WHERE u.month BETWEEN '2026-09' AND '2026-11'
    GROUP BY ALL
)
SELECT *,
  100*(0.5*PERCENT_RANK() OVER (PARTITION BY plan ORDER BY ap) + 0.5*PERCENT_RANK() OVER (PARTITION BY plan ORDER BY dr)) partner_activity,
  100*(0.6*PERCENT_RANK() OVER (PARTITION BY plan ORDER BY lg) + 0.4*PERCENT_RANK() OVER (PARTITION BY plan ORDER BY ai)) product_adoption,
  100*(0.5*PERCENT_RANK() OVER (PARTITION BY plan ORDER BY po) + 0.3*PERCENT_RANK() OVER (PARTITION BY plan ORDER BY pr)
       + 0.2*CASE WHEN stripe_connected THEN 1 ELSE 0 END) value_delivered,
  100*(0.7*(1-PERCENT_RANK() OVER (PARTITION BY plan ORDER BY tk)) + 0.3*PERCENT_RANK() OVER (PARTITION BY plan ORDER BY st)) relationship
FROM w
""").df()
cur["score"] = np.clip(((cur[COMP].values / 100) @ W2 * 100 - lo) / (hi - lo) * 100, 0, 100)
cur["band"] = band(cur["score"])
LABEL = {"partner_activity": "Few active partners / deals", "product_adoption": "Low product usage",
         "value_delivered": "No payouts or partner revenue", "relationship": "Many support tickets / fewer seats"}
cur["main_risk"] = cur[COMP].idxmin(axis=1).map(LABEL)
at_risk = cur[cur["band"] != "Green (70+)"].sort_values(["score", "arr"], ascending=[True, False])
arr_upcoming = cur.groupby("band")["arr"].sum().reindex(["Green (70+)", "Yellow (40-69)", "Red (<40)"]).fillna(0)

# ---------- charts ----------
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False})
BLUE, TEAL, RED, AMBER, GREEN, GREY = "#2B4C7E", "#2A9D8F", "#C8553D", "#E9A23B", "#3A9D5D", "#8A8F98"

fig, ax = plt.subplots(figsize=(7.2, 3.4))
ax.plot(ret["month"], ret["nrr"] * 100, color=BLUE, lw=2.2, label="Net revenue retention (NRR)")
ax.plot(ret["month"], ret["grr"] * 100, color=TEAL, lw=2.2, label="Gross revenue retention (GRR)")
ax.axhline(100, color=GREY, lw=0.8, ls="--")
ax.set_ylabel("% of ARR kept after 12 months"); ax.legend(frameon=False, loc="upper left"); ax.set_ylim(60, 108)
ax.tick_params(axis="x", rotation=45); ax.set_title("Revenue retention, trailing 12 months", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "1_retention.png"), dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(7.2, 3.2))
ax.barh(funnel["step"][::-1], funnel["share_of_signups"][::-1] * 100, color=BLUE)
for i, (v, n) in enumerate(zip(funnel["share_of_signups"][::-1] * 100, funnel["customers"][::-1])):
    ax.text(v + 1, i, f"{v:.0f}%  ({n})", va="center")
ax.set_xlim(0, 115); ax.set_xlabel("% of customers who signed up")
ax.set_title("Where customers stall in the partner lifecycle", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "2_funnel.png"), dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(7.2, 3.2))
lab = [s.split(". ", 1)[1].replace("First deal ", "First deal\n").replace("No partner ", "No partner\n") for s in ttfd["time_to_first_deal"]]
cols = [GREEN, TEAL, AMBER, RED][:len(lab)]
ax.bar(lab, ttfd["first_renewal_retention"] * 100, color=cols)
for i, (v, n) in enumerate(zip(ttfd["first_renewal_retention"] * 100, ttfd["customers"])):
    ax.text(i, v + 1.5, f"{v:.0f}%\n(n={n})", ha="center")
ax.set_ylim(0, 115); ax.set_ylabel("Renewed at first renewal (%)")
ax.set_title("Customers who never get a partner deal churn far more often", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "3_time_to_first_deal.png"), dpi=160); plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(7.4, 3.2), sharey=True)
for ax, df, t in ((axs[0], by_band_v1, "v1: starting weights"), (axs[1], by_band, "v2: calibrated weights")):
    ax.bar(["Green", "Yellow", "Red"], df["churn_rate"] * 100, color=[GREEN, AMBER, RED])
    for i, (v, n) in enumerate(zip(df["churn_rate"] * 100, df["renewals"])):
        ax.text(i, v + 1.5, f"{v:.0f}%\n(n={int(n)})", ha="center")
    ax.set_title(t, fontsize=10)
axs[0].set_ylabel("Churned at renewal (%)"); axs[0].set_ylim(0, 100)
fig.suptitle("Health score measured 2-4 months before renewal vs what happened", x=0.02, ha="left", fontweight="bold")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "4_backtest.png"), dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(7.2, 2.8))
ax.barh(["Green", "Yellow", "Red"][::-1], arr_upcoming.values[::-1] / 1000, color=[RED, AMBER, GREEN])
for i, v in enumerate(arr_upcoming.values[::-1] / 1000):
    ax.text(v + 2, i, f"${v:,.0f}K", va="center")
ax.set_xlabel("ARR renewing Dec 2026 - Feb 2027 ($K)")
ax.set_title("ARR up for renewal in the next 90 days, by health", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "5_arr_at_risk.png"), dpi=160); plt.close(fig)

latest = ret.iloc[-1]
results = dict(
    customers=int(con.execute("SELECT COUNT(*) FROM customers").fetchone()[0]),
    usage_rows=int(con.execute("SELECT COUNT(*) FROM monthly_usage").fetchone()[0]),
    renewal_decisions=int(len(feat)),
    latest_month=latest["month"], nrr=round(latest["nrr"] * 100, 1), grr=round(latest["grr"] * 100, 1),
    logo_retention=round(latest["logo_retention"] * 100, 1),
    funnel={r.step: [int(r.customers), round(r.share_of_signups * 100, 1)] for r in funnel.itertuples()},
    ttfd={r.time_to_first_deal: [int(r.customers), round(r.first_renewal_retention * 100, 1)] for r in ttfd.itertuples()},
    weights_v1=dict(zip(COMP, W1.round(2).tolist())), weights_v2=dict(zip(COMP, W2.round(2).tolist())),
    auc_v1=round(auc(feat["score_v1"].values, y), 3), auc_v2=round(auc(feat["score_v2"].values, y), 3),
    band_v1={r.band_v1: [int(r.renewals), round(r.churn_rate * 100, 1)] for r in by_band_v1.itertuples()},
    band_v2={r.band_v2: [int(r.renewals), round(r.churn_rate * 100, 1)] for r in by_band.itertuples()},
    upcoming_customers=int(len(cur)), upcoming_arr={k: float(v) for k, v in arr_upcoming.items()},
    at_risk=at_risk[["customer_id", "plan", "arr", "score", "band", "main_risk"]].head(10).round(0).to_dict("records"),
)
json.dump(results, open(os.path.join(OUT, "results.json"), "w"), indent=2, default=str)
at_risk[["customer_id", "plan", "arr", "score", "band", "main_risk"]].round(0).to_csv(
    os.path.join(OUT, "at_risk_next_90_days.csv"), index=False)
print(json.dumps(results, indent=1, default=str))
