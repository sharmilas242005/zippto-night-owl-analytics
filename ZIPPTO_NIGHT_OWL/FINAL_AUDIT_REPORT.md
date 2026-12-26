# Zippto Night Owl — Final Project Audit Report

**Audit Date:** 26 December 2026  
**Project Root:** `ZIPPTO_NIGHT_OWL/`  
**Overall Verdict:** Competition-ready — all core analytical checks, DuckDB SQL scripts, PDF reports, Pytest tests, and Streamlit AppTest checks pass.

---

## 1. Problems Identified

1. **Stale Day Time Definition (`06:00–23:59` instead of `04:00–23:59` IST):**
   - `README.md` (line 74) and `src/report_generator.py` P&L table header (line 624) still referenced `06:00–23:59` / `Day (06–24 IST)` instead of the challenge definition `Day = 04:00–23:59 IST` (stores closed `04:00–05:59 IST`).
   - `sql/02_business_questions.sql` did not explicitly document the `Day = 04:00–23:59 IST` definition or cross-reference Q6–Q7 in `sql/03_unit_economics.sql`.
2. **Experiment Bootstrap & Code Hygiene (`src/experiment.py`):**
   - Bootstrap used `1,000` draws (upgraded to `5,000` draws for tighter percentile CI stability; `10,000` vectorized 2D chunking thrashed CPU L2/L3 cache in benchmarking).
   - `analyze()` had a wrong return type annotation (4-tuple instead of 5-tuple).
   - `run_regression_sensitivity()` had hardcoded p-values (`0.009`, `0.492`, `0.826`) and compliance (`100%`) in its interpretation text, and `user_outcomes()` duplicated `pd.Timestamp("2026-09-28")` instead of importing `LAUNCH_IST`.
   - Order-allocated night contribution per assigned user was not recorded alongside causal variable contribution per assigned user.
3. **Ask the Data Keyword Gaps (`dashboard/pages/09_Ask_the_Data.py`):**
   - Three representative user questions failed keyword matching before this audit:
     - *"How many delivered night orders were there?"*
     - *"Which city has the worst night contribution margin?"*
     - *"Compare night and day AOV."*
     - *"Why is night contribution margin negative after store costs?"*
4. **Forecasting & Customer Filter Clarity:**
   - `08_Forecasting.py` needed an explicit matrix distinguishing which sidebar filters affect the historical overlay vs. the precomputed forecast curve.
   - `07_Customer_Behaviour.py` lacked a dedicated Customer Segment filter.
5. **PDF Pagination Overflow (caught via visual inspection):**
   - Adding the dynamic tenure-imbalance text caused one single line to spill onto a 9th page in `reports/final_report.pdf`.
6. **GitHub / Privacy Hygiene (`.gitignore` & `README.md`):**
   - `.gitignore` needed backup exclusions (`*.bak`, `_backup*/`) and a commented opt-in block for raw challenge files if redistribution is restricted.

---

## 2. Files Changed & Backed Up

All modified files were backed up prior to editing at `<artifact_dir>/scratch/backup_before_audit/` (kept outside the repository to avoid polluting Git).

- `README.md` — Fixed Day definition (`04:00–23:59 IST`), updated duplicate & bootstrap notes (`5,000` draws), added Data Privacy & Redistribution Notice and Streamlit Cloud checklist.
- `.gitignore` — Added `*.bak`, `_backup*/`, and commented optional exclusion for `data/raw/*.csv` / `data/raw/*.json`.
- `src/experiment.py` — Fixed `analyze()` return annotation, imported `LAUNCH_IST`, added NaN/zero-control guards, made `run_regression_sensitivity()` interpretation dynamic, upgraded `BOOTSTRAP_DRAWS = 5000` (seed `42`), added descriptive `night_allocated_cm_descriptive_treatment/control`.
- `src/report_generator.py` — Fixed `Day (04:00–23:59 IST)` labels, updated hourly legend & dynamic bootstrap count, added descriptive allocated CM note, tightened Page 6 chart height (`2.65/7.4`) to eliminate the 1-line overflow onto Page 9.
- `sql/02_business_questions.sql` — Documented exact IST time definitions and Q6–Q7 reference to `sql/03_unit_economics.sql`.
- `sql/04_experiment_analysis.sql` — Added `total_night_orders`, `night_variable_cm_per_assigned_user`, and `night_allocated_cm_descriptive_per_user`.
- `dashboard/pages/06_Experiment_Analysis.py` — Dynamic `bootstrap_draws` label, explicit statistical significance ≠ profitability / frequency ≠ conversion / novelty ≠ permanent effect callout, descriptive vs. causal fixed-cost note.
- `dashboard/pages/07_Customer_Behaviour.py` — Added page-local **Customer Segment** multiselect filter updating KPIs, charts, segment table, and order drill-down.
- `dashboard/pages/08_Forecasting.py` — Added explicit fixed training window (`2026-09-28` to `2026-11-22`, 56 nights) & filter-scope matrix.
- `dashboard/pages/09_Ask_the_Data.py` — Expanded `QA_LIBRARY` & keywords so all 6 representative audit questions execute verified read-only DuckDB SQL with `try/except` error handling.
- `tests/test_experiment.py` — Added `test_bootstrap_draws_and_allocated_cm_note`.

*(Earlier verified fixes preserved: `HOUR_BANDS` 24-hour coverage in `dashboard/components/filters.py`, `Day (04–24 IST)` labels, reusable order-level drill-down, `Margin Basis` refund sensitivity toggle on `05_Unit_Economics.py`, OLS HC3 robustness table, and high-contrast white form inputs inside the `#101C2C` navy sidebar.)*

---

## 3. Fixes Implemented (Summary)

| Area | Fix |
|---|---|
| **Definitions** | Zero remaining `06:00` / `06–24` / `1,000-draw` strings anywhere in `README.md`, `src/`, `sql/`, `dashboard/`, or `notebooks/`. |
| **Unit Economics** | Verified exact `cost_sheet.json` formula, zero-order store-night calendar (`896` store-nights = `₹20,60,800`), rider cost (`₹58` night, `₹42` hours 4–5 & 22–23, `₹34` hours 6–21), and separate primary vs. `22%` refund margin reversal sensitivity (no double counting). |
| **Experiment (M4)** | Upgraded bootstrap to `5,000` draws (seed `42`), verified user-level ITT denominator (`42,000` assigned users), preserved `variable_contribution` as causal profit effect, added descriptive allocated CM/user for transparency, and confirmed OLS HC3 robustness against tenure imbalance (`p = 0.009`). |
| **Dashboard UX** | Consistent global filters across analytical pages, explicit `UNFILTERED AUDIT VIEW` on `02_Data_Quality.py`, explicit precomputed scope matrix on `08_Forecasting.py`, segment filter on `07_Customer_Behaviour.py`, all 6 audit questions working in `09_Ask_the_Data.py`, graceful empty-filter handling. |
| **PDFs** | `reports/final_report.pdf` verified at **8 pages** (zero overflow/orphans); `reports/cfo_memo.pdf` verified at **1 page** (visually inspected). |
| **Privacy & Secrets** | Scanned repo for `api_key`, `secret`, `password`, `token`, `Bearer`, and hardcoded `C:\Users` paths — **0 matches found**. |

---

## 4. Analytical Calculations Verified

### Official 12 Business Questions (DuckDB SQL == Pandas)

| ID | Verified Result | Status |
|---|---|---|
| **Q1** | `316,981` delivered orders (all 16 weeks) | PASS (SQL == Pandas) |
| **Q2** | 1. Bengaluru `₹32,123,771.74` · 2. Mumbai `₹29,164,027.49` · 3. Gurugram `₹17,017,372.66` · 4. Hyderabad `₹16,815,852.52` | PASS (SQL == Pandas) |
| **Q3** | `16.89%` night order share since launch | PASS (SQL == Pandas) |
| **Q4** | Night: `₹475.08` · Day: `₹575.30` AOV (GMV) | PASS (SQL == Pandas) |
| **Q5** | Night: `80.31%` · Day: `66.58%` on-time % | PASS (SQL == Pandas) |
| **Q6** | Night: `₹−21.52/order` · Day: `+₹97.17/order` (Primary CM) | PASS (SQL == Pandas) |
| **Q7** | `Hyderabad` (`₹−52.14/night order`; Gurugram `−50.65`, Mumbai `−9.41`, Bengaluru `−1.77`) | PASS (SQL == Pandas) |
| **Q8** | `85.72%` night repeat rate | PASS (SQL == Pandas) |
| **Q9** | Night: `2.72%` · Day: `1.81%` refund rate | PASS (SQL == Pandas) |
| **Q10** | `3,702` duplicate order rows removed | PASS (SQL == Pandas) |
| **Q11** | `102,224` raw rows stamped in UTC (`legacy_pos`, trailing `Z`) | PASS (SQL == Pandas) |
| **Q12** | Free delivery: `0.7467` · Control: `0.6501` · Lift: `+14.85%` | PASS (SQL == Pandas) |

### Key Financial & Experiment Checks
- **Night Variable CM:** `+₹48.71/order` (`₹1,429,286.57` total across `29,343` orders)
- **Fixed Night Store Cost:** `₹20,60,800.00` (`16` night-enabled stores × `56` nights × `₹2,300`; `₹70.23/order`)
- **Night Fully Loaded CM (Primary, `cost_sheet.json`):** `−₹21.52/order` (`−₹6,31,513.43` total)
- **Night CM After 22% Refund Margin Reversal (Sensitivity):** `−₹24.36/order` (`−₹7,14,893.05` total; reversal `−₹83,379.62`)
- **Day CM (Primary):** `+₹97.17/order` (`+₹1,40,30,313.76` total); after 22% refund reversal: `+₹94.88/order`
- **Break-Even Orders/Store-Night:** `47.2` (Bengaluru `45.0`, Mumbai `40.1`, Gurugram `23.4`, Hyderabad `22.6`)
- **Experiment (5,000-draw bootstrap, seed 42):** Lift `+14.85%`, diff 95% CI `[+0.0666, +0.1253]`, `p = 1.66e-10`; night conversion `p = 0.377` (not significant); causal variable CM/assigned user `−₹12.48` (95% CI `[−14.14, −10.73]`); descriptive allocated CM/user `−₹24.58` (T) vs `−₹5.41` (C); OLS HC3 adjusted night orders coef `+0.0968` (`+0.27%` shift vs unadjusted `+0.0966`).
- **Strategic Decision:** **MODIFY** — restore ₹25 night fee, consolidate Gurugram & Hyderabad (4→2 hubs), keep & optimize Bengaluru & Mumbai toward 47.2 ord/sn.

---

## 5. Tests Executed & Actual Results

1. **Full Pipeline (`python -u run.py`):** Exit `0` in `185.5s` — `18` cleaning assertions passed, `5` financial reconciliation assertions passed, all `4` SQL scripts executed (`01`–`04`), both PDFs regenerated.
2. **Pytest (`pytest -v`):** **`18 passed in 42.59s`** (up from `13` baseline tests):
   - `test_cleaning.py` (5 passed)
   - `test_experiment.py` (4 passed, incl. regression sensitivity + 5,000-draw bootstrap check)
   - `test_filters.py` (3 passed, incl. all 24 hours covered exactly once & hours `4, 5` in Day)
   - `test_forecasting.py` (1 passed)
   - `test_metrics.py` (3 passed)
   - `test_unit_economics.py` (2 passed, incl. zero-order store-night synthetic test)
3. **Streamlit `AppTest` Verification:** Exit `0` — all 10 pages (`app.py` + `01`–`09`), empty filter state, `Day (04–24 IST)` & `04–06 Early Morning (Day)` filters, `07_Customer_Behaviour` segment filter, `08_Forecasting` scope notice, and **all 6 Ask the Data questions** matched verified SQL and executed with `0` exceptions.
4. **PDF Visual Check:** `reports/cfo_memo.pdf` (`1` page, `74,843` bytes) and `reports/final_report.pdf` (`8` pages, `479,784` bytes) visually inspected with no overlapping text, no clipped tables, and no orphan pages.
5. **Static Hygiene Scan:** `0` stale `06:00` / `06–24` / `1,000-draw` labels; `0` secrets or hardcoded Windows paths.

---

## 6. Remaining Limitations

- **Live Chrome Screenshot Inspection:** Automated browser attachment could not connect (`DevToolsActivePort` missing because Chrome remote debugging is disabled locally). Dashboard rendering was verified thoroughly via Streamlit `AppTest` and HTTP health check, not via automated browser screenshots.
- **Short Forecast History:** Only 8 post-launch weeks (`56` nights) exist; prediction intervals reflect the 14-day holdout residual scale and do not capture holidays, competitor promotions, or policy changes. Forecast curves remain precomputed (clearly disclosed on `08_Forecasting.py`).
- **Bootstrap Runtime Trade-Off:** Used `5,000` draws (cache-friendly 1D resampling) rather than `10,000` because `10,000` chunked 2D draws thrashed memory/CPU cache and exceeded reasonable pipeline runtime.
- **Unmodeled Costs:** Dark-store electricity, security, shrinkage, and customer support overhead outside `cost_sheet.json` are excluded.
- **Data Redistribution Terms:** `data/raw/README.md` does not explicitly declare a public redistribution license.

---

## 7. Steps Required for GitHub & Streamlit Deployment

1. **Check dataset redistribution permission** with Accijob / India AI Open rules before pushing `data/raw/*.csv` publicly (if restricted, uncomment the two lines in `.gitignore`).
2. **Optional:** Launch `streamlit run dashboard/app.py`, spot-check the sidebar dropdowns visually, and save screenshots to `screenshots/`.
3. **Initialize Git & Push:**
   ```bash
   cd ZIPPTO_NIGHT_OWL
   git init
   git add .
   git commit -m "Zippto Night Owl final audited analytics solution"
   git branch -M main
   git remote add origin <your-github-repo-url>
   git push -u origin main
   ```
4. **Deploy on Streamlit Community Cloud:**
   - Select your GitHub repository & branch `main`.
   - Set **Main file path** to `dashboard/app.py`.
   - Confirm Python `3.13` and `requirements.txt` are detected.
   - Ensure `data/processed/*.parquet` and `data/outputs/*` are included in the repo so all 9 pages and *Ask the Data* run immediately without requiring cloud-side raw CSV ETL.

