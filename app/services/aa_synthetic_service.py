"""Synthetic Account Aggregator (AA) response generator.

This module builds deterministic, realistic synthetic AA payloads in a
REBIT-style shape for consented onboarding users.

Use case in current flow:
- During onboarding, when user consent is explicitly granted, backend stores
    this generated payload under the business profile.

Compatibility note:
- Existing frontend screens read `FI` and `loanAccounts` keys. Those keys are
    preserved while adding a more explicit REBIT-style `FIData` structure.
"""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import uuid4


def _seeded_rng(business_name: str) -> random.Random:
    return random.Random(abs(hash(business_name.lower())) % 10_000_000)


def _generate_statement_lines(
    start_date: date,
    end_date: date,
    account_id: str,
    account_type: str,
    rng: random.Random,
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    cursor = start_date
    opening_balance = 180000.0 + rng.randint(0, 125000)

    while cursor <= end_date:
        weekday = cursor.weekday()
        debit = 0.0
        credit = 0.0
        narration = ""
        category = ""

        if weekday in (0, 2, 4):
            debit = round(rng.uniform(1800, 26500), 2)
            narration = rng.choice(
                [
                    "UPI Vendor Payment",
                    "Utility Bill Payment",
                    "Raw Material Purchase",
                    "Transport Expense",
                    "Salary Disbursement",
                ]
            )
            category = rng.choice(["supplies", "utility", "operations"])

        if weekday in (1, 3) and rng.random() > 0.2:
            credit = round(rng.uniform(7500, 52000), 2)
            narration = rng.choice(
                [
                    "NEFT Customer Settlement",
                    "IMPS Client Payment",
                    "UPI Sales Receipt",
                    "POS Settlement Credit",
                ]
            )
            category = "sales_receipt"

        if account_type == "SAVINGS" and cursor.day in (1, 15) and rng.random() > 0.15:
            credit += round(rng.uniform(1500, 9500), 2)
            if not narration:
                narration = "Interest/Transfer Credit"
                category = "transfer"

        if debit == 0 and credit == 0:
            cursor += timedelta(days=1)
            continue

        net = credit - debit
        closing_balance = round(opening_balance + net, 2)

        entries.append(
            {
                "txnId": f"{account_id}-{cursor.isoformat()}-{len(entries) + 1}",
                "txnDate": cursor.isoformat(),
                "valueDate": cursor.isoformat(),
                "narration": narration,
                "mode": "UPI" if "UPI" in narration else "BANK_TRANSFER",
                "type": "CREDIT" if credit > 0 else "DEBIT",
                "amount": credit if credit > 0 else debit,
                "category": category,
                "balance": closing_balance,
            }
        )

        opening_balance = closing_balance
        cursor += timedelta(days=1)

    return entries


def generate_synthetic_aa_data(business_name: str) -> dict[str, Any]:
    """
    Generate deterministic synthetic AA response payload.

    Parameters
    ----------
    business_name:
        Name of the business being onboarded. Included in account holder fields
        for readability in the dashboard.

    Returns
    -------
    dict[str, Any]
        Structured AA-like payload suitable for storage in PostgreSQL JSONB.
    """
    today = date.today()
    # Explicitly return more than one year to support richer underwriting views.
    months_of_history = 24
    start_date = today - timedelta(days=730)
    rng = _seeded_rng(business_name)

    fi_accounts: list[dict[str, Any]] = []
    account_templates = [
        {
            "accountId": "ACC-SYN-001",
            "fipName": "HDFC Bank Ltd",
            "maskedAccNumber": "XXXXXX1042",
            "ifsc": "HDFC0001042",
            "accountType": "CURRENT",
        },
        {
            "accountId": "ACC-SYN-002",
            "fipName": "ICICI Bank Ltd",
            "maskedAccNumber": "XXXXXX8874",
            "ifsc": "ICIC0008874",
            "accountType": "SAVINGS",
        },
    ]

    for template in account_templates:
        statement_entries = _generate_statement_lines(
            start_date=start_date,
            end_date=today,
            account_id=template["accountId"],
            account_type=template["accountType"],
            rng=rng,
        )
        credits = sum(e["amount"] for e in statement_entries if e["type"] == "CREDIT")
        debits = sum(e["amount"] for e in statement_entries if e["type"] == "DEBIT")
        closing_balance = statement_entries[-1]["balance"] if statement_entries else 0.0

        fi_accounts.append(
            {
                "fiType": "DEPOSIT",
                "accountId": template["accountId"],
                "fipName": template["fipName"],
                "maskedAccNumber": template["maskedAccNumber"],
                "ifsc": template["ifsc"],
                "accountType": template["accountType"],
                "summary": {
                    "periodStart": start_date.isoformat(),
                    "periodEnd": today.isoformat(),
                    "totalCredits": round(credits, 2),
                    "totalDebits": round(debits, 2),
                    "closingBalance": round(closing_balance, 2),
                    "transactionCount": len(statement_entries),
                },
                "statement": statement_entries,
            }
        )

    loan_accounts = [
        {
            "accountType": "LOAN",
            "lender": "Bajaj Finance Ltd",
            "loanType": "BUSINESS_TERM_LOAN",
            "sanctionAmount": 600000.0,
            "principalOutstanding": 420000.0,
            "interestRate": 13.2,
            "emiAmount": 18350.0,
            "repaymentFrequencyDays": 30,
            "lastPaymentDate": (today - timedelta(days=16)).isoformat(),
            "nextDueDate": (today + timedelta(days=14)).isoformat(),
            "tenureRemainingMonths": 30,
            "dpdLast6Months": 0,
        },
        {
            "accountType": "LOAN",
            "lender": "Tata Capital Financial Services Ltd",
            "loanType": "WORKING_CAPITAL",
            "sanctionAmount": 350000.0,
            "principalOutstanding": 225000.0,
            "interestRate": 14.1,
            "emiAmount": 10900.0,
            "repaymentFrequencyDays": 30,
            "lastPaymentDate": (today - timedelta(days=8)).isoformat(),
            "nextDueDate": (today + timedelta(days=22)).isoformat(),
            "tenureRemainingMonths": 24,
            "dpdLast6Months": 1,
        },
    ]

    total_credits = sum(acc["summary"]["totalCredits"] for acc in fi_accounts)
    total_debits = sum(acc["summary"]["totalDebits"] for acc in fi_accounts)

    fi_data = []
    for account in fi_accounts:
        fi_data.append(
            {
                "fiType": account["fiType"],
                "fipId": account["fipName"],
                "maskedAccNumber": account["maskedAccNumber"],
                "linkedAccRef": f"LNK-{account['accountId']}",
                "account": {
                    "type": account["accountType"],
                    "ifsc": account["ifsc"],
                },
                "summary": {
                    "currentBalance": account["summary"]["closingBalance"],
                    "balanceDateTime": datetime.now(timezone.utc).isoformat(),
                    "periodStart": account["summary"]["periodStart"],
                    "periodEnd": account["summary"]["periodEnd"],
                    "totalCredits": account["summary"]["totalCredits"],
                    "totalDebits": account["summary"]["totalDebits"],
                    "transactionCount": account["summary"]["transactionCount"],
                },
                "transactions": account["statement"],
            }
        )

    consent_handle = f"CONSENT-{uuid4()}"
    txn_id = f"AA-SYN-{uuid4()}"

    return {
        "ver": "2.1.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "txnid": txn_id,
        "consent": {
            "consentHandle": consent_handle,
            "status": "ACTIVE",
            "purpose": {
                "code": "101",
                "text": "Cashflow assessment and credit underwriting",
            },
            "consentDate": today.isoformat(),
            "dataLifeDays": 730,
            "fetchFrequency": "ONETIME",
            "dataRange": {
                "from": start_date.isoformat(),
                "to": today.isoformat(),
            },
            "fiTypes": ["DEPOSIT", "LOAN"],
        },
        "ConsentDetail": {
            "consentStart": start_date.isoformat(),
            "consentExpiry": (today + timedelta(days=180)).isoformat(),
            "consentMode": "STORE",
            "consentTypes": ["TRANSACTIONS", "PROFILE", "SUMMARY"],
            "fetchType": "ONETIME",
            "fiTypes": ["DEPOSIT", "LOAN"],
            "DataConsumer": {"id": "vyaapar-fiu"},
            "Customer": {"id": f"{business_name.lower().replace(' ', '')}@onemoney"},
            "Purpose": {
                "code": "101",
                "refUri": "https://api.rebit.org.in/aa/purpose/101.xml",
                "text": "Cash flow and credit risk assessment",
                "Category": {"type": "string"},
            },
            "FIDataRange": {
                "from": start_date.isoformat(),
                "to": today.isoformat(),
            },
            "DataLife": {"unit": "DAY", "value": 730},
            "Frequency": {"unit": "ONETIME", "value": 1},
        },
        "customer": {
            "name": business_name,
            "maskedMobile": "XXXXXX4821",
            "panMasked": "XXXXXX4K9P",
            "gstinMasked": "XXXXXXXXXX1Z5Q",
        },
        "FI": fi_accounts,
        "FIData": fi_data,
        "loanAccounts": loan_accounts,
        "analytics": {
            "periodMonths": months_of_history,
            "aggregateCredits": round(total_credits, 2),
            "aggregateDebits": round(total_debits, 2),
            "netCashflow": round(total_credits - total_debits, 2),
            "cashflowStabilityScore": 74,
            "repaymentBehavior": "good",
        },
        "meta": {
            "specProfile": "REBIT-AA-like synthetic v1",
            "consentHandle": consent_handle,
            "txnid": txn_id,
            "historyDays": 730,
        },
    }
