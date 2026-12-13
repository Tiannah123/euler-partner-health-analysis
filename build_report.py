"""Build a single, self-contained HTML report (charts embedded) from output/results.json."""
import base64
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
R = json.load(open(os.path.join(OUT, "results.json")))


def img(name):
    b = base64.b64encode(open(os.path.join(OUT, name), "rb").read()).decode()
    return f'<img src="data:image/png;base64,{b}" alt="{html.escape(name)}">'


f = R["funnel"]
t = R["ttfd"]
b2 = R["band_v2"]
deal_ret = [v[1] for k, v in t.items() if not k.startswith("4")]
no_deal = [v for k, v in t.items() if k.startswith("4")][0]
red_arr = R["upcoming_arr"]["Red (<40)"]
total_upcoming = sum(R["upcoming_arr"].values())
leak = f["Invited first partner"][1] - f["First deal registered"][1]

rows = "".join(
    f"<tr><td>{r['customer_id']}</td><td>{r['plan']}</td><td>${r['arr']:,.0f}</td>"
    f"<td>{r['score']:.0f}</td><td>{html.escape(r['main_risk'])}</td></tr>" for r in R["at_risk"][:8])
w1, w2 = R["weights_v1"], R["weights_v2"]
names = {"partner_activity": "Partner activity", "product_adoption": "Product adoption",
         "value_delivered": "Value delivered", "relationship": "Relationship"}
wrows = "".join(f"<tr><td>{names[k]}</td><td>{w1[k]*100:.0f}%</td><td>{w2[k]*100:.0f}%</td></tr>" for k in w1)

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Partner Program Health: a customer health model for a PRM business</title>
<style>
 :root {{ --ink:#1d2433; --muted:#5b6475; --line:#e3e6ec; --accent:#2B4C7E; --bg:#fbfbfd; }}
 * {{ box-sizing:border-box; }}
 body {{ margin:0; font-family: -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif; color:var(--ink); background:var(--bg); line-height:1.55; }}
 main {{ max-width: 860px; margin: 0 auto; padding: 40px 24px 64px; }}
 h1 {{ font-size: 30px; line-height:1.2; margin: 0 0 8px; }}
 h2 {{ font-size: 21px; margin: 40px 0 10px; padding-top: 8px; border-top: 1px solid var(--line); }}
 h3 {{ font-size: 16px; margin: 20px 0 6px; }}
 .sub {{ color: var(--muted); margin: 0 0 18px; }}
 .note {{ background:#fff7e6; border:1px solid #f3dfb3; border-radius:8px; padding:10px 14px; font-size:14px; }}
 .kpis {{ display:grid; grid-template-columns: repeat(4, 1fr); gap:12px; margin: 22px 0; }}
 .kpi {{ background:#fff; border:1px solid var(--line); border-radius:10px; padding:14px; }}
 .kpi b {{ display:block; font-size: 26px; color: var(--accent); }}
 .kpi span {{ font-size: 13px; color: var(--muted); }}
 img {{ width:100%; height:auto; background:#fff; border:1px solid var(--line); border-radius:10px; margin: 8px 0 4px; }}
 .rec {{ background:#fff; border:1px solid var(--line); border-left: 4px solid var(--accent); border-radius:8px; padding: 12px 16px; margin: 12px 0; }}
 .rec b {{ display:block; margin-bottom: 4px; }}
 table {{ border-collapse: collapse; width:100%; background:#fff; font-size:14px; margin: 8px 0; }}
 th, td {{ text-align:left; padding: 7px 10px; border-bottom: 1px solid var(--line); }}
 th {{ background:#f2f4f8; }}
 code, pre {{ font-family: Consolas, Menlo, monospace; font-size: 13px; }}
 pre {{ background:#0f172a; color:#e2e8f0; padding: 14px; border-radius:8px; overflow-x:auto; }}
 footer {{ margin-top: 40px; color: var(--muted); font-size: 14px; }}
 @media (max-width: 640px) {{ .kpis {{ grid-template-columns: repeat(2, 1fr); }} }}
</style></head><body><main>

<h1>Partner Program Health: a customer health model for a PRM business</h1>
<p class="sub">By Jesutofunmi Ajobo, Data Analyst · Built for EULER's first Data Analyst role · December 2026</p>
<p class="note"><b>About the data:</b> EULER's data is private, so this uses a realistic <b>simulated</b> dataset of
{R['customers']} B2B customers and {R['usage_rows']:,} customer-months, shaped around the partner lifecycle a PRM product
supports (connect CRM, invite partners, register deals, pay partners). The numbers below show what the method finds, not
facts about EULER. On real data the steps stay the same; the numbers and weights change.</p>

<div class="kpis">
 <div class="kpi"><b>{R['nrr']:.0f}%</b><span>Net revenue retention (trailing 12 months)</span></div>
 <div class="kpi"><b>{R['grr']:.0f}%</b><span>Gross revenue retention</span></div>
 <div class="kpi"><b>{f['First deal registered'][1]:.0f}%</b><span>of customers ever register a partner deal</span></div>
 <div class="kpi"><b>{b2['Red (<40)'][1]:.0f}% vs {b2['Green (70+)'][1]:.0f}%</b><span>churn rate, red vs green health</span></div>
</div>

<h2>1. The question</h2>
<p>For a PRM company, a customer gets value only when its partners bring in revenue. So the questions a first data
analyst should answer are: which customers are getting that value, which are quietly drifting, how early can we tell,
and what should Customer Success do about each one?</p>

<h2>2. Revenue retention</h2>
{img('1_retention.png')}
<p>NRR is {R['nrr']:.0f}% and GRR is {R['grr']:.0f}%, with {R['logo_retention']:.0f}% of customers still paying after 12
months. Because GRR sits well below NRR, expansion is covering for churn. <b>Reducing churn is the bigger lever.</b></p>

<h2>3. Where customers stall</h2>
{img('2_funnel.png')}
<p>The largest drop is between inviting partners ({f['Invited first partner'][1]:.0f}%) and the first registered deal
({f['First deal registered'][1]:.0f}%): <b>{leak:.0f} points of customers set up a program but never see a partner deal.</b></p>
{img('3_time_to_first_deal.png')}
<p>That matters for renewals. Customers with no partner deal renewed {no_deal[1]:.0f}% of the time at their first renewal
(n={no_deal[0]}), against {min(deal_ret):.0f} to {max(deal_ret):.0f}% for customers who got at least one deal.
<b>The first partner deal is the activation moment.</b></p>

<h2>4. A health score that warns early</h2>
<p>Four components, each ranked within the customer's plan so a Starter account is compared with other Starter accounts,
measured 2 to 4 months <i>before</i> each renewal. Across {R['renewal_decisions']} past renewals, I scored every
account, compared the score with what actually happened, then adjusted the weights to fit the outcomes.</p>
<table><tr><th>Component</th><th>Starting weight (my assumption)</th><th>Calibrated on outcomes</th></tr>{wrows}</table>
{img('4_backtest.png')}
<p>Red accounts churned {b2['Red (<40)'][1]:.0f}% of the time and green accounts {b2['Green (70+)'][1]:.0f}%. The score
ranks a churning account below a renewing one {R['auc_v2']*100:.0f}% of the time (AUC {R['auc_v2']:.2f}, up from
{R['auc_v1']:.2f} with my starting weights). Calibration moved weight toward <b>product adoption and relationship signals
(support tickets, seats)</b>, a reminder to let the data set the weights rather than intuition.</p>

<h2>5. What to act on this quarter</h2>
{img('5_arr_at_risk.png')}
<p>${red_arr/1000:,.0f}K of the ${total_upcoming/1000:,.0f}K renewing in the next 90 days sits with red accounts. Each one
comes with the reason it scored low, so Customer Success knows what conversation to have:</p>
<table><tr><th>Account</th><th>Plan</th><th>ARR</th><th>Health</th><th>Main risk</th></tr>{rows}</table>

<h2>6. Recommendations</h2>
<div class="rec"><b>Make "first partner deal within 90 days" the activation goal.</b>
Track it for every new customer and build an onboarding play (and in-product nudges) for accounts that invite partners
but have no deal by day 60.</div>
<div class="rec"><b>Run a weekly red-account review with Customer Success.</b>
Start with the ${red_arr/1000:,.0f}K of red ARR renewing in the next 90 days, using the main-risk column to choose the
action: partner enablement, product training, payout setup, or executive outreach.</div>
<div class="rec"><b>Watch for champion loss.</b> Falling seats and rising support tickets carried more signal than
expected. Alert CS when an account loses an admin seat or tickets jump.</div>
<div class="rec"><b>Report NRR and GRR monthly, side by side.</b> The gap between them shows how much expansion is hiding
churn, and keeps the team focused on the metric that moves the business.</div>

<h2>7. How it's built</h2>
<p>Python generates the data; <b>SQL in DuckDB</b> builds monthly ARR, retention, the activation funnel and the health
features; Python back-tests and calibrates the score and draws the charts. Example: trailing-12-month NRR and GRR.</p>
<pre>SELECT month,
       SUM(end_arr) / SUM(start_arr)                   AS nrr,
       SUM(LEAST(end_arr, start_arr)) / SUM(start_arr) AS grr
FROM pairs              -- each customer's ARR 12 months ago vs now
GROUP BY month;</pre>

<h2>8. With EULER's real data, my first 90 days</h2>
<p><b>Days 1-30:</b> audit product usage and billing data, fix what doesn't match, and agree one definition per metric
with department heads. <b>Days 31-60:</b> ship NRR, GRR and renewal reporting and the activation funnel, and share early
findings before they're perfect. <b>Days 61-90:</b> launch health score v1 with Customer Success, back-test it on past
renewals, and review red accounts weekly.</p>

<footer>Jesutofunmi Ajobo · ajobotofunmi@gmail.com · linkedin.com/in/jesutofunmi-ajobo · github.com/Tiannah123</footer>
</main></body></html>"""

for name in ("report.html", "index.html"):  # index.html is what GitHub Pages serves
    open(os.path.join(HERE, name), "w", encoding="utf-8").write(page)
print("report.html written", len(page))
