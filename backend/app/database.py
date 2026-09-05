import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session, sessionmaker, declarative_base

# Load backend/.env before reading configuration. The file is intentionally
# excluded from version control because it contains the database password.
load_dotenv()

# Use environment variable or default local sqlite connection for development.
SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./syam_infra.db")

# SQLAlchemy 1.4+ requires "postgresql://" instead of "postgres://"
if SQLALCHEMY_DATABASE_URL.startswith("postgres://"):
    SQLALCHEMY_DATABASE_URL = SQLALCHEMY_DATABASE_URL.replace("postgres://", "postgresql://", 1)

if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
    engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(SQLALCHEMY_DATABASE_URL)

# Keep a local SQLite copy when the primary database is PostgreSQL/Supabase.
LOCAL_DATABASE_URL = "sqlite:///./syam_infra.db"
local_engine = create_engine(
    LOCAL_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
MIRROR_TO_LOCAL = not SQLALCHEMY_DATABASE_URL.startswith("sqlite")


def mirror_to_local():
    """Replace the local backup with the committed primary database contents."""
    if not MIRROR_TO_LOCAL:
        return

    with engine.connect() as source, local_engine.begin() as target:
        for table in reversed(Base.metadata.sorted_tables):
            target.execute(delete(table))
        for table in Base.metadata.sorted_tables:
            rows = source.execute(table.select()).mappings().all()
            if rows:
                target.execute(table.insert(), [dict(row) for row in rows])


class MirroredSession(Session):
    """Commit to Supabase first, then synchronously update the SQLite backup."""
    def commit(self):
        super().commit()
        mirror_to_local()


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=MirroredSession if MIRROR_TO_LOCAL else Session,
)

Base = declarative_base()

# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
