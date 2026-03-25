import './App.css'
import { useMemo, useState } from 'react'

import Dashboard from './components/Dashboard'
import Login from './components/Login'
import OnboardingForm from './components/OnboardingForm'

function App() {
  const initialBusinessProfile = useMemo(() => {
    try {
      const saved = localStorage.getItem('businessProfile')
      return saved ? JSON.parse(saved) : null
    } catch {
      return null
    }
  }, [])

  const [businessProfile, setBusinessProfile] = useState(initialBusinessProfile)
  const [authMode, setAuthMode] = useState('login')

  const handleLogout = () => {
    setBusinessProfile(null)
    setAuthMode('login')
  }

  if (!businessProfile) {
    if (authMode === 'register') {
      return (
        <OnboardingForm
          onRegistered={setBusinessProfile}
          onBackToLogin={() => setAuthMode('login')}
        />
      )
    }

    return (
      <Login
        onLoginSuccess={setBusinessProfile}
        onRegisterRequest={() => setAuthMode('register')}
      />
    )
  }

  return (
    <Dashboard
      businessProfile={businessProfile}
      onProfileUpdate={setBusinessProfile}
      onLogout={handleLogout}
    />
  )
}

export default App
