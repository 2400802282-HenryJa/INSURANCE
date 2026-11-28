"""Pre-flight check for Henry's Insurance Hub. Run:  python check_setup.py
Prints PASS / WARN / FAIL lines. NEVER prints secret values."""
import sys
import importlib.metadata as md
from pathlib import Path

ROOT = Path(__file__).resolve().parent
results = []  # (level, message)


def add(level, msg):
    results.append((level, msg))


# 1. Python version (Streamlit docs list 3.11+ as supported)
v = sys.version_info
if (v.major, v.minor) >= (3, 11):
    add("PASS", f"Python {v.major}.{v.minor}.{v.micro}")
else:
    add("FAIL", f"Python {v.major}.{v.minor} is too old; install Python 3.12 and recreate .venv")

# 2. Virtual environment active
in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
add("PASS" if in_venv else "WARN", "Virtual environment is active" if in_venv
    else "No virtual environment active (run .\\.venv\\Scripts\\Activate.ps1)")

# 3. Packages
for pkg in ["streamlit", "sqlalchemy", "pandas", "openpyxl", "Authlib", "psycopg"]:
    try:
        add("PASS", f"{pkg} {md.version(pkg)}")
    except md.PackageNotFoundError:
        level = "WARN" if pkg == "psycopg" else "FAIL"
        add(level, f"{pkg} not installed (pip install -r requirements.txt)")

# 4. Secrets file
secrets_path = ROOT / ".streamlit" / "secrets.toml"
def is_placeholder(val):
    v = str(val).strip().lower()
    return v in ("", "xxx") or "replace_with" in v or v.startswith("your_") or "example" in v


cfg = None
if not secrets_path.exists():
    add("FAIL", ".streamlit/secrets.toml not found (copy from secrets.toml.example)")
else:
    try:
        import tomllib
        cfg = tomllib.loads(secrets_path.read_text(encoding="utf-8"))
        add("PASS", "secrets.toml parses as valid TOML")
    except Exception as exc:  # noqa: BLE001
        add("FAIL", f"secrets.toml is not valid TOML: {exc.__class__.__name__}")

if cfg is not None:
    auth = cfg.get("auth", {})
    for key in ["redirect_uri", "cookie_secret", "client_id", "client_secret", "server_metadata_url"]:
        val = str(auth.get(key, ""))
        if not val:
            add("FAIL", f"[auth] {key} is missing")
        elif is_placeholder(val):
            add("FAIL", f"[auth] {key} still contains placeholder text")
        else:
            add("PASS", f"[auth] {key} is set")
    if len(str(auth.get("cookie_secret", ""))) < 32:
        add("FAIL", "[auth] cookie_secret should be a random string of 32+ characters")
    ru = str(auth.get("redirect_uri", ""))
    if ru and not ru.endswith("/oauth2callback"):
        add("FAIL", "[auth] redirect_uri must end with /oauth2callback")
    if ru.startswith("http://") and "localhost" not in ru and "127.0.0.1" not in ru:
        add("FAIL", "[auth] redirect_uri uses http:// on a non-local host; production needs https://")
    cid = str(auth.get("client_id", ""))
    if cid and not cid.endswith(".apps.googleusercontent.com"):
        add("WARN", "[auth] client_id does not end in .apps.googleusercontent.com; check you copied the Web client ID")

    emails = cfg.get("app", {}).get("allowed_emails", [])
    if not emails:
        add("FAIL", "[app] allowed_emails is empty; nobody can sign in")
    elif any(is_placeholder(e) or "@" not in str(e) for e in emails):
        add("FAIL", "[app] allowed_emails still contains a placeholder or an invalid address")
    else:
        add("PASS", f"[app] allowed_emails has {len(emails)} address(es)")

# 5. Git safety
gi = ROOT / ".gitignore"
text = gi.read_text(encoding="utf-8") if gi.exists() else ""
for pattern in [".streamlit/secrets.toml", "*.db", ".env", "*.xlsx", "*.csv"]:
    add("PASS" if pattern in text else "FAIL", f".gitignore protects {pattern}")

# Report
order = {"FAIL": 0, "WARN": 1, "PASS": 2}
for level, msg in sorted(results, key=lambda r: order[r[0]]):
    print(f"[{level}] {msg}")
fails = sum(1 for l, _ in results if l == "FAIL")
warns = sum(1 for l, _ in results if l == "WARN")
print(f"\n{fails} FAIL, {warns} WARN, {sum(1 for l, _ in results if l == 'PASS')} PASS")
sys.exit(1 if fails else 0)
