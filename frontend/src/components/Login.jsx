import { useMemo, useState } from 'react'

/**
 * Login screen for resolving a business profile by business name.
 *
 * Behavior:
 * - Sends GET request to `/api/login/{business_name}`.
 * - Stores returned business metadata in localStorage.
 * - Calls `onLoginSuccess` callback so parent can route to dashboard.
 */
export default function Login({ onLoginSuccess, onRegisterRequest }) {
  const [businessName, setBusinessName] = useState('')
  const [password, setPassword] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [status, setStatus] = useState({ type: '', message: '' })

  const authLoginEndpoint = useMemo(() => {
    const base = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
    return `${base}/api/auth/login`
  }, [])

  const handleSubmit = async (event) => {
    event.preventDefault()
    setStatus({ type: '', message: '' })

    const normalizedName = businessName.trim()
    if (!normalizedName || !password.trim()) {
      setStatus({ type: 'error', message: 'Enter business name and password.' })
      return
    }

    try {
      setIsLoading(true)
      const response = await fetch(authLoginEndpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ business_name: normalizedName, password }),
      })

      if (!response.ok) {
        let errorMessage = 'Login failed. Business not found.'
        try {
          const body = await response.json()
          if (body?.detail) {
            errorMessage =
              typeof body.detail === 'string'
                ? body.detail
                : JSON.stringify(body.detail)
          }
        } catch {
          // Keep fallback message when body is not JSON.
        }
        throw new Error(errorMessage)
      }

      const loginPayload = await response.json()
      const businessProfile = loginPayload.profile
      const token = loginPayload.access_token

      localStorage.setItem('businessProfile', JSON.stringify(businessProfile))
      localStorage.setItem('authToken', token)

      setStatus({ type: 'success', message: 'Login successful!' })
      if (typeof onLoginSuccess === 'function') {
        onLoginSuccess(businessProfile)
      }
    } catch (error) {
      setStatus({
        type: 'error',
        message: error.message || 'Unexpected error during login.',
      })
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <p className="auth-eyebrow">Vyaapar</p>
        <h1 className="auth-title">Sign in to your workspace</h1>
        <p className="auth-subtitle">
        Access liquidity planning, obligations, and transaction operations in one place.
        </p>

        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label htmlFor="business_name">Business Name</label>
            <input
              id="business_name"
              type="text"
              value={businessName}
              onChange={(event) => setBusinessName(event.target.value)}
              placeholder="e.g. Acme Foods"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Enter your password"
              required
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={isLoading}>
            {isLoading ? 'Logging in...' : 'Continue'}
          </button>
        </form>

        {typeof onRegisterRequest === 'function' && (
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onRegisterRequest}
          >
            Create a new account
          </button>
        )}

        <p role="status" aria-live="polite" className={`status ${status.type || ''}`}>
          {status.message}
        </p>
      </section>
    </main>
  )
}
