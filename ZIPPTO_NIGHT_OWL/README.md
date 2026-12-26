# 🦉 Zippto Night Owl — Midnight Grocery Delivery Analytics

**End-to-End Data Engineering, Financial Modeling, A/B Experimentation, Forecasting & Executive BI Solution**

> *Does Zippto's midnight grocery delivery create profitable customer habits, or is the company simply buying additional orders at a loss?*

---

## Executive Verdict

**DECISION: MODIFY — Do not shut down, and do not blindly scale.**

| Dimension | Verified Finding |
|---|---|
| **Unit Economics (M2)** | Night orders earn **+₹48.71 variable contribution/order** (Net Rev ₹113.71 − Rider ₹58.00 − Packaging ₹7.00). Fixed store-night costs (`₹2,300 × 896 store-nights = ₹20,60,800`, or `₹70.23/order`) turn fully loaded margin to **−₹21.52/order** (**−₹6.32L** over 8 weeks). Day orders earn **+₹97.17/order**. |
| **City Dispersion** | Break-even requires **47.2 orders/store-night**. **Bengaluru** (45.0 ord/sn, −₹1.77/ord) and **Mumbai** (40.1 ord/sn, −₹9.41/ord) are near break-even. **Gurugram** (23.4 ord/sn, −₹50.65/ord) and **Hyderabad** (22.6 ord/sn, −₹52.14/ord — worst) operate at half density. |
| **A/B Experiment (M4)** | Intention-to-treat across all 42,000 users (100% fee compliance): free delivery lifted night orders/user by **+14.85%** (`p = 1.66e-10`), but **did NOT lift new night conversion** (`p = 0.377`) and cut variable CM by **−₹12.48/assigned user (−31.0%)**. |
| **Novelty Effect** | Weekly order lift faded from **+36.57% (Week 9)** to **−0.03% (Week 16)** (descriptive slope −4.26 pp/week across 8 repeated-measure weeks). |
| **Customer Habits (Bonus)** | Strong night repeat rate (**85.72%**), but no evidence of a daytime habit halo: night users place **3.44** day orders vs **3.44** for non-night users (pre-launch-adjusted OLS β = −0.033, `p = 0.241`). |
| **4-Week Forecast (Bonus)** | **Seasonal Naive** wins chronological 14-day holdout (**3.81% WAPE**), projecting **14,152 night orders** over the next 28 days (~3,538/week). |

**Recommended 30-Day Actions:**
1. **End unconditional free delivery** (restore ₹25 night fee; Week 16 lift is already ~0%).
2. **Consolidate Hyderabad & Gurugram** from 4 → 2 night hubs per city (saving ~₹5.15L per 8 weeks).
3. **Protect & optimize Bengaluru & Mumbai** via basket-threshold incentives (e.g., free delivery ≥ ₹599) to cross 47.2 orders/store-night.
4. **Tighten night refund controls** (2.72% vs 1.81% day) and evaluate trimming the 03:00–04:00 hour slot (10% of night volume).

---

## Folder Structure

```text
ZIPPTO_NIGHT_OWL/
├── data/
│   ├── raw/                  # Immutable source dataset (v1.1)
│   ├── processed/            # Cleaned parquet tables (orders, refunds, customers, assignments, enriched)
│   └── outputs/              # CSV/JSON analytical artifacts & answer_table.csv
├── src/
│   ├── config.py             # Paths, fixed IST launch rules, cost-sheet loaders
│   ├── data_loader.py        # Raw & processed I/O helpers
│   ├── data_cleaning.py      # Timezone normalization, dedup, test removal, refund separation
│   ├── validation.py         # 18 cleaning + 5 financial reconciliation assertions
│   ├── metrics.py            # DuckDB SQL Q1–Q12 execution & Pandas cross-validation
│   ├── unit_economics.py     # Cost-sheet waterfall & 896 store-night calendar
│   ├── experiment.py         # ITT A/B test, bootstrap CIs, balance, compliance & novelty
│   ├── customer_analysis.py  # Cross-day behaviour & OLS adjustment
│   ├── forecasting.py        # Seasonal Naive, Holt-Winters & Ridge 28-day forecast
│   └── report_generator.py   # ReportLab PDFs (final_report.pdf & 1-page cfo_memo.pdf)
├── sql/
│   ├── 01_data_quality.sql
│   ├── 02_business_questions.sql
│   ├── 03_unit_economics.sql
│   └── 04_experiment_analysis.sql
├── dashboard/
│   ├── app.py                # Main Streamlit hub
│   ├── components/           # Design tokens, KPI cards, global filters, Plotly builders
│   └── pages/                # 9 interactive pages incl. Ask the Data (read-only DuckDB)
├── reports/
│   ├── final_report.pdf      # Comprehensive 8-page executive report
│   ├── cfo_memo.pdf          # Strictly 1-page CFO decision memo
│   └── answer_table.csv      # Official 12-question answer table with SQL queries
├── notebooks/
│   └── exploratory_analysis.ipynb
├── tests/                    # Automated Pytest suite (cleaning, SQL, unit economics, A/B, forecast)
├── .streamlit/config.toml
├── requirements.txt
└── run.py                    # One-command full pipeline orchestrator
```

---

## Business Definitions (Strictly Enforced)

- **Night:** Orders placed between `00:00` and `03:59` IST (hours `0, 1, 2, 3`).
- **Day:** Every other hour (`04:00–23:59` IST). Dark stores are closed from `04:00–05:59` IST (0 delivered orders in hours `4` and `5`, still classified as Day in all filters and hour bands).
- **Since Launch:** Orders placed on or after `2026-09-28 00:00:00 IST`.
- **Timezone Rule:** Applied *before* night/day classification. All `102,224` trailing-`Z` rows (`legacy_pos`) converted UTC → IST (`+05:30`, no DST); `238,025` naive `app` rows kept on IST.
- **Data Cleaning:** `340,249` raw → `3,702` duplicate rows removed (`1,133` exact full-row copies; `1,547` dual UTC/IST pairs, `1,845` IST–IST, `310` UTC–UTC) → `900` unique test orders removed → `10,005` refund rows separated (linked via `-R` suffix; attributed to parent order's night/day & launch window) → `8,661` cancelled orders retained → **`316,981` delivered orders**.
- **Unit Economics (`cost_sheet.json`):** `Net Revenue = 0.22 × (GMV − Discount) + Delivery Fee`; fixed store-night cost (`₹2,300`) applies to all 16 night-enabled stores × 56 nights = **896 store-nights** (including any zero-order store-nights). Primary CM excludes refunds (tracked via Net GMV & Refund Rate); an alternative **22% gross-margin refund reversal sensitivity** (`−₹0.83L` night, `−₹3.31L` day) is reported separately.
- **Experiment (M4):** Intention-to-treat across all `42,000` assigned users (zero-order users retained) using a **5,000-draw percentile bootstrap** (seed `42`) plus OLS HC3 regression sensitivity controlling for city, pre-launch orders, and signup tenure.

---

## Quickstart & Reproducibility

```bash
# 1. Install pinned dependencies (Python 3.13)
pip install -r requirements.txt

# 2. Run the entire end-to-end pipeline (cleaning -> SQL -> modeling -> PDFs)
python run.py

# 3. Run automated Pytest suite
pytest -v

# 4. Launch the interactive 9-page Streamlit dashboard
streamlit run dashboard/app.py
```

### Run Individual SQL Scripts (DuckDB)
```bash
duckdb -c ".read sql/01_data_quality.sql"
duckdb -c ".read sql/02_business_questions.sql"
duckdb -c ".read sql/03_unit_economics.sql"
duckdb -c ".read sql/04_experiment_analysis.sql"
```

---

## Official 12 Business Questions Summary (M3)

| ID | Result | Verification |
|---|---|---|
| **Q1** | **316,981** delivered orders (all 16 weeks) | PASS (SQL == Pandas) |
| **Q2** | 1. Bengaluru ₹3.21 Cr · 2. Mumbai ₹2.92 Cr · 3. Gurugram ₹1.70 Cr · 4. Hyderabad ₹1.68 Cr | PASS (SQL == Pandas) |
| **Q3** | **16.89%** night order share since launch | PASS (SQL == Pandas) |
| **Q4** | Night: **₹475.08** · Day: **₹575.30** AOV (GMV) | PASS (SQL == Pandas) |
| **Q5** | Night: **80.31%** · Day: **66.58%** on-time % | PASS (SQL == Pandas) |
| **Q6** | Night: **−₹21.52/order** · Day: **+₹97.17/order** CM | PASS (SQL == Pandas) |
| **Q7** | **Hyderabad** (−₹52.14/night order) | PASS (SQL == Pandas) |
| **Q8** | **85.72%** night repeat rate | PASS (SQL == Pandas) |
| **Q9** | Night: **2.72%** · Day: **1.81%** refund rate | PASS (SQL == Pandas) |
| **Q10** | **3,702** duplicate order rows removed | PASS (SQL == Pandas) |
| **Q11** | **102,224** raw rows stamped in UTC | PASS (SQL == Pandas) |
| **Q12** | Free delivery: **0.7467** · Control: **0.6501** · Lift: **+14.85%** | PASS (SQL == Pandas) |

---

## Data Privacy, GitHub & Streamlit Community Cloud Deployment

1. **Data Privacy & Redistribution Notice:**
   - The `data/raw/` files contain pseudonymous synthetic challenge IDs (`C000000`–`C041999`) with no PII (no names, emails, phones, or street addresses).
   - **Before pushing publicly:** Confirm whether the Accijob / India AI Open challenge rules permit redistributing `data/raw/*.csv`. If restricted, uncomment the `data/raw/*.csv` and `data/raw/*.json` lines in `.gitignore` and instruct authorized evaluators to place the official v1.1 files into `data/raw/` before running `python run.py`.
   - Zero credentials, passwords, API keys, or local Windows paths exist in the repository.
2. **Streamlit Community Cloud Checklist:**
   - Entrypoint: `dashboard/app.py` (relative paths resolved via `Path(__file__).resolve()`).
   - Python runtime: `3.13` with pinned `requirements.txt`.
   - Required deployed artifacts: `data/processed/*.parquet` and `data/outputs/*` (generated by `python run.py`). The `09 Ask the Data` module reads directly from those parquet/CSV artifacts via read-only DuckDB.
3. **Git Commands:**
```bash
git init
git add .
git commit -m "Initial Zippto Night Owl end-to-end analytics solution"
git branch -M main
git remote add origin <your-github-repo-url>
git push -u origin main
```

---

## Limitations & Honest AI Judgment

- **Short forecast window:** Only 8 post-launch weeks (56 nights); intervals reflect the 14-day holdout residual scale and exclude promo/policy shifts.
- **Unmodeled costs:** Dark-store electricity, security, shrinkage, and support overhead outside `cost_sheet.json` are excluded.
- **Real bugs caught during execution:** Fixed a Python operator-precedence bug in `src/data_cleaning.py` (`(~mask).sum()`), fixed DuckDB `read_csv_auto` stripping trailing `Z` on Q11 (`types={'created_at':'VARCHAR'}`), corrected preliminary UI callout wording to reflect positive variable CM (+₹48.71/order), and verified Nov 23 rows are refunds (exactly 56 operating nights).

