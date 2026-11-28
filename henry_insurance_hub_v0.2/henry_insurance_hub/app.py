import streamlit as st
import pandas as pd
from sqlalchemy import select, func
from db import get_engine, init_db, SessionLocal, Company, Contact, Activity

st.set_page_config(page_title="Henry | Insurance Hub", page_icon="🛡️", layout="wide")

def _allowed_emails():
    """Allowlist lives server-side in secrets.toml. Missing/invalid secrets => empty list => deny."""
    try:
        raw = st.secrets.get("app", {}).get("allowed_emails", [])
    except Exception:
        raw = []
    return [str(x).strip().lower() for x in raw]

def require_authorised_google_user():
    # If [auth] is not configured, st.user has no is_logged_in attribute. Fail CLOSED with guidance.
    try:
        logged_in = st.user.is_logged_in
    except Exception:
        logged_in = None
    if logged_in is None:
        st.title("🛡️ Henry's Insurance Business Hub")
        st.error("Google sign-in is not configured yet, so the app is locked.")
        st.markdown("Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`, fill in the "
                    "`[auth]` and `[app]` sections, restart Streamlit, then run `python check_setup.py`.")
        st.stop()

    if not logged_in:
        st.title("🛡️ Henry's Insurance Business Hub")
        st.subheader("Private workspace")
        st.write("Sign in with your authorised Google account.")
        st.button("Continue with Google", on_click=st.login, type="primary")
        st.stop()

    email = str(getattr(st.user, "email", "") or "").strip().lower()
    verified = bool(getattr(st.user, "email_verified", False))
    if not email or not verified or email not in _allowed_emails():
        st.error("This Google account is not authorised to access this workspace.")
        st.button("Sign out", on_click=st.logout)
        st.stop()
    return email

email = require_authorised_google_user()
@st.cache_resource(show_spinner=False)
def get_database():
    """Build the engine and create tables ONCE per server process, not on every click."""
    eng = get_engine()
    init_db(eng)
    return eng, SessionLocal(eng)

engine, Session = get_database()

st.sidebar.title("🛡️ Insurance Hub")
st.sidebar.caption(email)
page = st.sidebar.radio("Workspace", ["Overview", "Companies & Prospects", "Import Prospects", "Activity Log", "Settings"])
st.sidebar.button("Sign out", on_click=st.logout)

with Session() as db:
    if page == "Overview":
        st.title("Insurance Business Intelligence")
        st.caption("Corporate prospecting, relationship management and sales operations.")
        cols = st.columns(3)
        cols[0].metric("Companies", db.scalar(select(func.count()).select_from(Company)) or 0)
        cols[1].metric("Contact records", db.scalar(select(func.count()).select_from(Contact)) or 0)
        cols[2].metric("Activities logged", db.scalar(select(func.count()).select_from(Activity)) or 0)
        cols = st.columns(3)
        for col, status in zip(cols, ["Selected", "Sent", "Responded"]):
            count = db.scalar(select(func.count()).select_from(Contact).where(Contact.campaign_status == status)) or 0
            col.metric(f"Contacts: {status}", count)
        st.info("Mark a contact as Sent only after the outreach has actually been sent.")
        st.subheader("Recent activity")
        acts = db.scalars(select(Activity).order_by(Activity.created_at.desc()).limit(10)).all()
        st.dataframe([{"Date": a.created_at, "Company": a.company_name, "Type": a.activity_type, "Outcome": a.outcome, "Notes": a.notes} for a in acts], hide_index=True)

    elif page == "Companies & Prospects":
        st.title("Companies & Prospects")
        term = st.text_input("Search company or sector")
        q = select(Company)
        if term:
            q = q.where(Company.name.ilike(f"%{term}%") | Company.sector.ilike(f"%{term}%"))
        companies = db.scalars(q.order_by(Company.name).limit(500)).all()
        st.dataframe([{"Company": c.name, "Sector": c.sector, "Priority": c.priority, "Location": c.location, "Insurance interests": c.insurance_interests} for c in companies], hide_index=True)
        st.divider()
        with st.form("new_company"):
            st.subheader("Add company")
            name = st.text_input("Company name *")
            sector = st.text_input("Sector")
            priority = st.selectbox("Priority", ["High", "Medium", "Low", "Unclassified"])
            location = st.text_input("Location")
            if st.form_submit_button("Save company"):
                if not name.strip():
                    st.error("Company name is required.")
                elif db.scalar(select(Company).where(func.lower(Company.name) == name.strip().lower())):
                    st.warning("Company already exists.")
                else:
                    db.add(Company(name=name.strip(), sector=sector.strip(), priority=priority, location=location.strip()))
                    db.commit()
                    st.success("Company saved.")
                    st.rerun()

    elif page == "Import Prospects":
        st.title("Import Prospect Workbook")
        st.write("Upload your Excel or CSV prospect list. Existing company/email combinations are skipped.")
        st.warning("For your workbook, the importer looks for the 'Email List (mail merge)' sheet and header row 4. Review the preview before importing.")
        upload = st.file_uploader("Select .xlsx or .csv", type=["xlsx", "csv"])
        if upload:
            try:
                if upload.name.lower().endswith(".xlsx"):
                    book = pd.ExcelFile(upload)
                    sheet = "Email List (mail merge)" if "Email List (mail merge)" in book.sheet_names else book.sheet_names[0]
                    df = pd.read_excel(upload, sheet_name=sheet, header=3)
                else:
                    df = pd.read_csv(upload)
                df.columns = [str(c).strip() for c in df.columns]
                st.dataframe(df.head(12))
                if not {"Company", "Email"}.issubset(df.columns):
                    st.error("Required columns Company and Email were not found.")
                elif st.button("Import valid records", type="primary"):
                    new_co = new_contacts = skipped = 0
                    for _, row in df.iterrows():
                        company_name = str(row.get("Company", "")).strip()
                        address = str(row.get("Email", "")).strip().lower()
                        if not company_name or company_name.lower() == "nan" or "@" not in address:
                            skipped += 1
                            continue
                        company = db.scalar(select(Company).where(func.lower(Company.name) == company_name.lower()))
                        if not company:
                            def val(k):
                                v = row.get(k, "")
                                return "" if pd.isna(v) else str(v).strip()
                            company = Company(name=company_name, sector=val("Business type"), priority=val("Priority"), insurance_interests=val("Insurance covers to pitch"))
                            db.add(company)
                            db.flush()
                            new_co += 1
                        existing = db.scalar(select(Contact).where(Contact.company_id == company.id, func.lower(Contact.email) == address))
                        if existing:
                            skipped += 1
                            continue
                        cp = row.get("Contact Person", "")
                        cp = "" if pd.isna(cp) else str(cp).strip()
                        target = str(row.get("Target", "")).strip().lower()
                        status = "Selected" if target in ["yes", "true", "1", "target"] else "Not Contacted"
                        db.add(Contact(company_id=company.id, name=cp, email=address, campaign_status=status))
                        new_contacts += 1
                    db.commit()
                    st.success(f"Imported {new_co} companies and {new_contacts} contacts. Skipped {skipped} invalid or duplicate rows.")
            except Exception as exc:
                st.error(f"Import failed: {exc}")

    elif page == "Activity Log":
        st.title("Activity Log")
        companies = db.scalars(select(Company).order_by(Company.name)).all()
        company_map = {c.name: c.id for c in companies}
        with st.form("activity"):
            company_name = st.selectbox("Company", [""] + list(company_map))
            kind = st.selectbox("Activity", ["Email", "Phone call", "Meeting", "WhatsApp", "Other"])
            outcome = st.selectbox("Outcome", ["Attempted", "Sent", "Responded", "Interested", "Meeting booked", "Quotation requested", "Not interested", "Opted out"])
            notes = st.text_area("Notes (avoid unnecessary personal or sensitive information)")
            if st.form_submit_button("Record activity"):
                if not company_name:
                    st.error("Select a company.")
                else:
                    db.add(Activity(company_id=company_map[company_name], company_name=company_name, activity_type=kind, outcome=outcome, notes=notes.strip(), created_by=email))
                    db.commit()
                    st.success("Activity recorded.")
                    st.rerun()
        acts = db.scalars(select(Activity).order_by(Activity.created_at.desc()).limit(200)).all()
        st.dataframe([{"Date": a.created_at, "Company": a.company_name, "Type": a.activity_type, "Outcome": a.outcome, "Notes": a.notes} for a in acts], hide_index=True)

    else:
        st.title("Settings & Security")
        st.caption(f"Streamlit {st.__version__} · database engine: {engine.dialect.name} · signed in as {email}")
        st.markdown("""
        - Google OpenID Connect authenticates users.
        - A server-side allowlist authorises access.
        - Secrets and database credentials must never be committed to Git.
        - Start with prospect data and synthetic test data.
        - Obtain ICEA approval before storing real client information or connecting company systems.
        - This is not an ICEA underwriting, quotation or policy administration system.
        """)
