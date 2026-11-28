# Windows + VS Code Setup (Phase 2)

Goal: get the app running locally with **synthetic data only**. Do the stages in order and stop at the first thing that doesn't match.

---

## Stage A — Install and prove the app starts (no Google yet)

**1. Python.** Install Python 3.12 from python.org. Tick **"Add python.exe to PATH"** in the installer. Then in a new PowerShell window:

```powershell
py --version
```

You need 3.11 or newer.

**2. Open the project.** Unzip so you have a folder like `C:\Dev\henry_insurance_hub`. In VS Code: *File → Open Folder…* → that folder. Open the terminal with `` Ctrl+` `` (it should be PowerShell).

**3. Create and activate the virtual environment.**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell says scripts are disabled, run this once, then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Your prompt should now start with `(.venv)`.

**4. Install dependencies.**

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

**5. Tell VS Code to use it.** `Ctrl+Shift+P` → *Python: Select Interpreter* → choose the one inside `.venv`.

**6. Start the app with NO secrets file.**

```powershell
python -m streamlit run app.py
```

A browser tab opens at `http://localhost:8501`.
**Expected:** a red box saying *"Google sign-in is not configured yet, so the app is locked."*
That is the correct, secure result. It proves Python, Streamlit and the code all work, and that the app **fails closed**. Press `Ctrl+C` in the terminal to stop.

> **Checkpoint A:** send me what you see (or any error text). Don't continue until this works.

---

## Stage B — Google sign-in

**7. Create your secrets file.**

```powershell
Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste that random output as `cookie_secret` in `secrets.toml`. Also put your own Gmail in `allowed_emails`.

**8. Create the Google OAuth client** at console.cloud.google.com. Google renames console screens often, so if a label differs from below, tell me what you see.

1. Create a project, for example `henry-insurance-hub`.
2. Open **Google Auth Platform** (older name: *APIs & Services → OAuth consent screen*). Fill in the app name and your support email. Audience: **External**, publishing status **Testing**.
3. Under **Audience → Test users**, add your own Google email.
4. **Clients → Create client → Application type: Web application.**
   - Authorised JavaScript origins: `http://localhost:8501`
   - Authorised redirect URIs: `http://localhost:8501/oauth2callback`
5. Copy the **Client ID** and **Client secret** into `secrets.toml` under `[auth]`.

**9. Run the checker** (it never prints your secrets):

```powershell
python check_setup.py
```

Fix every `[FAIL]` line before continuing.

**10. Start the app again** and click **Continue with Google**.

---

## Stage C — Verification checklist (synthetic data only)

| # | Test | Expected result |
|---|------|-----------------|
| T1 | Start with no `secrets.toml` | Locked screen with setup message |
| T2 | Sign in with your allowlisted Google account | Overview opens; all metrics show **0** |
| T3 | Sign in with a Google account **not** on the allowlist (a second account, or a private window) | "not authorised" message; no data visible |
| T4 | *Settings* page | Shows Streamlit version and `database engine: sqlite` |
| T5 | *Import Prospects* → upload `sample_data\synthetic_prospects.xlsx` → *Import valid records* | `Imported 7 companies and 10 contacts. Skipped 5 invalid or duplicate rows.` |
| T6 | Overview after import | Contacts: Selected = **4**, **Sent = 0**, Responded = 0 |
| T7 | Import the same file again | `Imported 0 companies and 0 contacts. Skipped 15 …` |
| T8 | *Companies & Prospects* → add a company that already exists | "Company already exists" warning |
| T9 | *Activity Log* → record an activity | Appears in the table and on Overview |
| T10 | Stop the server (`Ctrl+C`), start it again | Data is still there (`insurance_hub.db` exists, and Git ignores it) |
| T11 | *Sign out*, then reload the page | Back at the sign-in screen |

**About T5:** those numbers come from the importer's *current, known-flawed* behaviour. The test file deliberately includes bad rows such as `a@b`, `foo@`, and two emails in one cell. The importer wrongly accepts them. That is documented in `DEVELOPMENT_LOG.md` and gets fixed in Phase 5. **Do not import your real workbook until then.**

---

## Common Windows problems

| Symptom | Fix |
|---------|-----|
| `streamlit` is not recognised | Venv isn't active. Activate it, or use `python -m streamlit run app.py` |
| `Activate.ps1 cannot be loaded` | The `Set-ExecutionPolicy` line in step 3 |
| Google error `redirect_uri_mismatch` | The URI in Google Cloud must match `secrets.toml` **exactly**, including `/oauth2callback` and the port |
| Google error `access_denied` / "app not verified" | Add your email under *Test users* (step 8.3) |
| Port 8501 already in use | `python -m streamlit run app.py --server.port 8502`, then change the port in **both** places: `secrets.toml` and Google Cloud |
| Signed in but "not authorised" | The email in `allowed_emails` must match your Google email exactly (case doesn't matter) |

---

## After it works

Freeze the exact versions that worked so future installs are reproducible:

```powershell
pip freeze > requirements.lock.txt
```

Never commit `secrets.toml`, `*.db`, or real `*.xlsx` / `*.csv` files. `.gitignore` is set up to stop you, and `check_setup.py` verifies it.
