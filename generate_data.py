"""
Generate a realistic, fully synthetic dataset for a B2B partner relationship management (PRM) SaaS.

Nothing here is real customer data. The shape of the data follows the partner lifecycle a PRM
product supports (connect CRM -> invite partners -> partner registers a deal -> partner gets paid),
so the analysis can show how customer health would be measured on real product data.

Outputs (CSV, in ./data):
  customers.csv          one row per customer account
  monthly_usage.csv      one row per customer per active month
  subscription_events.csv  new / renewal / expansion / contraction / churn events with ARR
"""
import os
import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
OUT = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(OUT, exist_ok=True)

N_CUSTOMERS = 420
FIRST_SIGNUP = pd.Period("2024-01", "M")
LAST_SIGNUP = pd.Period("2025-12", "M")
END = pd.Period("2026-11", "M")

PLANS = {
    #            share, arr_mean, partner_cap
    "Starter":    (0.45, 6_000, 15),
    "Growth":     (0.40, 18_000, 45),
    "Enterprise": (0.15, 60_000, 140),
}
SEGMENTS = ["SaaS", "Fintech", "Cybersecurity", "Marketing tech", "Data & AI"]
PROGRAMS = ["Referral", "Reseller", "Co-sell", "Affiliate"]


def months_between(a, b):
    return (b - a).n


customers, usage, events = [], [], []
signup_span = months_between(FIRST_SIGNUP, LAST_SIGNUP)

for i in range(N_CUSTOMERS):
    cid = f"C{i + 1:04d}"
    plan = RNG.choice(list(PLANS), p=[v[0] for v in PLANS.values()])
    _, arr_mean, cap = PLANS[plan]
    arr = float(round(arr_mean * RNG.lognormal(0, 0.25), -2))
    signup = FIRST_SIGNUP + int(RNG.integers(0, signup_span + 1))
    segment = RNG.choice(SEGMENTS)
    program = RNG.choice(PROGRAMS, p=[0.4, 0.25, 0.2, 0.15])

    # Latent "fit": how much value this customer can get. Never shown to the analysis.
    fit = RNG.beta(2.6, 2.0)

    # Onboarding milestones (months after signup; None = never reached)
    def milestone(base_p):
        p = min(0.95, base_p * (0.2 + 1.3 * fit))
        for m in range(0, 6):
            if RNG.random() < p:
                return m
        return None

    m_crm = milestone(0.30)
    mi = milestone(0.40)
    m_invite = None if (m_crm is None or mi is None) else m_crm + mi
    md = milestone(0.22)
    m_first_deal = None if (m_invite is None or md is None) else m_invite + md
    if m_first_deal is not None and fit < 0.25 and RNG.random() < 0.6:
        m_first_deal = None
    m_first_payout = None if (m_first_deal is None or RNG.random() < 0.12) else m_first_deal + int(RNG.integers(1, 4))
    stripe = m_first_payout is not None and RNG.random() < 0.7

    # A champion can leave at some point, which quietly lowers engagement
    champion_leaves = RNG.random() < 0.18
    champion_month = int(RNG.integers(4, 20)) if champion_leaves else None

    customers.append(dict(
        customer_id=cid, plan=plan, segment=segment, primary_program=program,
        signup_month=str(signup), starting_arr=arr,
        crm_connected_month=None if m_crm is None else str(signup + m_crm),
        first_partner_invited_month=None if m_invite is None else str(signup + m_invite),
        first_deal_month=None if m_first_deal is None else str(signup + m_first_deal),
        first_payout_month=None if m_first_payout is None else str(signup + m_first_payout),
        stripe_connected=bool(stripe),
    ))
    events.append(dict(customer_id=cid, month=str(signup), event="new", arr_change=arr, arr_after=arr))

    active_partners = 0.0
    seats = int(RNG.integers(2, 6 if plan != "Enterprise" else 15))
    month = signup
    age = 0
    current_arr = arr
    trailing = []
    while month <= END:
        eng = fit
        if champion_month is not None and age >= champion_month:
            eng *= 0.45
            seats = max(1, seats - (1 if RNG.random() < 0.3 else 0))
        invited = m_invite is not None and age >= m_invite
        if invited:
            target = cap * eng
            active_partners += (target - active_partners) * 0.25 + RNG.normal(0, cap * 0.03)
            active_partners = max(0.0, active_partners)
        ap = int(round(active_partners))
        dealing = m_first_deal is not None and age >= m_first_deal
        deals = int(RNG.poisson(ap * 0.55 * eng)) if dealing else 0
        referrals = int(RNG.poisson(ap * 0.35 * eng)) if invited else 0
        payouts = int(RNG.poisson(deals * 0.35)) if (m_first_payout is not None and age >= m_first_payout) else 0
        logins = int(RNG.poisson(4 + 26 * eng))
        ai_runs = int(RNG.poisson(30 * eng * eng)) if (m_crm is not None and age >= m_crm) else 0
        tickets = int(RNG.poisson(0.6 + 3.2 * (1 - eng)))
        partner_revenue = round(deals * RNG.uniform(0.25, 0.4) * arr_mean / 12 * eng, -1)

        usage.append(dict(
            customer_id=cid, month=str(month), active_partners=ap, deals_registered=deals,
            referrals_submitted=referrals, payouts_processed=payouts, admin_logins=logins,
            ai_agent_runs=ai_runs, support_tickets=tickets, active_seats=seats,
            partner_sourced_revenue=partner_revenue,
        ))
        trailing.append((deals, ap, logins, tickets))
        trailing = trailing[-3:]

        # Annual renewal decision, driven by what the customer actually did in the last 3 months
        if age > 0 and age % 12 == 0:
            d = np.mean([t[0] for t in trailing]); a = np.mean([t[1] for t in trailing])
            lg = np.mean([t[2] for t in trailing]); tk = np.mean([t[3] for t in trailing])
            z = 0.2 + 0.09 * d + 0.03 * a + 0.05 * lg - 0.35 * tk + (0.4 if stripe else 0)
            p_renew = 1 / (1 + np.exp(-z))
            if RNG.random() > p_renew:
                events.append(dict(customer_id=cid, month=str(month), event="churn",
                                   arr_change=-current_arr, arr_after=0.0))
                break
            if a > cap * 0.55 and RNG.random() < 0.6:
                new_arr = round(current_arr * RNG.uniform(1.15, 1.6), -2)
                events.append(dict(customer_id=cid, month=str(month), event="expansion",
                                   arr_change=new_arr - current_arr, arr_after=new_arr))
                current_arr = new_arr
            elif a < cap * 0.3 and RNG.random() < 0.5:
                new_arr = round(current_arr * RNG.uniform(0.6, 0.85), -2)
                events.append(dict(customer_id=cid, month=str(month), event="contraction",
                                   arr_change=new_arr - current_arr, arr_after=new_arr))
                current_arr = new_arr
            else:
                events.append(dict(customer_id=cid, month=str(month), event="renewal",
                                   arr_change=0.0, arr_after=current_arr))
        month += 1
        age += 1

pd.DataFrame(customers).to_csv(os.path.join(OUT, "customers.csv"), index=False)
pd.DataFrame(usage).to_csv(os.path.join(OUT, "monthly_usage.csv"), index=False)
pd.DataFrame(events).to_csv(os.path.join(OUT, "subscription_events.csv"), index=False)
print(f"customers={len(customers)} usage_rows={len(usage)} events={len(events)}")
