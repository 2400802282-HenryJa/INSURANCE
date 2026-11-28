# Henry's Insurance Business Hub — MVP

## Run locally
Requires Python 3.11 or newer (Streamlit's docs list 3.11-3.15). **Windows users: follow `SETUP_WINDOWS.md`.**

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`, then configure Google OAuth.

In Google Cloud, create an OAuth client of type Web application. For local development:
- Authorised JavaScript origin: `http://localhost:8501`
- Authorised redirect URI: `http://localhost:8501/oauth2callback`

Add your Google account as a test user and put its verified email in `[app].allowed_emails`.

Run:
```bash
streamlit run app.py
```

## Database
Local default is SQLite. For production, use PostgreSQL and set `DATABASE_URL` in your hosting provider's secret manager, e.g.:
`postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE`

Never commit `.streamlit/secrets.toml`, credentials, `.env` files or database files.

## Prospect import
The importer reads `Email List (mail merge)` with the header on Excel row 4, or the first CSV row. Required columns: `Company`, `Email`. Optional: `Contact Person`, `Priority`, `Business type`, `Insurance covers to pitch`, `Target`. Target values Yes/True/1/Target are imported as Selected. No records are marked Sent by importing.

## Security and limitations
- Deploy as a separate app and link to it from Google Sites.
- Do not embed this Streamlit app: native Streamlit authentication is not supported for embedded apps.
- Access requires both Google sign-in and a server-side email allowlist.
- Use HTTPS and managed secrets in production.
- Obtain ICEA approval before processing real client records or integrating ICEA systems.
- This starter is not an official ICEA underwriting, quotation or policy administration system.
- Production hardening still needed: role-based access, audit-grade logs, backups, retention/deletion controls, security review and monitoring.
