# Partner Program Health: a customer health model for a PRM business

How I would measure customer health, retention and activation at a partner relationship management (PRM) company,
built as a working project for EULER's Data Analyst role.

**Read the report:** https://tiannah123.github.io/euler-partner-health-analysis/ (one page, charts included). Also in `report.html`.

> **About the data:** EULER's data is private, so this project uses a realistic **simulated** dataset
> (420 B2B customers, 8,450 customer-months, 541 renewal decisions) shaped around the partner lifecycle a PRM product
> supports: connect CRM → invite partners → partner registers a deal → partner gets paid. The findings show what the
> method surfaces; on real data the steps stay the same and the numbers and weights change.

## What it answers
1. **How much revenue do we keep?** Trailing-12-month NRR, GRR and logo retention, every month.
2. **Where do customers stall?** The activation funnel across the partner lifecycle, and how the first partner deal
   relates to renewal.
3. **Who is drifting, and how early can we tell?** A 4-part health score (partner activity, product adoption, value
   delivered, relationship), measured 2-4 months before each renewal and back-tested against what actually happened.
4. **What should Customer Success do this quarter?** A list of red accounts renewing in the next 90 days, each with
   its main risk driver.

## Key findings (simulated data)
- NRR 86%, GRR 79%: expansion is covering for churn, so reducing churn is the bigger lever.
- The biggest funnel leak is between inviting partners (74%) and the first registered deal (52%).
- Customers with no partner deal renewed 46% of the time at first renewal, against 73-80% for those with a deal.
- Health score back-test: red accounts churned 49% of the time, green accounts 7% (AUC 0.78).
- Calibrating weights on outcomes moved weight toward product adoption and relationship signals (tickets, seats).

## Recommendations
- Make "first partner deal within 90 days" the activation goal, with an onboarding play for accounts stuck at day 60.
- Run a weekly red-account review with Customer Success, starting with red ARR renewing in the next 90 days.
- Alert CS on champion-loss signals: lost admin seats and rising support tickets.
- Report NRR and GRR side by side every month.

## How it's built
| Step | File | Tools |
|---|---|---|
| Simulate customers, usage and subscription events | `generate_data.py` | Python, NumPy, pandas |
| Monthly ARR per customer | `sql/01_arr_by_month.sql` | SQL (DuckDB) |
| NRR, GRR, logo retention | `sql/02_retention.sql` | SQL |
| Activation funnel, retention by time to first deal | `sql/03_activation.sql` | SQL |
| Health features measured before each renewal | `sql/04_health_features.sql` | SQL, window functions |
| Score, back-test, calibrate, charts, at-risk list | `analysis.py` | Python, DuckDB, matplotlib |
| One-page report | `build_report.py` → `report.html` | Python, HTML |

## Run it
```
pip install pandas numpy duckdb matplotlib
python generate_data.py
python analysis.py
python build_report.py
```

## About me
Jesutofunmi Ajobo, Data Analyst · nearly 3 years owning metrics end to end in fintech and healthcare ·
built renewal, churn and win-back reporting for a 10,000+ member subscription product ·
linkedin.com/in/jesutofunmi-ajobo · ajobotofunmi@gmail.com
