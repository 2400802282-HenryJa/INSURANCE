# Development Log — Henry's Insurance Business Intelligence Hub

## Current version: v0.2 (Phase 2 patch) — 28 Nov 2026

### Evidence standard used in this log
- **RUN** = I executed it and saw the result.
- **DOCS** = checked against current official documentation.
- **READ** = concluded from reading the code; not executed.
- **YOUR PC** = can only be confirmed on your machine (Streamlit and SQLAlchemy could not be installed in my sandbox, and the Google round trip needs your OAuth client).

---

## 1. Assessment of the starter project (v0.1)

### What already works
| Area | Evidence |
|------|----------|
| Both Python files compile | RUN |
| Excel read: sheet `Email List (mail merge)`, header on row 4 (`header=3`), column names detected | RUN (synthetic workbook) |
| Reading the same uploaded file twice (`ExcelFile` then `read_excel`) | RUN |
| Blank cells handled (`nan` company or email is skipped) | RUN |
| Case-insensitive email duplicate check within a company | RUN |
| Import never sets `Sent`; only `Selected` or `Not Contacted` | RUN + READ |
| Existing contacts are skipped, so their statuses are preserved on re-import | RUN |
| Google auth usage matches the official pattern: `[auth]` keys, `st.login`, `st.logout`, `st.user.email_verified` | DOCS |
| Server-side allowlist re-evaluated on every rerun; fails closed on empty list | READ |
| `streamlit[auth]>=1.66.0` is a valid pin (latest release is 1.67.0, 5 Nov 2026) | DOCS |
| Secrets are git-ignored and not in the repo | READ |

### Defects fixed in v0.2
| ID | Sev | Problem | Fix | Verified |
|----|-----|---------|-----|----------|
| D1 | High | `get_engine()` + `init_db()` ran on **every click** (Streamlit reruns the whole script), creating a new connection pool each time. Would exhaust connections on PostgreSQL. | `@st.cache_resource get_database()` | READ; **YOUR PC** |
| D2 | High | `postgres://` was rewritten to `postgresql://`, which SQLAlchemy maps to the **psycopg2** driver; this project installs **psycopg v3**. Production DB would fail to connect. | `normalise_db_url()` forces `postgresql+psycopg://` | RUN (unit test) |
| D3 | Med | SQLite does not enforce foreign keys by default, so orphan rows are silently accepted. | `PRAGMA foreign_keys=ON` on connect | RUN (stdlib `sqlite3` demo: orphan accepted before, rejected after) |
| D4 | Med | When `[auth]` is not configured, `st.user.is_logged_in` does not exist (DOCS), so first run crashes with a confusing error. | Guard shows setup message and **fails closed** | READ; **YOUR PC** (T1) |
| D5 | Low | `use_container_width` is deprecated ("will be removed in a future release"). Still accepted in 1.67, so not a crash. | Removed (dataframes stretch by default) | DOCS |
| D6 | Med | README said Python 3.10+. Streamlit docs list 3.11–3.15. | Corrected | DOCS |
| D7 | High | `.gitignore` did not exclude `*.xlsx` / `*.csv`, so your real prospect workbook could be committed. | Added; synthetic sample explicitly allowed | RUN (real `git check-ignore`) |

### Open defects (not yet fixed, scheduled)
| ID | Sev | Problem | Evidence | Planned |
|----|-----|---------|----------|---------|
| I1 | High | Email validation is only `"@" in value`. `a@b` and `foo@` are imported as valid. | RUN | Phase 5 |
| I2 | High | `x@a.com; y@a.com` in one cell is stored as **one** contact with a malformed address. | RUN | Phase 5 |
| I3 | High | Same email can exist under two different companies (uniqueness is `company_id + email`). Your spec says prevent duplicate email contacts. | RUN | Phase 4/5 (needs your policy decision, see §4) |
| I4 | High | "Acme Foods Ltd" and "Acme Foods Limited" become two companies; double spaces are preserved. Spec requires one permanent record per company. | RUN | Phase 5: normalised key plus a **review queue** for near-matches (never auto-merge) |
| I5 | Med | Summary lumps all skip reasons together; no per-row report; no downloadable rejects file; no import-batch audit record. | RUN | Phase 5 |
| I6 | Med | `Target = Yes` only applies to **newly created** contacts; an existing contact is never upgraded to Selected. | READ | Phase 5: explicit "apply Target to existing" option |
| I7 | High | There is **no UI to change `campaign_status`**, so `Sent` can never be set; the dashboard counts it but nothing can produce it. Statuses are free text; 13-status model, history and opt-out suppression are absent. Activities hang off the company, not the contact. | READ | Phase 4/6 |
| I8 | Med | Schema created with `create_all`; no migrations; no `updated_at`; naive UTC timestamps. | READ | Phase 4 (Alembic) |
| I9 | Med | ~3 DB queries per row; fine on local SQLite, slow against remote PostgreSQL for ~2,900 rows. | READ | Phase 5 (preload keys, bulk insert) |
| I10 | Med | Only lower-bound dependency pins; no lockfile; no automated tests; no logging. | READ | Now (lockfile) and Phase 4 (pytest) |
| I11 | Med | Everything is in one 170-line `app.py`; sidebar has 5 of the 12 planned pages. | READ | Phase 4: split into pages and a service layer before adding modules |
| I12 | Low | Single-user allowlist, no roles, no audit log. Acceptable for a solo tool. | READ | Phase 3 hardening |
| I13 | Med | Module A fields missing: contact phone capture, decision-maker flag, owner, description, relationship history. | READ | Phase 4/6 |
| I14 | Low | `Company → contacts` has `delete-orphan` cascade while `Activity` FK has none. No delete UI today, but this will bite later. | READ | Phase 4 (soft-delete policy) |
| I15 | Low | Priority stored raw (`"High"`, `"high "` would differ). | READ | Phase 5 |

---

## 2. What changed in v0.2

- `db.py`: `normalise_db_url()`, SQLite foreign keys on.
- `app.py`: fail-closed auth guard, cached engine, removed deprecated arg, Settings shows Streamlit version and DB dialect, removed unused import.
- `.gitignore`: protects secrets, databases, backups, real spreadsheets.
- `check_setup.py` (new): pre-flight checker; never prints secret values (RUN: three scenarios, zero secret leakage).
- `sample_data/synthetic_prospects.xlsx` (new): fake workbook in your exact layout, with deliberate bad rows.
- `SETUP_WINDOWS.md` (new), `README.md` (Python version corrected).
- **Not changed on purpose:** importer logic, schema, page structure. They work for synthetic data and will be redesigned properly in Phases 4–5 rather than patched piecemeal.

## 3. Outstanding verification (needs your PC)
- T1–T11 in `SETUP_WINDOWS.md`.
- Google OAuth round trip, and rejection of a non-allowlisted account (T2, T3).

## 4. Decisions I need from you (answer when we reach Phase 4)
1. **Duplicate email policy.** Option A: an email is globally unique (cleanest; a shared mailbox like `info@` serving two group companies is then linked to one company). Option B: unique per company, flag cross-company duplicates for review. I recommend **B**, since real corporate groups share mailboxes.
2. **Authorisation to hold real data.** Your own rule: confirm ICEA authorisation and Uganda data-protection compliance **before** loading real prospect data. Until then, synthetic only.

---

## 5. Revised implementation plan

| Phase | Work | Exit test |
|-------|------|-----------|
| **2 (now)** | Run locally on Windows; verify T1–T11; freeze `requirements.lock.txt`; `git init`, first commit **after** confirming `git status` shows no secrets, db, or real workbooks | Checklist passes |
| 3 | Auth hardening: allowlist behaviour tests, session timeout stance, security headers/HTTPS notes for production, login audit entries | Non-allowlisted account sees nothing |
| 4 | Schema v1 with Alembic: statuses as constrained values, `campaign_status_history`, contact-level activities, normalised company key, `updated_at`, soft delete; split `app.py` into pages and a service layer; pytest | Migrations apply on SQLite **and** PostgreSQL; tests green |
| 5 | Importer v2: real email validation, split multi-email cells, normalised company matching with near-match review queue, per-row reject report (downloadable), import-batch audit, bulk insert, optional apply-Target | Synthetic file produces **exactly** the expected accept/reject/review split; 2,000-row synthetic file imports in seconds |
| 6 | CRM and campaign management: status changes with history, `Sent` only by explicit human action, opt-out suppression, contacts page | A selected contact can never appear as sent without a recorded action |
| 7 | Dashboard from real records; missing data shown as "n/a", distinct from 0 | Every metric traceable to a query |
| 8 | Pipeline, tasks, renewals (90/60/30/7-day alerts) | |
| 9 | n8n (human approval gate on any outbound communication) | |
| 10 | AI assistance (drafting/summaries only; no underwriting, pricing or binding) | |
| 11 | Deployment: PostgreSQL, HTTPS, secret manager, backups with a **tested restore**, monitoring | Restore drill passes |

## 6. Regulatory gates (standing)
- No real client or prospect data until authorisation is confirmed.
- Product terms, premiums, commissions and underwriting come only from authorised ICEA sources. The app never invents them.
- External marketing communication requires human approval and must respect consent and opt-out.
