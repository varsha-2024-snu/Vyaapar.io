"""
FastAPI application entrypoint for User Onboarding Backend (Stage 1A).

This module provides:
- App initialization.
- CORS middleware for local React frontends.
- Database table initialization.
- Onboarding API endpoints backed directly by PostgreSQL.

Endpoints:
- POST /api/onboarding
- GET  /api/onboarding/{id}
"""

from uuid import UUID
from typing import Any

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile, status
from jose import JWTError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .database import Base, engine, ensure_runtime_schema_compatibility, get_db
from .models import BusinessProfile, Transaction
from .schemas import (
    AuthLoginRequest,
    AuthLoginResponse,
    BusinessProfileCreate,
    BusinessProfileRead,
    IntelligentInsightRequest,
    LoginResponse,
    ObligationAppendRequest,
    TransactionCreate,
    TransactionCreateManual,
    TransactionRead,
)
from .security import create_access_token, decode_access_token, get_password_hash, verify_password
from .services.aa_synthetic_service import generate_synthetic_aa_data
from .services.gemini_service import GeminiExtractionError, extract_receipt_data
from .services.intelligent_insight_service import (
    IntelligentInsightError,
    generate_intelligent_obligation_insights,
)


# -----------------------------------------------------------------------------
# Application setup
# -----------------------------------------------------------------------------
app = FastAPI(
    title="Vyaapar User Onboarding Backend",
    version="1.0.0",
    description=(
        "Stage 1A backend APIs for collecting and retrieving onboarding data "
        "from PostgreSQL."
    ),
)


# -----------------------------------------------------------------------------
# CORS configuration
# -----------------------------------------------------------------------------
# Only local frontend development origins are allowed as required.
allowed_origins = [
    "http://localhost:3000",
    "http://localhost:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -----------------------------------------------------------------------------
# Database initialization
# -----------------------------------------------------------------------------
# Ensures required tables exist when the application starts.
# For production-grade schema evolution, migrate to Alembic in later stages.
Base.metadata.create_all(bind=engine)
ensure_runtime_schema_compatibility()


# -----------------------------------------------------------------------------
# API routes
# -----------------------------------------------------------------------------
def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header.",
        )

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization must be in 'Bearer <token>' format.",
        )
    return token


def get_current_business(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> BusinessProfile:
    token = _extract_bearer_token(authorization)
    try:
        subject_id = decode_access_token(token)
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
        ) from exc

    profile = db.query(BusinessProfile).filter(BusinessProfile.id == subject_id).first()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated business not found.",
        )
    return profile


@app.post(
    "/api/onboarding",
    response_model=BusinessProfileRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create business onboarding profile",
)
def create_onboarding_profile(
    payload: BusinessProfileCreate,
    db: Session = Depends(get_db),
) -> BusinessProfile:
    """
    Persist a new business onboarding profile directly in PostgreSQL.

    Flow:
    1. Validate incoming payload via Pydantic.
    2. Map payload to SQLAlchemy ORM model.
    3. Insert row in PostgreSQL.
    4. Return stored entity including generated UUID.
    """
    payload_dict = payload.model_dump(
        mode="json",
        exclude={"aa_consent_text", "password", "aa_consent_granted", "aa_data"}
    )

    aa_consent_text = (payload.aa_consent_text or "").strip().lower()
    aa_consent_granted = aa_consent_text == "i consent"
    aa_data = generate_synthetic_aa_data(payload.business_name) if aa_consent_granted else None

    existing_loans = list(payload_dict.get("existing_loans", []))
    if aa_data:
        aa_loans = aa_data.get("loanAccounts", [])
        for aa_loan in aa_loans:
            existing_loans.append(
                {
                    "loan_name": aa_loan.get("lender", "AA Loan"),
                    "loan_amount": float(aa_loan.get("principalOutstanding", 0)),
                    "interest_rate": float(aa_loan.get("interestRate", 0)),
                    "payment_timeline_days": int(aa_loan.get("repaymentFrequencyDays", 30)),
                    "last_payment_date": aa_loan.get("lastPaymentDate"),
                }
            )

    payload_dict["existing_loans"] = existing_loans
    payload_dict["aa_consent_granted"] = aa_consent_granted
    payload_dict["aa_data"] = aa_data
    payload_dict["password_hash"] = get_password_hash(payload.password)

    profile = BusinessProfile(**payload_dict)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@app.get(
    "/api/onboarding/{id}",
    response_model=BusinessProfileRead,
    summary="Get business onboarding profile by ID",
)
def get_onboarding_profile(
    id: UUID,
    db: Session = Depends(get_db),
    current_business: BusinessProfile = Depends(get_current_business),
) -> BusinessProfile:
    """
    Retrieve a business onboarding profile from PostgreSQL by UUID.

    Returns 404 if no profile exists for the provided ID.
    """
    profile = db.query(BusinessProfile).filter(BusinessProfile.id == id).first()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Business profile with id '{id}' was not found.",
        )
    if profile.id != current_business.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not allowed to access another business profile.",
        )
    return profile


@app.post(
    "/api/onboarding/{id}/obligations",
    response_model=BusinessProfileRead,
    summary="Add loan or insurance obligation to business profile",
)
def add_business_obligation(
    id: UUID,
    payload: ObligationAppendRequest,
    db: Session = Depends(get_db),
    current_business: BusinessProfile = Depends(get_current_business),
) -> BusinessProfile:
    profile = db.query(BusinessProfile).filter(BusinessProfile.id == id).first()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Business profile with id '{id}' was not found.",
        )
    if profile.id != current_business.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not allowed to update another business profile.",
        )

    obligations = list(profile.existing_loans or [])
    obligations.append(payload.obligation.model_dump(mode="json"))
    profile.existing_loans = obligations

    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@app.post(
    "/api/onboarding/{id}/intelligent-insight",
    summary="Generate scraper + Gemini based intelligent obligation ranking",
)
def get_intelligent_insight(
    id: UUID,
    payload: IntelligentInsightRequest,
    db: Session = Depends(get_db),
    current_business: BusinessProfile = Depends(get_current_business),
) -> dict[str, Any]:
    profile = db.query(BusinessProfile).filter(BusinessProfile.id == id).first()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Business profile with id '{id}' was not found.",
        )
    if profile.id != current_business.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not allowed to access another business profile.",
        )

    if not payload.enabled:
        return {
            "enabled": False,
            "keywords": [],
            "important_insights": [],
            "ai_ranking": [],
            "overall_reasoning": "Intelligent insight is disabled.",
        }

    try:
        insights = generate_intelligent_obligation_insights(
            business_description=profile.business_description,
            obligations=profile.existing_loans or [],
            current_cash_available=profile.current_cash_available,
        )
        return {
            "enabled": True,
            **insights,
        }
    except IntelligentInsightError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@app.post(
    "/api/auth/login",
    response_model=AuthLoginResponse,
    summary="Authenticate business and return JWT token",
)
def auth_login(
    payload: AuthLoginRequest,
    db: Session = Depends(get_db),
) -> AuthLoginResponse:
    """Authenticate using business_name + password and return a JWT."""
    profile = (
        db.query(BusinessProfile)
        .filter(BusinessProfile.business_name == payload.business_name)
        .first()
    )
    if profile is None or not verify_password(payload.password, profile.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid business name or password.",
        )

    token = create_access_token(subject=str(profile.id))
    profile_payload = LoginResponse(
        business_id=profile.id,
        business_name=profile.business_name,
        current_cash_available=profile.current_cash_available,
        existing_loans=profile.existing_loans or [],
        aa_consent_granted=profile.aa_consent_granted,
        aa_data=profile.aa_data,
    )

    return AuthLoginResponse(access_token=token, profile=profile_payload)


@app.get("/api/login/{business_name}")
def login_by_business_name(business_name: str) -> dict[str, str]:
    """Legacy endpoint intentionally disabled in favor of secure JWT auth."""
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail=(
            "This endpoint is deprecated. Use POST /api/auth/login with "
            "business_name and password."
        ),
    )


@app.post(
    "/api/transactions/manual",
    response_model=TransactionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a manual transaction",
)
def create_manual_transaction(
    payload: TransactionCreateManual,
    db: Session = Depends(get_db),
    current_business: BusinessProfile = Depends(get_current_business),
) -> Transaction:
    """
    Save a manually entered transaction directly to PostgreSQL.

    The backend enforces `source='manual'` to preserve provenance integrity.
    """
    business = (
        db.query(BusinessProfile)
        .filter(BusinessProfile.id == payload.business_id)
        .first()
    )
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Business profile with id '{payload.business_id}' was not found.",
        )
    if current_business.id != business.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot create transactions for another business.",
        )

    normalized = TransactionCreate(
        business_id=payload.business_id,
        type=payload.type,
        amount=payload.amount,
        category=payload.category,
        date=payload.date,
        description=payload.description,
        source="manual",
    )

    transaction = Transaction(
        **normalized.model_dump(),
        occurred_on=normalized.date,
        status="confirmed",
    )

    if normalized.type == "outflow":
        business.current_cash_available -= normalized.amount
    else:
        business.current_cash_available += normalized.amount

    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


@app.post(
    "/api/transactions/upload",
    response_model=TransactionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload receipt image and create extracted transaction",
)
async def create_transaction_from_upload(
    business_id: UUID = Form(...),
    transaction_type: str = Form("outflow"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_business: BusinessProfile = Depends(get_current_business),
) -> Transaction:
    """
    Create an outflow transaction from a receipt image using Gemini extraction.

    Flow:
    1. Validate the referenced business profile exists.
    2. Read uploaded file bytes.
    3. Extract structured fields from Gemini.
    4. Normalize to the transaction contract (`source='image'`, `type='outflow'`).
    5. Persist the transaction to PostgreSQL.
    """
    business = db.query(BusinessProfile).filter(BusinessProfile.id == business_id).first()
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Business profile with id '{business_id}' was not found.",
        )
    if current_business.id != business.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot create transactions for another business.",
        )

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    try:
        normalized_type = transaction_type.strip().lower()
        if normalized_type not in {"inflow", "outflow"}:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="transaction_type must be either 'inflow' or 'outflow'.",
            )

        extracted = extract_receipt_data(image_bytes)
        normalized = TransactionCreate(
            business_id=business_id,
            type=normalized_type,
            amount=extracted["amount"],
            category=extracted["category"],
            date=extracted["date"],
            description=extracted["description"],
            source="image",
        )
    except GeminiExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    transaction = Transaction(
        **normalized.model_dump(),
        occurred_on=normalized.date,
        status="confirmed",
    )

    if normalized.type == "outflow":
        business.current_cash_available -= normalized.amount
    else:
        business.current_cash_available += normalized.amount

    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction
