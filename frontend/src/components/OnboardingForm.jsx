import { useMemo, useState } from 'react'

const createLoanRow = () => ({
  loan_name: '',
  loan_amount: '',
  interest_rate: '',
  payment_timeline_days: '',
  last_payment_date: '',
})

const DEFAULT_FORM = {
  business_name: '',
  password: '',
  business_description: '',
  existing_loans: [createLoanRow()],
  current_cash_available: '',
  future_growth_goals: '',
  aa_consent_text: '',
}

export default function OnboardingForm({ onRegistered, onBackToLogin }) {
  const [form, setForm] = useState(DEFAULT_FORM)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [status, setStatus] = useState({ type: '', message: '' })

  const apiUrl = useMemo(() => {
    const base = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
    return `${base}/api/onboarding`
  }, [])

  const handleChange = (event) => {
    const { name, value } = event.target
    setForm((prev) => ({ ...prev, [name]: value }))
  }

  const handleLoanChange = (index, field, value) => {
    setForm((prev) => {
      const updatedLoans = [...prev.existing_loans]
      updatedLoans[index] = {
        ...updatedLoans[index],
        [field]: value,
      }

      return {
        ...prev,
        existing_loans: updatedLoans,
      }
    })
  }

  const addLoanRow = () => {
    setForm((prev) => ({
      ...prev,
      existing_loans: [...prev.existing_loans, createLoanRow()],
    }))
  }

  const removeLoanRow = (index) => {
    setForm((prev) => {
      if (prev.existing_loans.length <= 1) {
        return {
          ...prev,
          existing_loans: [createLoanRow()],
        }
      }

      return {
        ...prev,
        existing_loans: prev.existing_loans.filter((_, i) => i !== index),
      }
    })
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setStatus({ type: '', message: '' })

    const cashNumber = Number(form.current_cash_available)
    if (!Number.isFinite(cashNumber)) {
      setStatus({
        type: 'error',
        message: 'Current cash available must be a valid number.',
      })
      return
    }

    const parsedLoans = form.existing_loans
      .map((loan) => ({
        loan_name: loan.loan_name.trim(),
        loan_amount: Number(loan.loan_amount),
        interest_rate: Number(loan.interest_rate),
        payment_timeline_days: Number(loan.payment_timeline_days),
        last_payment_date: loan.last_payment_date,
      }))
      .filter(
        (loan) =>
          loan.loan_name ||
          Number.isFinite(loan.loan_amount) ||
          Number.isFinite(loan.interest_rate) ||
          Number.isFinite(loan.payment_timeline_days) ||
          loan.last_payment_date,
      )

    const hasInvalidLoan = parsedLoans.some(
      (loan) =>
        !loan.loan_name ||
        !Number.isFinite(loan.loan_amount) ||
        !Number.isFinite(loan.interest_rate) ||
        !Number.isFinite(loan.payment_timeline_days) ||
        loan.payment_timeline_days < 1 ||
        !loan.last_payment_date,
    )

    if (hasInvalidLoan) {
      setStatus({
        type: 'error',
        message:
          'Each added loan must include name, amount, interest, timeline, and last payment date.',
      })
      return
    }

    const payload = {
      business_name: form.business_name.trim(),
      password: form.password,
      business_description: form.business_description.trim(),
      existing_loans: parsedLoans,
      current_cash_available: cashNumber,
      future_growth_goals: form.future_growth_goals.trim(),
      aa_consent_text: form.aa_consent_text.trim(),
    }

    if (
      !payload.business_name ||
      !payload.password ||
      !payload.business_description ||
      !payload.future_growth_goals
    ) {
      setStatus({
        type: 'error',
        message: 'Please fill all required fields.',
      })
      return
    }

    try {
      setIsSubmitting(true)
      const response = await fetch(apiUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })

      if (!response.ok) {
        let errorMessage = 'Unable to save profile. Please try again.'
        try {
          const errorBody = await response.json()
          if (errorBody?.detail) {
            errorMessage =
              typeof errorBody.detail === 'string'
                ? errorBody.detail
                : JSON.stringify(errorBody.detail)
          }
        } catch {
          // Keep default message when error response is not JSON.
        }
        throw new Error(errorMessage)
      }

      await response.json()

      const authResponse = await fetch(
        `${(import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000')}/api/auth/login`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            business_name: payload.business_name,
            password: payload.password,
          }),
        },
      )

      if (!authResponse.ok) {
        throw new Error('Registration succeeded, but auto-login failed. Please login manually.')
      }

      const loginPayload = await authResponse.json()
      const loginResponse = loginPayload.profile
      localStorage.setItem('businessProfile', JSON.stringify(loginResponse))
      localStorage.setItem('authToken', loginPayload.access_token)

      setStatus({
        type: 'success',
        message: 'Profile saved to database!',
      })
      setForm(DEFAULT_FORM)

      if (typeof onRegistered === 'function') {
        onRegistered(loginResponse)
      }
    } catch (error) {
      setStatus({
        type: 'error',
        message: error.message || 'Unexpected error while saving profile.',
      })
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card auth-card-wide">
        <p className="auth-eyebrow">Vyaapar</p>
        <h1 className="auth-title">Create your business workspace</h1>
        <p className="auth-subtitle">
          Set your baseline financial profile to activate insights and planning.
        </p>

        {typeof onBackToLogin === 'function' && (
          <button
            type="button"
            className="btn btn-ghost"
            onClick={onBackToLogin}
          >
            ← Back to login
          </button>
        )}

        <form className="onboarding-form" onSubmit={handleSubmit} noValidate>
          <div className="onboarding-grid">
            <div className="form-group">
              <label htmlFor="business_name">Business Name *</label>
              <input
                id="business_name"
                name="business_name"
                type="text"
                required
                value={form.business_name}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label htmlFor="password">Password *</label>
              <input
                id="password"
                name="password"
                type="password"
                required
                minLength={8}
                value={form.password}
                onChange={handleChange}
              />
            </div>
          </div>

          <div className="form-group form-group-full">
            <label htmlFor="business_description">Business Description *</label>
            <textarea
              id="business_description"
              name="business_description"
              required
              rows={4}
              value={form.business_description}
              onChange={handleChange}
            />
          </div>

          <fieldset className="loan-fieldset">
            <legend>Existing Loans (optional)</legend>

            {form.existing_loans.map((loan, index) => (
              <div className="loan-row" key={`loan-${index}`}>
                <input
                  type="text"
                  placeholder="Loan name"
                  value={loan.loan_name}
                  onChange={(event) =>
                    handleLoanChange(index, 'loan_name', event.target.value)
                  }
                  aria-label={`Loan ${index + 1} name`}
                />
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  placeholder="Amount"
                  value={loan.loan_amount}
                  onChange={(event) =>
                    handleLoanChange(index, 'loan_amount', event.target.value)
                  }
                  aria-label={`Loan ${index + 1} amount`}
                />
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  placeholder="Interest rate (%)"
                  value={loan.interest_rate}
                  onChange={(event) =>
                    handleLoanChange(index, 'interest_rate', event.target.value)
                  }
                  aria-label={`Loan ${index + 1} interest rate`}
                />
                <input
                  type="number"
                  min="1"
                  placeholder="Payment timeline (days)"
                  value={loan.payment_timeline_days}
                  onChange={(event) =>
                    handleLoanChange(index, 'payment_timeline_days', event.target.value)
                  }
                  aria-label={`Loan ${index + 1} payment timeline days`}
                />
                <input
                  type="date"
                  value={loan.last_payment_date}
                  onChange={(event) =>
                    handleLoanChange(index, 'last_payment_date', event.target.value)
                  }
                  aria-label={`Loan ${index + 1} last payment date`}
                />
                <button
                  type="button"
                  className="remove-loan-button"
                  onClick={() => removeLoanRow(index)}
                  aria-label={`Remove loan ${index + 1}`}
                >
                  Remove
                </button>
              </div>
            ))}

            <button
              type="button"
              className="btn btn-secondary"
              onClick={addLoanRow}
            >
              + Add another loan
            </button>
          </fieldset>

          <div className="onboarding-grid">
            <div className="form-group">
              <label htmlFor="current_cash_available">Current Cash Available *</label>
              <input
                id="current_cash_available"
                name="current_cash_available"
                type="number"
                step="0.01"
                required
                value={form.current_cash_available}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label htmlFor="aa_consent_text">
                AA Consent Phrase (type exact: i consent)
              </label>
              <input
                id="aa_consent_text"
                name="aa_consent_text"
                type="text"
                placeholder="Type: i consent"
                value={form.aa_consent_text}
                onChange={handleChange}
              />
            </div>
          </div>

          <div className="form-group form-group-full">
            <label htmlFor="future_growth_goals">Future Growth Goals *</label>
            <textarea
              id="future_growth_goals"
              name="future_growth_goals"
              required
              rows={4}
              value={form.future_growth_goals}
              onChange={handleChange}
            />
          </div>

          <button className="btn btn-primary" type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Saving...' : 'Save Profile'}
          </button>
        </form>

        <p
          role="status"
          aria-live="polite"
          className={`status ${status.type || ''}`}
        >
          {status.message}
        </p>
      </section>
    </main>
  )
}
