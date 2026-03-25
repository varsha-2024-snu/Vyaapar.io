"""
Pydantic schemas for the User Onboarding Backend (Stage 1A).

These schemas define request and response validation contracts for the
BusinessProfile API endpoints.
"""

from datetime import date
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LoanEntry(BaseModel):
    """
    Structured representation of a single existing loan.

    Each onboarding request can include multiple loan entries under the
    `existing_loans` list.
    """

    obligation_type: Literal["loan", "insurance"] = "loan"
    loan_name: str = Field(..., min_length=1, max_length=255)
    loan_amount: float = Field(..., ge=0)
    interest_rate: float = Field(..., ge=0)
    late_payment_penalty_rate: float | None = Field(default=None, ge=0)
    emi_amount: float | None = Field(default=None, ge=0)
    payment_timeline_days: int | None = Field(default=None, ge=1)
    last_payment_date: date | None = None


class ObligationAppendRequest(BaseModel):
    obligation: LoanEntry


class IntelligentInsightRequest(BaseModel):
    enabled: bool = True


class BusinessProfileBase(BaseModel):
    """
    Shared fields for onboarding profile payloads.

    `existing_loans` is represented as a list of structured loan objects.
    """

    business_name: str = Field(..., min_length=1, max_length=255)
    business_description: str = Field(..., min_length=1)
    existing_loans: list[LoanEntry] = Field(default_factory=list)
    current_cash_available: float
    future_growth_goals: str = Field(..., min_length=1)


class BusinessProfileCreate(BusinessProfileBase):
    aa_consent_granted: bool = False
    aa_data: dict[str, Any] | None = None


    """Request payload for business onboarding + auth credential creation."""

    password: str = Field(..., min_length=8, max_length=128)
    aa_consent_text: str | None = Field(
        default=None,
        description="User-entered consent phrase. Exact match 'i consent' enables AA pull.",
    )
    aa_consent_granted: bool = False
    aa_data: dict[str, Any] | None = None


class BusinessProfileRead(BusinessProfileBase):
    """
    Response schema for reading a stored business onboarding profile.

    Includes the generated UUID primary key from the database.
    """

    id: UUID
    aa_consent_granted: bool = False
    aa_data: dict[str, Any] | None = None

    # Enables model serialization directly from ORM objects.
    model_config = ConfigDict(from_attributes=True)


class LoginResponse(BaseModel):
    """
    Response payload returned by the login lookup endpoint.

    This enables frontend clients to map a business name to its persistent
    `business_id` and use it for subsequent transaction operations.
    """

    business_id: UUID
    business_name: str
    current_cash_available: float
    existing_loans: list[LoanEntry] = Field(default_factory=list)
    aa_consent_granted: bool = False
    aa_data: dict[str, Any] | None = None


class AuthLoginRequest(BaseModel):
    """Request body for business authentication."""

    business_name: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=1)


class AuthLoginResponse(BaseModel):
    """JWT login response containing token and business profile payload."""

    access_token: str
    token_type: str = "bearer"
    profile: LoginResponse


class TransactionBase(BaseModel):
    """
    Shared transaction fields used across create/read schemas.

    Constraints:
    - `type` is either `inflow` or `outflow`.
    - `source` is either `manual` or `image`.
    """

    business_id: UUID
    type: Literal["inflow", "outflow"]
    amount: float = Field(..., ge=0)
    category: str = Field(..., min_length=1, max_length=100)
    date: date
    description: str = Field(..., min_length=1, max_length=500)
    source: Literal["manual", "image"]


class TransactionCreateManual(BaseModel):
    """
    Request payload for manual transaction creation.

    `source` is not user-provided here and is enforced as `manual` in the API
    route to avoid client-side spoofing.
    """

    business_id: UUID
    type: Literal["inflow", "outflow"]
    amount: float = Field(..., ge=0)
    category: str = Field(..., min_length=1, max_length=100)
    date: date
    description: str = Field(..., min_length=1, max_length=500)


class TransactionCreate(TransactionBase):
    """
    Internal/normalized create schema used by backend routes before persistence.

    This schema is useful when constructing transactions from multiple sources
    (manual form data or AI-extracted image data).
    """


class TransactionRead(TransactionBase):
    """
    Response payload for transaction records returned from PostgreSQL.
    """

    id: UUID

    model_config = ConfigDict(from_attributes=True)
