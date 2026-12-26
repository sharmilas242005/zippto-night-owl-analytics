# Zippto Night Owl — Deployment Verification Report

**Last Updated:** 26 December 2026  
**GitHub Repository:** `sharmilas242005/zippto-night-owl-analytics`  
**Branch:** `main`  
**Verified Pushed Commit:** `b9c8c14` (`origin/main`)  
**Main Application Path:** `ZIPPTO_NIGHT_OWL/dashboard/app.py`  
**Actual Live URL:** `https://zippto-night-owl-analytics-c4hv4nf7znpwvzxhjd5cll.streamlit.app/`  

---

## Status Matrix (Honest Distinction)

| Stage | Status | Details |
|---|---|---|
| **Locally Tested** | **PASS** | All 10 Streamlit pages (`app.py` + `01`–`09`), filters, DuckDB Ask the Data, `python -u run.py`, `18/18` pytest tests, and `streamlit run dashboard/app.py` (`HTTP 200 ok`) verified locally. |
| **GitHub Push Verified** | **PASS (`b9c8c14`)** | Root `requirements.txt`, root `.streamlit/config.toml`, `ZIPPTO_NIGHT_OWL/dashboard/app.py`, all 9 pages, and all `26/26` runtime parquet/CSV/JSON files verified present in `HEAD` (`origin/main`). |
| **Cloud Deployment Completed** | **YES (User Confirmed URL)** | User deployed on Streamlit Community Cloud and provided live URL `https://zippto-night-owl-analytics-c4hv4nf7znpwvzxhjd5cll.streamlit.app/`. |
| **Live URL Actually Verified** | **NOT YET (Blocked by Local Chrome Debugging)** | Browser subagent could not attach to Chrome (`DevToolsActivePort` ENOENT). Live interactive rendering, pages, filters, contrast, and mobile layout have NOT yet been inspected in a live browser. |

---

## Pre-Deployment Verification (Against Pushed `HEAD` Commit `b9c8c14`)

- **Root `requirements.txt`:** PRESENT (`PUSHED`) — 12 pinned packages; `pip check` reports `No broken requirements found.`
- **Root `.streamlit/config.toml`:** PRESENT (`PUSHED`) — Corporate light theme (`#2563EB`, `#F8FAFC`, `#FFFFFF`, `#172033`, `sans serif`), `showSidebarNavigation = false`, `enableXsrfProtection = true`.
- **Entrypoint `ZIPPTO_NIGHT_OWL/dashboard/app.py`:** PRESENT (`PUSHED`).
- **All 9 Dashboard Pages in `HEAD`:** `01_Executive_Overview.py` through `09_Ask_the_Data.py`.
- **Runtime Data Files in `HEAD`:** `26/26` present (`0` missing). Dashboard never reads `data/raw/` at runtime.
- **Windows-Specific Paths in `HEAD`:** `0` found across `dashboard/`, `src/`, and `sql/`.

---

## Known Local-Only Patch (Not Yet Pushed)

- In `ZIPPTO_NIGHT_OWL/dashboard/pages/09_Ask_the_Data.py`, added keywords `"why is fully loaded"`, `"contribution margin negative"`, and `"margin negative"` so the exact prompt *"Why is fully loaded night contribution margin negative?"* matches cleanly.
  - On live commit `b9c8c14`, that exact phrasing will trigger the honest guardrail message instead of the SQL response until you push the local update.

---

## Live Verification Checklist (Pending Browser Attachment)

To complete automated live verification, enable Chrome remote debugging at `chrome://inspect/#remote-debugging`, then ask to retry verifying `https://zippto-night-owl-analytics-c4hv4nf7znpwvzxhjd5cll.streamlit.app/`.

- [ ] Live URL opens without errors/tracebacks
- [ ] Deep navy sidebar (`#101C2C`) + royal blue active link (`#2563EB`) render correctly
- [ ] Executive Overview KPIs match outputs (`Filtered Orders`, `Net GMV`, `−₹21.52` night loaded CM / `+₹48.71` variable CM, `47.2 ord/sn`, `+14.85%` lift)
- [ ] Global filters (City, Period, Operating Window, Hour Band, Experiment Arm) update charts & KPIs
- [ ] White input fields show crisp dark `#172033` text (no white-on-white)
- [ ] All 9 sidebar pages (`01`–`09`) load cleanly with zero broken charts/images
- [ ] `05_Unit_Economics.py` Margin Basis toggle (Primary vs `22%` refund reversal) works
- [ ] `06_Experiment_Analysis.py` shows `5,000`-draw bootstrap & OLS HC3 robustness table
- [ ] `07_Customer_Behaviour.py` Customer Segment filter works
- [ ] `08_Forecasting.py` displays fixed training window & filter scope notice
- [ ] `09_Ask_the_Data.py` executes all 5 representative questions cleanly
- [ ] Mobile viewport (`~390×844`) layout readable without severe overflow

---

## Remaining Limitations

- **Live browser inspection blocked locally:** `Could not find DevToolsActivePort for chrome at C:\Users\sharm\AppData\Local\Google\Chrome\User Data\DevToolsActivePort` (`ENOENT`).
- **One local-only keyword fix** in `09_Ask_the_Data.py` is uncommitted/unpushed per strict no-commit/no-push instructions.
- **Repository data size/terms:** Contains duplicate raw datasets (`1797833337810-zippto_night_owl_v1.1/` + `ZIPPTO_NIGHT_OWL/data/raw/`) and a `67.26 MB` `order_level_margin.csv` (unused at runtime). Verify Accijob challenge redistribution rules if keeping the repo public.
