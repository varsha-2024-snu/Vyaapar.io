"""
SQLAlchemy ORM models for the User Onboarding Backend (Stage 1A).

This file defines the `BusinessProfile` model, which stores onboarding data
submitted by the frontend and persists it in PostgreSQL.
"""

import uuid
from datetime import date as dt_date

from sqlalchemy import Date, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class BusinessProfile(Base):
    """
    ORM model for user business onboarding details.

    Fields:
    - id: UUID primary key.
    - business_name: Business display name.
    - business_description: Free-form description of the business.
    - existing_loans: JSON array payload (strings/floats/object items) to keep
      loan details flexible in Stage 1A.
    - current_cash_available: Current liquid cash value.
    - future_growth_goals: Free-form text describing growth goals.
    """

    __tablename__ = "business_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
        doc="Unique identifier for each business profile.",
    )

    business_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Official or commonly used name of the business.",
    )

    business_description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        doc="High-level business description provided by the user.",
    )

    password_hash: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        doc="BCrypt hash for business login authentication.",
    )

    existing_loans: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        doc="Flexible JSON payload for existing loan entries.",
    )

    current_cash_available: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        doc="Current cash available to the business.",
    )

    future_growth_goals: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        doc="Future growth plans and goals entered by the user.",
    )

    aa_consent_granted: Mapped[bool] = mapped_column(
        nullable=False,
        default=False,
        doc="Whether user has explicitly consented to pull Account Aggregator data.",
    )

    aa_data: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        doc="Synthetic/real Account Aggregator payload attached to this profile.",
    )

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="business",
        cascade="all, delete-orphan",
        doc="All financial transactions associated with this business profile.",
    )


class Transaction(Base):
    """
    ORM model representing a business financial transaction.

    Stage 2A supports two transaction sources:
    - `manual`: entered by user through a form.
    - `image`: extracted from uploaded receipt/invoice images via Gemini.

    The transaction `type` is expected to be either `inflow` or `outflow`.
    """

    __tablename__ = "transactions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
        doc="Unique identifier for each transaction.",
    )

    business_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("business_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Foreign key reference to BusinessProfile.id.",
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Transaction direction: 'inflow' or 'outflow'.",
    )

    amount: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        doc="Monetary amount of the transaction.",
    )

    occurred_on: Mapped[dt_date] = mapped_column(
        Date,
        nullable=False,
        default=dt_date.today,
        doc="Legacy required date field; synchronized with transaction date.",
    )

    category: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="Transaction category, e.g., software, utility, supplies.",
    )

    date: Mapped[dt_date] = mapped_column(
        Date,
        nullable=False,
        doc="Transaction date.",
    )

    description: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        doc="Human-readable transaction description.",
    )

    source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Transaction source: 'manual' or 'image'.",
    )

    status: Mapped[str] = mapped_column(
        String(9),
        nullable=False,
        default="confirmed",
        doc="Legacy transaction status field used by existing DB schema.",
    )

    business: Mapped[BusinessProfile] = relationship(
        back_populates="transactions",
        doc="Parent business profile for this transaction.",
    )
