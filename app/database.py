"""
Database configuration for the User Onboarding Backend (Stage 1A).

This module is responsible for:
1. Building the SQLAlchemy engine for PostgreSQL.
2. Creating a reusable session factory.
3. Exposing a `get_db` dependency for FastAPI routes.

Notes:
- This setup uses synchronous SQLAlchemy sessions for simplicity.
- No mock or in-memory database is used.
- By default, it connects to a local PostgreSQL instance.
"""

from collections.abc import Generator
import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


# -----------------------------------------------------------------------------
# Database URL
# -----------------------------------------------------------------------------
# Environment variable support is included for flexibility across environments.
# If DATABASE_URL is not provided, the application falls back to a local
# PostgreSQL connection string using the provided credentials.
#
# IMPORTANT:
# - The password includes "@", so it is URL-encoded as "%40".
# - Update the database name (`vyaapar`) if your local DB uses a different one.
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:Admin%4001@localhost:5432/vyaapar",
)


# -----------------------------------------------------------------------------
# SQLAlchemy engine and session factory
# -----------------------------------------------------------------------------
# `pool_pre_ping=True` helps detect stale DB connections gracefully.
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

# `autoflush=False` and `autocommit=False` are common FastAPI defaults to keep
# transaction control explicit and predictable.
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


# -----------------------------------------------------------------------------
# Declarative base class for ORM models
# -----------------------------------------------------------------------------
class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models in this project."""


def ensure_stage2a_transaction_schema() -> None:
    """
    Backfill missing Stage 2A transaction columns on existing PostgreSQL tables.

    Why this exists:
    - `Base.metadata.create_all()` creates missing tables but does not alter
      existing ones.
    - If `transactions` existed before Stage 2A fields were introduced,
      inserts fail with `UndefinedColumn` errors (e.g., missing `category`).

    Behavior:
    - Checks `information_schema.columns` for required Stage 2A fields.
    - Adds missing columns using `ALTER TABLE ... ADD COLUMN`.

    This is a lightweight compatibility bridge until full migrations are
    introduced (e.g., Alembic).
    """
    required_columns = {
        "category": "VARCHAR(100)",
        "date": "DATE",
        "description": "VARCHAR(500)",
        "source": "VARCHAR(20)",
        "occurred_on": "DATE",
        "status": "VARCHAR(9)",
    }

    column_exists_sql = text(
        """
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'transactions'
          AND column_name = :column_name
        LIMIT 1
        """
    )

    with engine.begin() as connection:
        for column_name, column_type in required_columns.items():
            exists = connection.execute(
                column_exists_sql,
                {"column_name": column_name},
            ).scalar()

            if exists:
                continue

            connection.execute(
                text(
                    f"ALTER TABLE transactions ADD COLUMN {column_name} {column_type}"
                )
            )

        fk_lookup_sql = text(
            """
            SELECT c.conname AS constraint_name,
                   c.confrelid::regclass::text AS referenced_table
            FROM pg_constraint c
            JOIN pg_class t ON c.conrelid = t.oid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE c.contype = 'f'
              AND n.nspname = 'public'
              AND t.relname = 'transactions'
              AND c.conname = 'transactions_business_id_fkey'
            """
        )

        fk_row = connection.execute(fk_lookup_sql).mappings().first()

        if fk_row and fk_row["referenced_table"] != "business_profiles":
            connection.execute(
                text(
                    "ALTER TABLE transactions "
                    "DROP CONSTRAINT IF EXISTS transactions_business_id_fkey"
                )
            )
            connection.execute(
                text(
                    "ALTER TABLE transactions "
                    "ADD CONSTRAINT transactions_business_id_fkey "
                    "FOREIGN KEY (business_id) REFERENCES business_profiles(id) "
                    "ON DELETE CASCADE NOT VALID"
                )
            )

        if not fk_row:
            connection.execute(
                text(
                    "ALTER TABLE transactions "
                    "ADD CONSTRAINT transactions_business_id_fkey "
                    "FOREIGN KEY (business_id) REFERENCES business_profiles(id) "
                    "ON DELETE CASCADE NOT VALID"
                )
            )

        business_profile_columns = {
            "aa_consent_granted": "BOOLEAN DEFAULT FALSE",
            "aa_data": "JSONB",
            "password_hash": "VARCHAR(255)",
        }

        for column_name, column_type in business_profile_columns.items():
            exists = connection.execute(
                text(
                    """
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = 'business_profiles'
                      AND column_name = :column_name
                    LIMIT 1
                    """
                ),
                {"column_name": column_name},
            ).scalar()

            if exists:
                continue

            connection.execute(
                text(
                    f"ALTER TABLE business_profiles ADD COLUMN {column_name} {column_type}"
                )
            )


def ensure_runtime_schema_compatibility() -> None:
    """
    Compatibility wrapper for all runtime schema reconciliation patches.

    Keeps the existing Stage 2A helper name intact while offering a clearer
    function name for current and future startup schema checks.
    """
    ensure_stage2a_transaction_schema()


# -----------------------------------------------------------------------------
# FastAPI DB dependency
# -----------------------------------------------------------------------------
def get_db() -> Generator[Session, None, None]:
    """
    Yield a SQLAlchemy DB session for a single request lifecycle.

    This dependency is used in route handlers via `Depends(get_db)`.
    The session is always closed after request completion, whether the request
    succeeds or fails.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
