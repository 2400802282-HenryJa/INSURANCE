import os
from datetime import datetime, timezone
from sqlalchemy import create_engine, event, String, Text, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

def now_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Base(DeclarativeBase):
    pass

class Company(Base):
    __tablename__ = "companies"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    sector: Mapped[str] = mapped_column(String(150), default="")
    priority: Mapped[str] = mapped_column(String(30), default="")
    location: Mapped[str] = mapped_column(String(255), default="")
    insurance_interests: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    contacts: Mapped[list["Contact"]] = relationship(back_populates="company", cascade="all, delete-orphan")

class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (UniqueConstraint("company_id", "email", name="uq_company_email"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    email: Mapped[str] = mapped_column(String(320), index=True)
    phone: Mapped[str] = mapped_column(String(50), default="")
    campaign_status: Mapped[str] = mapped_column(String(40), default="Not Contacted")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    company: Mapped["Company"] = relationship(back_populates="contacts")

class Activity(Base):
    __tablename__ = "activities"
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    company_name: Mapped[str] = mapped_column(String(255))
    activity_type: Mapped[str] = mapped_column(String(50))
    outcome: Mapped[str] = mapped_column(String(60))
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(320), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)

def normalise_db_url(url: str) -> str:
    """Hosts often hand out postgres:// or postgresql:// URLs. SQLAlchemy would then
    try the old psycopg2 driver, but this project installs psycopg v3, so force it."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url

def get_engine():
    url = os.getenv("DATABASE_URL", "")
    if not url:
        try:
            import streamlit as st
            url = st.secrets.get("database", {}).get("url", "")
        except Exception:
            pass
    if not url:
        url = "sqlite:///insurance_hub.db"
    url = normalise_db_url(url)
    opts = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        opts["connect_args"] = {"check_same_thread": False}
    engine = create_engine(url, **opts)
    if url.startswith("sqlite"):
        # SQLite ignores foreign keys unless asked; turn them on so integrity is enforced.
        @event.listens_for(engine, "connect")
        def _enable_sqlite_fk(dbapi_conn, _record):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    return engine

def SessionLocal(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

def init_db(engine):
    Base.metadata.create_all(engine)
