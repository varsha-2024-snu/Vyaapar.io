import { useEffect, useMemo, useRef, useState } from 'react'

const EMPTY_MANUAL_FORM = {
  type: 'outflow',
  amount: '',
  date: '',
  category: '',
  description: '',
}

const EMPTY_OBLIGATION_FORM = {
  obligation_type: 'loan',
  loan_name: '',
  loan_amount: '',
  interest_rate: '',
  late_payment_penalty_rate: '',
  payment_timeline_days: '30',
  last_payment_date: '',
  emi_amount: '',
  insurance_name: '',
  premium_amount: '',
  premium_cycle_days: '30',
  last_premium_paid_date: '',
  grace_penalty_rate: '',
}

function formatCurrency(value) {
  if (typeof value !== 'number' || Number.isNaN(value)) {
    return '-'
  }
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(value)
}

function addDays(isoDate, daysToAdd) {
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) {
    return null
  }
  date.setDate(date.getDate() + daysToAdd)
  return date
}

function formatDate(dateValue) {
  if (!dateValue) {
    return '-'
  }
  const dateObj = dateValue instanceof Date ? dateValue : new Date(dateValue)
  if (Number.isNaN(dateObj.getTime())) {
    return '-'
  }
  return dateObj.toISOString().slice(0, 10)
}

function clamp(value, minValue, maxValue) {
  return Math.min(Math.max(value, minValue), maxValue)
}

function safeNumber(value) {
  const numeric = Number(value)
  return Number.isFinite(numeric) ? numeric : 0
}

function getDateKey(dateValue) {
  const dateObj = new Date(dateValue)
  if (Number.isNaN(dateObj.getTime())) {
    return null
  }
  return dateObj.toISOString().slice(0, 10)
}

function getRiskPillClass(score) {
  if (score >= 75) {
    return 'pill-risk-high'
  }
  if (score >= 55) {
    return 'pill-risk-medium'
  }
  return 'pill-risk-low'
}

function getRecommendationClass(recommendation) {
  const normalized = (recommendation || '').toLowerCase()
  if (normalized.includes('immediately') || normalized.includes('highest priority')) {
    return 'text-danger'
  }
  if (normalized.includes('current cycle')) {
    return 'text-warning'
  }
  return 'text-success'
}

function getTxTypePillClass(type) {
  return type === 'inflow' ? 'pill-type-inflow' : 'pill-type-outflow'
}

function getScoreBandClass(scoreBand) {
  const normalized = (scoreBand || '').toLowerCase()
  if (normalized === 'excellent') {
    return 'text-success'
  }
  if (normalized === 'good' || normalized === 'fair') {
    return 'text-warning'
  }
  if (normalized === 'watchlist') {
    return 'text-danger'
  }
  return ''
}

function getRunwayClass(daysToZeroLabel) {
  const normalized = (daysToZeroLabel || '').toLowerCase()
  if (normalized.includes('critical')) {
    return 'text-danger'
  }
  if (normalized.includes('tight')) {
    return 'text-warning'
  }
  return 'text-success'
}

function calculateFinancialMetrics(aaData, currentCash, loans = []) {
  const fiAccounts = aaData?.FI || []
  const statements = fiAccounts.flatMap((account) => account?.statement || [])

  if (statements.length === 0) {
    return {
      hasData: false,
      score: null,
      factors: [],
      daysToZero: null,
      dailyNet: 0,
      avgDailyInflow: 0,
      avgDailyOutflow: 0,
      periodLabel: '-',
    }
  }

  let periodStart = statements[0]?.txnDate
  let periodEnd = statements[0]?.txnDate
  let totalInflow = 0
  let totalOutflow = 0

  statements.forEach((entry) => {
    const amount = safeNumber(entry?.amount)
    const type = String(entry?.type || '').toUpperCase()

    if (entry?.txnDate && (!periodStart || entry.txnDate < periodStart)) {
      periodStart = entry.txnDate
    }
    if (entry?.txnDate && (!periodEnd || entry.txnDate > periodEnd)) {
      periodEnd = entry.txnDate
    }

    if (type === 'CREDIT') {
      totalInflow += amount
    } else if (type === 'DEBIT') {
      totalOutflow += amount
    }
  })

  const startDate = new Date(periodStart)
  const endDate = new Date(periodEnd)
  const daysCovered =
    Number.isNaN(startDate.getTime()) || Number.isNaN(endDate.getTime())
      ? 1
      : Math.max(1, Math.floor((endDate - startDate) / (1000 * 60 * 60 * 24)) + 1)

  const avgDailyInflow = totalInflow / daysCovered
  const avgDailyOutflow = totalOutflow / daysCovered

  const obligationDailyLoad = (loans || []).reduce((sum, loan) => {
    const principalOutstanding = safeNumber(loan?.loan_amount)
    const timelineDays = Math.max(1, safeNumber(loan?.payment_timeline_days) || 30)
    const estimatedDueAmount = Math.max(
      safeNumber(loan?.emi_amount) || safeNumber(loan?.emiAmount) || principalOutstanding * 0.05,
      1000,
    )
    return sum + estimatedDueAmount / timelineDays
  }, 0)

  const adjustedDailyOutflow = avgDailyOutflow + obligationDailyLoad
  const dailyNet = avgDailyInflow - adjustedDailyOutflow
  const netBurnPerDay = Math.max(0, adjustedDailyOutflow - avgDailyInflow)

  const monthlyOutflow = adjustedDailyOutflow * 30
  const cashCoverageMonths = monthlyOutflow > 0 ? safeNumber(currentCash) / monthlyOutflow : 0

  const liquidityFactor = clamp((cashCoverageMonths / 6) * 100, 0, 100)
  const inflowOutflowRatio = totalOutflow > 0 ? totalInflow / totalOutflow : 1
  const cashflowDiscipline = clamp(inflowOutflowRatio * 100, 0, 100)

  const stabilityHint = safeNumber(aaData?.analytics?.cashflowStabilityScore) || 60
  const stabilityFactor = clamp(stabilityHint, 0, 100)

  const loanAccounts = aaData?.loanAccounts || []
  const worstDpd = loanAccounts.reduce(
    (maxDpd, loan) => Math.max(maxDpd, safeNumber(loan?.dpdLast6Months)),
    0,
  )
  const repaymentFactor = clamp(100 - worstDpd * 15, 40, 100)

  const weightedIndex =
    liquidityFactor * 0.35 +
    cashflowDiscipline * 0.25 +
    stabilityFactor * 0.2 +
    repaymentFactor * 0.2

  const score = Math.round(300 + weightedIndex * 6)

  const daysToZero = netBurnPerDay > 0 ? Math.floor(safeNumber(currentCash) / netBurnPerDay) : null

  return {
    hasData: true,
    score,
    factors: [
      {
        label: 'Liquidity Buffer',
        weight: 35,
        value: liquidityFactor,
        detail: `Based on available cash cover of ${cashCoverageMonths.toFixed(2)} month(s) against average monthly outflow.`,
      },
      {
        label: 'Cashflow Discipline',
        weight: 25,
        value: cashflowDiscipline,
        detail: `Based on inflow/outflow ratio over selected period (${inflowOutflowRatio.toFixed(2)}x).`,
      },
      {
        label: 'Flow Stability',
        weight: 20,
        value: stabilityFactor,
        detail: 'Based on consistency of historical transactions in AA period analytics.',
      },
      {
        label: 'Repayment Track',
        weight: 20,
        value: repaymentFactor,
        detail: `Based on loan repayment behavior and DPD trend (worst DPD: ${worstDpd}).`,
      },
    ],
    daysToZero,
    dailyNet,
    avgDailyInflow,
    avgDailyOutflow,
    obligationDailyLoad,
    adjustedDailyOutflow,
    periodLabel: `${periodStart} to ${periodEnd}`,
  }
}

function calculateLoanRiskRanking(loans, currentCash, avgDailyInflow = 0) {
  const today = new Date()
  const availableCash = safeNumber(currentCash)
  const historicalDailyInflow = Math.max(0, safeNumber(avgDailyInflow))

  return (loans || [])
    .map((loan, index) => {
      const principalOutstanding = safeNumber(loan?.loan_amount)
      const interestRate = safeNumber(loan?.interest_rate)
      const paymentTimelineDays = Math.max(1, safeNumber(loan?.payment_timeline_days) || 30)

      const lastPaymentDate = loan?.last_payment_date ? new Date(loan.last_payment_date) : null
      const nextDueDate =
        lastPaymentDate && !Number.isNaN(lastPaymentDate.getTime())
          ? addDays(lastPaymentDate, paymentTimelineDays)
          : null

      const daysUntilDue = nextDueDate
        ? Math.floor((nextDueDate - today) / (1000 * 60 * 60 * 24))
        : 30

      const estimatedDueAmount = Math.max(
        safeNumber(loan?.emi_amount) ||
          safeNumber(loan?.emiAmount) ||
          principalOutstanding * 0.05,
        1000,
      )

      const latePenaltyRate =
        safeNumber(loan?.late_payment_penalty_rate) ||
        safeNumber(loan?.latePaymentPenaltyRate) ||
        Math.max(2, interestRate * 0.2)

      const dueUrgencyFactor =
        daysUntilDue <= 0
          ? 100
          : daysUntilDue <= 3
            ? 90
            : daysUntilDue <= 7
              ? 75
              : daysUntilDue <= 15
                ? 60
                : daysUntilDue <= 30
                  ? 40
                  : 20

      const interestFactor = clamp((interestRate / 24) * 100, 0, 100)
      const penaltyFactor = clamp((latePenaltyRate / 8) * 100, 0, 100)
      const affordabilityFactor =
        availableCash <= 0
          ? 100
          : availableCash < estimatedDueAmount
            ? 100
            : clamp((estimatedDueAmount / availableCash) * 100, 5, 100)
      const exposureFactor = clamp((estimatedDueAmount / 50000) * 100, 5, 100)

      const riskScore =
        dueUrgencyFactor * 0.35 +
        interestFactor * 0.2 +
        penaltyFactor * 0.2 +
        affordabilityFactor * 0.15 +
        exposureFactor * 0.1

      const urgencyRatio = clamp(dueUrgencyFactor / 100, 0.2, 1)
      const reserveTargetAmount = Math.min(
        estimatedDueAmount,
        Math.max(estimatedDueAmount * urgencyRatio, estimatedDueAmount * 0.4),
      )
      const daysForInflowSupport = Math.max(0, daysUntilDue)
      const expectedInflowBeforeDue = historicalDailyInflow * daysForInflowSupport * 0.65

      const suggestedPayNow = Math.min(availableCash, reserveTargetAmount)
      const expectedInflowSupport = Math.min(
        Math.max(0, estimatedDueAmount - suggestedPayNow),
        expectedInflowBeforeDue,
      )
      const arrangeAmount = Math.max(
        0,
        reserveTargetAmount - (suggestedPayNow + expectedInflowSupport),
      )
      const deferAmount = Math.max(
        0,
        estimatedDueAmount - (suggestedPayNow + expectedInflowSupport),
      )

      let recommendation = 'Can be paid later'
      let recommendationDetail = ''
      if (daysUntilDue <= 0 || (riskScore >= 75 && availableCash >= estimatedDueAmount)) {
        recommendation = 'Pay immediately'
        recommendationDetail = `Pay ${formatCurrency(estimatedDueAmount)} now.`
      } else if (riskScore >= 75 && availableCash < estimatedDueAmount) {
        recommendation = 'Highest priority, arrange liquidity'
        recommendationDetail = `Pay ${formatCurrency(suggestedPayNow)} now, expect ${formatCurrency(expectedInflowSupport)} inflow support, arrange ${formatCurrency(arrangeAmount)}.`
      } else if (riskScore >= 55) {
        recommendation = 'Schedule in current cycle'
        if (arrangeAmount > 0) {
          recommendationDetail = `Reserve ${formatCurrency(suggestedPayNow)} now, expected inflow ${formatCurrency(expectedInflowSupport)}, arrange ${formatCurrency(arrangeAmount)}, defer ${formatCurrency(deferAmount)}.`
        } else {
          recommendationDetail = `Reserve ${formatCurrency(reserveTargetAmount)} for this cycle with inflow support ${formatCurrency(expectedInflowSupport)}.`
        }
      } else {
        recommendationDetail = `Defer up to ${formatCurrency(deferAmount)} and monitor due date.`
      }

      return {
        id: `${loan.loan_name || 'loan'}-${index}`,
        loanName: loan.loan_name || `Loan ${index + 1}`,
        nextDueDate,
        daysUntilDue,
        interestRate,
        latePenaltyRate,
        estimatedDueAmount,
        riskScore,
        recommendation,
        recommendationDetail,
        reserveTargetAmount,
        suggestedPayNow,
        expectedInflowBeforeDue,
        expectedInflowSupport,
        arrangeAmount,
        deferAmount,
        factorValues: {
          dueUrgencyFactor,
          interestFactor,
          penaltyFactor,
          affordabilityFactor,
          exposureFactor,
        },
      }
    })
    .sort((a, b) => b.riskScore - a.riskScore)
}

function buildCashProjectionSeries(aaData, currentCash, dailyNet, historyDays, futureDays) {
  const statements = (aaData?.FI || []).flatMap((account) => account?.statement || [])
  const dailyMap = new Map()

  statements.forEach((entry) => {
    const dateKey = getDateKey(entry?.txnDate)
    if (!dateKey) {
      return
    }
    const type = String(entry?.type || '').toUpperCase()
    const amount = safeNumber(entry?.amount)
    const signedAmount = type === 'CREDIT' ? amount : type === 'DEBIT' ? -amount : 0
    dailyMap.set(dateKey, (dailyMap.get(dateKey) || 0) + signedAmount)
  })

  const sortedKeys = [...dailyMap.keys()].sort()
  const historyCount = Math.max(7, safeNumber(historyDays) || 365)
  const futureCount = Math.max(7, safeNumber(futureDays) || 90)

  if (sortedKeys.length === 0) {
    const today = new Date()
    const forecastPoints = []
    for (let index = 0; index <= futureCount; index += 1) {
      const pointDate = new Date(today)
      pointDate.setDate(today.getDate() + index)
      forecastPoints.push({
        date: pointDate.toISOString().slice(0, 10),
        value: safeNumber(currentCash) + safeNumber(dailyNet) * index,
      })
    }
    return {
      historyPoints: [],
      forecastPoints,
      combinedPoints: forecastPoints,
    }
  }

  let running = 0
  const cumulative = sortedKeys.map((key) => {
    running += dailyMap.get(key) || 0
    return { date: key, cumulative: running }
  })

  const shift = safeNumber(currentCash) - cumulative[cumulative.length - 1].cumulative
  const historyPoints = cumulative
    .map((point) => ({
      date: point.date,
      value: point.cumulative + shift,
    }))
    .slice(-historyCount)

  const lastHistoryDate = new Date(historyPoints[historyPoints.length - 1]?.date || sortedKeys[sortedKeys.length - 1])
  const lastHistoryValue = historyPoints[historyPoints.length - 1]?.value ?? safeNumber(currentCash)

  const dailyChanges = sortedKeys.map((key) => ({
    date: key,
    value: dailyMap.get(key) || 0,
  }))

  const recentPatternWindow = Math.min(30, dailyChanges.length)
  const recentPattern = dailyChanges.slice(-recentPatternWindow).map((item) => item.value)

  const weekdayTotals = [0, 0, 0, 0, 0, 0, 0]
  const weekdayCounts = [0, 0, 0, 0, 0, 0, 0]
  dailyChanges.forEach((entry) => {
    const dayIndex = new Date(entry.date).getDay()
    weekdayTotals[dayIndex] += entry.value
    weekdayCounts[dayIndex] += 1
  })
  const weekdayAverages = weekdayTotals.map((total, index) =>
    weekdayCounts[index] > 0 ? total / weekdayCounts[index] : safeNumber(dailyNet),
  )

  const forecastPoints = []
  let forecastRunningValue = lastHistoryValue
  for (let day = 1; day <= futureCount; day += 1) {
    const pointDate = new Date(lastHistoryDate)
    pointDate.setDate(lastHistoryDate.getDate() + day)

    const patternValue =
      recentPattern.length > 0
        ? recentPattern[(day - 1) % recentPattern.length]
        : safeNumber(dailyNet)
    const weekdayValue = weekdayAverages[pointDate.getDay()]
    const predictedDelta = patternValue * 0.7 + weekdayValue * 0.3

    forecastRunningValue += predictedDelta
    forecastPoints.push({
      date: pointDate.toISOString().slice(0, 10),
      value: forecastRunningValue,
    })
  }

  return {
    historyPoints,
    forecastPoints,
    combinedPoints: [...historyPoints, ...forecastPoints],
  }
}

function toSvgPath(points, chartWidth, chartHeight, minValue, maxValue, startIndex = 0, totalCount = null) {
  if (!points || points.length === 0) {
    return ''
  }

  const safeRange = Math.max(1, maxValue - minValue)
  const denominator = Math.max(1, (totalCount ?? points.length) - 1)
  return points
    .map((point, index) => {
      const x = ((startIndex + index) / denominator) * chartWidth
      const y = chartHeight - ((point.value - minValue) / safeRange) * chartHeight
      return `${index === 0 ? 'M' : 'L'} ${x.toFixed(2)} ${y.toFixed(2)}`
    })
    .join(' ')
}

export default function Dashboard({ businessProfile, onProfileUpdate, onLogout }) {
  const [activeTab, setActiveTab] = useState('manual')
  const [manualForm, setManualForm] = useState(EMPTY_MANUAL_FORM)
  const [obligationForm, setObligationForm] = useState(EMPTY_OBLIGATION_FORM)
  const [uploadType, setUploadType] = useState('outflow')
  const [uploadFile, setUploadFile] = useState(null)
  const [isSavingManual, setIsSavingManual] = useState(false)
  const [isUploading, setIsUploading] = useState(false)
  const [isSavingObligation, setIsSavingObligation] = useState(false)
  const [isRefreshingProfile, setIsRefreshingProfile] = useState(false)
  const [showScoreInfo, setShowScoreInfo] = useState(false)
  const [showLoanRiskInfo, setShowLoanRiskInfo] = useState(false)
  const [intelligentInsightEnabled, setIntelligentInsightEnabled] = useState(false)
  const [isFetchingInsight, setIsFetchingInsight] = useState(false)
  const [intelligentInsightData, setIntelligentInsightData] = useState(null)
  const [insightError, setInsightError] = useState('')
  const [showAllTransactions, setShowAllTransactions] = useState(false)
  const [recentTransactions, setRecentTransactions] = useState([])
  const [status, setStatus] = useState({ type: '', message: '' })
  const [historyRangeDays, setHistoryRangeDays] = useState(365)
  const [predictionRangeDays, setPredictionRangeDays] = useState(120)
  const scoreInfoAnchorRef = useRef(null)
  const loanInfoAnchorRef = useRef(null)

  const initialProfile = useMemo(() => {
    if (businessProfile) {
      return businessProfile
    }

    try {
      const fromStorage = localStorage.getItem('businessProfile')
      return fromStorage ? JSON.parse(fromStorage) : null
    } catch {
      return null
    }
  }, [businessProfile])

  const [profile, setProfile] = useState(initialProfile)
  const authToken = localStorage.getItem('authToken')

  const businessId = profile?.business_id || profile?.id
  const businessName = profile?.business_name || profile?.name || 'Business'
  const recentTransactionsStorageKey = businessId
    ? `recentTransactions:${businessId}`
    : null

  const apiBaseUrl = useMemo(
    () => import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
    [],
  )

  const authHeaders = useMemo(
    () => ({
      Authorization: `Bearer ${authToken || ''}`,
    }),
    [authToken],
  )

  const updateLocalProfile = (rawProfile) => {
    if (!rawProfile) {
      return
    }

    const normalized = {
      business_id: rawProfile.business_id || rawProfile.id,
      business_name: rawProfile.business_name,
      current_cash_available: rawProfile.current_cash_available,
      existing_loans: rawProfile.existing_loans || [],
      aa_consent_granted: rawProfile.aa_consent_granted,
      aa_data: rawProfile.aa_data,
    }

    setProfile(normalized)
    localStorage.setItem('businessProfile', JSON.stringify(normalized))
    if (typeof onProfileUpdate === 'function') {
      onProfileUpdate(normalized)
    }
  }

  const applyLocalCashMutation = (transaction) => {
    const amount = safeNumber(transaction?.amount)
    const type = transaction?.type
    if (!amount || (type !== 'inflow' && type !== 'outflow')) {
      return
    }

    setProfile((previousProfile) => {
      if (!previousProfile) {
        return previousProfile
      }

      const previousCash = safeNumber(previousProfile.current_cash_available)
      const updatedCash = type === 'outflow' ? previousCash - amount : previousCash + amount
      const normalized = {
        ...previousProfile,
        current_cash_available: updatedCash,
      }
      localStorage.setItem('businessProfile', JSON.stringify(normalized))
      if (typeof onProfileUpdate === 'function') {
        onProfileUpdate(normalized)
      }
      return normalized
    })
  }

  const addRecentTransaction = (transaction) => {
    const normalized = {
      id: transaction?.id || `${Date.now()}`,
      date: transaction?.date || new Date().toISOString().slice(0, 10),
      type: transaction?.type || 'outflow',
      category: transaction?.category || 'general',
      description: transaction?.description || '-',
      amount: safeNumber(transaction?.amount),
      source: transaction?.source || 'manual',
    }

    setRecentTransactions((previous) => {
      const nextItems = [normalized, ...previous]
        .filter((item, index, array) => array.findIndex((entry) => entry.id === item.id) === index)
        .slice(0, 200)

      if (recentTransactionsStorageKey) {
        localStorage.setItem(recentTransactionsStorageKey, JSON.stringify(nextItems))
      }
      return nextItems
    })
  }

  const refreshBusinessProfile = async () => {
    if (!businessId || !authToken) {
      return
    }

    try {
      setIsRefreshingProfile(true)
      const response = await fetch(`${apiBaseUrl}/api/onboarding/${businessId}?t=${Date.now()}`, {
        headers: authHeaders,
        cache: 'no-store',
      })
      if (!response.ok) {
        return
      }
      const data = await response.json()
      updateLocalProfile(data)
    } catch {
      // Silent refresh failure: do not block user transaction flow.
    } finally {
      setIsRefreshingProfile(false)
    }
  }

  useEffect(() => {
    refreshBusinessProfile()
  }, [businessId, authToken])

  useEffect(() => {
    if (!recentTransactionsStorageKey) {
      setRecentTransactions([])
      return
    }

    try {
      const fromStorage = localStorage.getItem(recentTransactionsStorageKey)
      if (!fromStorage) {
        setRecentTransactions([])
        return
      }
      const parsed = JSON.parse(fromStorage)
      setRecentTransactions(Array.isArray(parsed) ? parsed.slice(0, 200) : [])
    } catch {
      setRecentTransactions([])
    }
  }, [recentTransactionsStorageKey])

  useEffect(() => {
    const handleOutsideClick = (event) => {
      const targetNode = event.target

      if (
        showScoreInfo &&
        scoreInfoAnchorRef.current &&
        !scoreInfoAnchorRef.current.contains(targetNode)
      ) {
        setShowScoreInfo(false)
      }

      if (
        showLoanRiskInfo &&
        loanInfoAnchorRef.current &&
        !loanInfoAnchorRef.current.contains(targetNode)
      ) {
        setShowLoanRiskInfo(false)
      }
    }

    document.addEventListener('mousedown', handleOutsideClick)
    return () => document.removeEventListener('mousedown', handleOutsideClick)
  }, [showScoreInfo, showLoanRiskInfo])

  const updateManualField = (event) => {
    const { name, value } = event.target
    setManualForm((prev) => ({ ...prev, [name]: value }))
  }

  const updateObligationField = (event) => {
    const { name, value } = event.target
    setObligationForm((prev) => ({ ...prev, [name]: value }))
  }

  const handleManualSubmit = async (event) => {
    event.preventDefault()
    setStatus({ type: '', message: '' })

    if (!businessId || !authToken) {
      setStatus({ type: 'error', message: 'Session expired. Please login again.' })
      return
    }

    const amount = Number(manualForm.amount)
    if (!Number.isFinite(amount) || amount < 0) {
      setStatus({ type: 'error', message: 'Enter a valid amount.' })
      return
    }

    if (!manualForm.date || !manualForm.category.trim() || !manualForm.description.trim()) {
      setStatus({ type: 'error', message: 'Fill all manual entry fields.' })
      return
    }

    const payload = {
      business_id: businessId,
      type: manualForm.type,
      amount,
      date: manualForm.date,
      category: manualForm.category.trim(),
      description: manualForm.description.trim(),
    }

    try {
      setIsSavingManual(true)
      const response = await fetch(`${apiBaseUrl}/api/transactions/manual`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders },
        body: JSON.stringify(payload),
      })

      if (!response.ok) {
        let errorMessage = 'Failed to save transaction.'
        try {
          const body = await response.json()
          if (body?.detail) {
            errorMessage =
              typeof body.detail === 'string'
                ? body.detail
                : JSON.stringify(body.detail)
          }
        } catch {
          // Keep fallback.
        }
        throw new Error(errorMessage)
      }

      const createdTransaction = await response.json()
      applyLocalCashMutation(createdTransaction)
      addRecentTransaction(createdTransaction)

      setManualForm(EMPTY_MANUAL_FORM)
      await refreshBusinessProfile()
      setStatus({ type: 'success', message: 'Transaction saved!' })
    } catch (error) {
      setStatus({
        type: 'error',
        message: error.message || 'Unexpected error while saving transaction.',
      })
    } finally {
      setIsSavingManual(false)
    }
  }

  const handleUploadSubmit = async (event) => {
    event.preventDefault()
    setStatus({ type: '', message: '' })

    if (!businessId || !authToken) {
      setStatus({ type: 'error', message: 'Session expired. Please login again.' })
      return
    }

    if (!uploadFile) {
      setStatus({ type: 'error', message: 'Choose a receipt file to upload.' })
      return
    }

    const formData = new FormData()
    formData.append('business_id', businessId)
    formData.append('transaction_type', uploadType)
    formData.append('file', uploadFile)

    try {
      setIsUploading(true)
      setStatus({ type: 'success', message: 'Analyzing receipt with AI...' })

      const response = await fetch(`${apiBaseUrl}/api/transactions/upload`, {
        method: 'POST',
        headers: authHeaders,
        body: formData,
      })

      if (!response.ok) {
        let errorMessage = 'Failed to analyze and save transaction.'
        try {
          const body = await response.json()
          if (body?.detail) {
            errorMessage =
              typeof body.detail === 'string'
                ? body.detail
                : JSON.stringify(body.detail)
          }
        } catch {
          // Keep fallback.
        }
        throw new Error(errorMessage)
      }

      const createdTransaction = await response.json()
      applyLocalCashMutation(createdTransaction)
      addRecentTransaction(createdTransaction)

      setUploadFile(null)
      await refreshBusinessProfile()
      setStatus({ type: 'success', message: 'Transaction saved!' })
    } catch (error) {
      setStatus({
        type: 'error',
        message:
          error.message || 'Unexpected error during receipt analysis/upload.',
      })
    } finally {
      setIsUploading(false)
    }
  }

  const handleObligationSubmit = async (event) => {
    event.preventDefault()
    setStatus({ type: '', message: '' })

    if (!businessId || !authToken) {
      setStatus({ type: 'error', message: 'Session expired. Please login again.' })
      return
    }

    const isInsurance = obligationForm.obligation_type === 'insurance'

    let normalizedName = ''
    let normalizedAmount = 0
    let normalizedInterestRate = 0
    let normalizedPenaltyRate = 0
    let normalizedTimelineDays = 30
    let normalizedLastPaymentDate = ''
    let normalizedEmiAmount = 0

    if (isInsurance) {
      normalizedName = obligationForm.insurance_name.trim()
      normalizedAmount = Number(obligationForm.premium_amount)
      normalizedPenaltyRate = Number(obligationForm.grace_penalty_rate || 0)
      normalizedTimelineDays = Number(obligationForm.premium_cycle_days)
      normalizedLastPaymentDate = obligationForm.last_premium_paid_date
      normalizedEmiAmount = Number(obligationForm.premium_amount)

      if (!normalizedName || !normalizedLastPaymentDate) {
        setStatus({ type: 'error', message: 'Enter insurance name and last premium paid date.' })
        return
      }
      if (!Number.isFinite(normalizedAmount) || normalizedAmount < 0) {
        setStatus({ type: 'error', message: 'Enter a valid premium amount.' })
        return
      }
      if (!Number.isFinite(normalizedTimelineDays) || normalizedTimelineDays < 1) {
        setStatus({ type: 'error', message: 'Premium cycle must be at least 1 day.' })
        return
      }
    } else {
      normalizedName = obligationForm.loan_name.trim()
      normalizedAmount = Number(obligationForm.loan_amount)
      normalizedInterestRate = Number(obligationForm.interest_rate)
      normalizedPenaltyRate = Number(obligationForm.late_payment_penalty_rate || 0)
      normalizedTimelineDays = Number(obligationForm.payment_timeline_days)
      normalizedLastPaymentDate = obligationForm.last_payment_date
      normalizedEmiAmount = Number(obligationForm.emi_amount || 0)

      if (!normalizedName || !normalizedLastPaymentDate) {
        setStatus({ type: 'error', message: 'Enter loan name and last payment date.' })
        return
      }
      if (!Number.isFinite(normalizedAmount) || normalizedAmount < 0) {
        setStatus({ type: 'error', message: 'Enter a valid outstanding amount.' })
        return
      }
      if (!Number.isFinite(normalizedInterestRate) || normalizedInterestRate < 0) {
        setStatus({ type: 'error', message: 'Enter a valid interest rate.' })
        return
      }
      if (!Number.isFinite(normalizedTimelineDays) || normalizedTimelineDays < 1) {
        setStatus({ type: 'error', message: 'Payment timeline must be at least 1 day.' })
        return
      }
    }

    const obligationPayload = {
      obligation: {
        obligation_type: obligationForm.obligation_type,
        loan_name: normalizedName,
        loan_amount: normalizedAmount,
        interest_rate: normalizedInterestRate,
        late_payment_penalty_rate:
          Number.isFinite(normalizedPenaltyRate) && normalizedPenaltyRate >= 0
            ? normalizedPenaltyRate
            : 0,
        payment_timeline_days: normalizedTimelineDays,
        last_payment_date: normalizedLastPaymentDate,
        emi_amount:
          Number.isFinite(normalizedEmiAmount) && normalizedEmiAmount >= 0
            ? normalizedEmiAmount
            : undefined,
      },
    }

    try {
      setIsSavingObligation(true)
      const response = await fetch(`${apiBaseUrl}/api/onboarding/${businessId}/obligations`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders },
        body: JSON.stringify(obligationPayload),
      })

      if (!response.ok) {
        let errorMessage = 'Failed to add obligation.'
        try {
          const body = await response.json()
          if (body?.detail) {
            errorMessage = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
          }
        } catch {
          // keep fallback
        }
        throw new Error(errorMessage)
      }

      const updatedProfile = await response.json()
      updateLocalProfile(updatedProfile)
      setObligationForm(EMPTY_OBLIGATION_FORM)
      setStatus({ type: 'success', message: 'Obligation added and included in risk ranking.' })
    } catch (error) {
      setStatus({
        type: 'error',
        message: error.message || 'Unexpected error while adding obligation.',
      })
    } finally {
      setIsSavingObligation(false)
    }
  }

  const aaData = profile?.aa_data || null
  const financialMetrics = useMemo(
    () => calculateFinancialMetrics(aaData, profile?.current_cash_available, profile?.existing_loans || []),
    [aaData, profile?.current_cash_available, profile?.existing_loans],
  )

  const loanRiskRanking = useMemo(
    () =>
      calculateLoanRiskRanking(
        profile?.existing_loans || [],
        profile?.current_cash_available,
        financialMetrics.avgDailyInflow,
      ),
    [profile?.existing_loans, profile?.current_cash_available, financialMetrics.avgDailyInflow],
  )

  const topRiskLoan = loanRiskRanking[0] || null
  const currentCash = safeNumber(profile?.current_cash_available)
  const cashHealthClass = topRiskLoan && currentCash < topRiskLoan.estimatedDueAmount
    ? 'balance-card-warning'
    : 'balance-card-good'

  const transactionsToDisplay = useMemo(() => {
    return showAllTransactions ? recentTransactions : recentTransactions.slice(0, 5)
  }, [recentTransactions, showAllTransactions])

  const scoreBand = useMemo(() => {
    if (!financialMetrics.hasData || financialMetrics.score === null) {
      return '-'
    }
    if (financialMetrics.score >= 780) {
      return 'Excellent'
    }
    if (financialMetrics.score >= 720) {
      return 'Good'
    }
    if (financialMetrics.score >= 650) {
      return 'Fair'
    }
    return 'Watchlist'
  }, [financialMetrics])

  const daysToZeroLabel = useMemo(() => {
    if (!financialMetrics.hasData) {
      return '-'
    }
    if (financialMetrics.daysToZero === null) {
      return 'Runway stable (inflow covers outflow)'
    }
    if (financialMetrics.daysToZero <= 30) {
      return 'Critical runway'
    }
    if (financialMetrics.daysToZero <= 90) {
      return 'Tight runway'
    }
    return 'Comfortable runway'
  }, [financialMetrics])

  const projectionSeries = useMemo(
    () =>
      buildCashProjectionSeries(
        aaData,
        profile?.current_cash_available,
        financialMetrics.dailyNet,
        historyRangeDays,
        predictionRangeDays,
      ),
    [
      aaData,
      profile?.current_cash_available,
      financialMetrics.dailyNet,
      historyRangeDays,
      predictionRangeDays,
    ],
  )

  const obligationsSignature = useMemo(() => {
    try {
      return JSON.stringify(profile?.existing_loans || [])
    } catch {
      return ''
    }
  }, [profile?.existing_loans])

  const aiRanking = useMemo(() => {
    if (!intelligentInsightEnabled) {
      return []
    }
    const items = intelligentInsightData?.ai_ranking
    return Array.isArray(items) ? items : []
  }, [intelligentInsightEnabled, intelligentInsightData])

  useEffect(() => {
    if (!intelligentInsightEnabled) {
      setInsightError('')
      return
    }
    if (!businessId || !authToken) {
      setInsightError('Session expired. Please login again.')
      return
    }

    let ignore = false
    const run = async () => {
      try {
        setIsFetchingInsight(true)
        setInsightError('')
        const response = await fetch(`${apiBaseUrl}/api/onboarding/${businessId}/intelligent-insight`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', ...authHeaders },
          body: JSON.stringify({ enabled: true }),
        })

        if (!response.ok) {
          let errorMessage = 'Failed to generate intelligent insight.'
          try {
            const body = await response.json()
            if (body?.detail) {
              errorMessage = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
            }
          } catch {
            // keep fallback
          }
          throw new Error(errorMessage)
        }

        const data = await response.json()
        if (!ignore) {
          setIntelligentInsightData(data)
        }
      } catch (error) {
        if (!ignore) {
          setInsightError(error.message || 'Unexpected error while generating intelligent insight.')
          setIntelligentInsightData(null)
        }
      } finally {
        if (!ignore) {
          setIsFetchingInsight(false)
        }
      }
    }

    run()
    return () => {
      ignore = true
    }
  }, [
    intelligentInsightEnabled,
    businessId,
    authToken,
    apiBaseUrl,
    authHeaders,
    obligationsSignature,
    profile?.current_cash_available,
  ])

  const chartDomain = useMemo(() => {
    const values = projectionSeries.combinedPoints.map((item) => item.value)
    if (values.length === 0) {
      return { min: 0, max: 1 }
    }
    const minValue = Math.min(...values)
    const maxValue = Math.max(...values)
    const pad = Math.max(2000, (maxValue - minValue) * 0.1)
    return { min: minValue - pad, max: maxValue + pad }
  }, [projectionSeries])

  const historyPath = useMemo(
    () =>
      toSvgPath(
        projectionSeries.historyPoints,
        1000,
        220,
        chartDomain.min,
        chartDomain.max,
        0,
        projectionSeries.combinedPoints.length,
      ),
    [projectionSeries.historyPoints, projectionSeries.combinedPoints.length, chartDomain],
  )
  const forecastPath = useMemo(
    () =>
      toSvgPath(
        projectionSeries.forecastPoints,
        1000,
        220,
        chartDomain.min,
        chartDomain.max,
        projectionSeries.historyPoints.length,
        projectionSeries.combinedPoints.length,
      ),
    [
      projectionSeries.forecastPoints,
      projectionSeries.historyPoints.length,
      projectionSeries.combinedPoints.length,
      chartDomain,
    ],
  )

  const handleLogout = () => {
    localStorage.removeItem('businessProfile')
    localStorage.removeItem('authToken')
    if (typeof onLogout === 'function') {
      onLogout()
    }
  }

  return (
    <main className="dashboard-shell">
      <section className="dashboard-top">
        <div className="dashboard-header-row">
          <div>
            <p className="auth-eyebrow">Vyaapar Intelligence</p>
            <h1 className="page-title">Welcome, {businessName}</h1>
            <p className="page-subtitle">Operate cashflow, obligations, and forecasting from a single control center.</p>
          </div>
          <div className={`balance-card ${cashHealthClass}`}>
            <p>Total Cash Balance</p>
            <h2>{formatCurrency(profile?.current_cash_available)}</h2>
            {isRefreshingProfile && <span>Refreshing…</span>}
          </div>
        </div>

        <div className="dashboard-actions">
          <button
            type="button"
            className={`btn ${activeTab === 'manual' ? 'btn-primary' : 'btn-secondary'}`}
            onClick={() => setActiveTab('manual')}
          >
            Manual Entry
          </button>
          <button
            type="button"
            className={`btn ${activeTab === 'upload' ? 'btn-primary' : 'btn-secondary'}`}
            onClick={() => setActiveTab('upload')}
          >
            Upload Receipt
          </button>
          <button
            type="button"
            className={`btn ${activeTab === 'obligation' ? 'btn-primary' : 'btn-secondary'}`}
            onClick={() => setActiveTab('obligation')}
          >
            Add Loan/Insurance
          </button>
          <button type="button" className="btn btn-ghost" onClick={handleLogout}>
            Logout
          </button>
        </div>

        {activeTab === 'manual' ? (
          <form className="transaction-form transaction-form-grid" onSubmit={handleManualSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="manual_type">Type</label>
              <select id="manual_type" name="type" value={manualForm.type} onChange={updateManualField}>
                <option value="outflow">Outflow</option>
                <option value="inflow">Inflow</option>
              </select>
            </div>
            <div className="form-group">
              <label htmlFor="amount">Amount</label>
              <input id="amount" name="amount" type="number" step="0.01" min="0" value={manualForm.amount} onChange={updateManualField} required />
            </div>
            <div className="form-group">
              <label htmlFor="date">Date</label>
              <input id="date" name="date" type="date" value={manualForm.date} onChange={updateManualField} required />
            </div>
            <div className="form-group">
              <label htmlFor="category">Category</label>
              <input id="category" name="category" type="text" value={manualForm.category} onChange={updateManualField} required />
            </div>
            <div className="form-group">
              <label htmlFor="description">Description</label>
              <input id="description" name="description" type="text" value={manualForm.description} onChange={updateManualField} required />
            </div>
            <button className="btn btn-primary full-width" type="submit" disabled={isSavingManual}>
              {isSavingManual ? 'Saving...' : 'Save Transaction'}
            </button>
          </form>
        ) : activeTab === 'upload' ? (
          <form className="transaction-form" onSubmit={handleUploadSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="upload_type">Receipt Type</label>
              <select id="upload_type" value={uploadType} onChange={(event) => setUploadType(event.target.value)}>
                <option value="outflow">Outflow</option>
                <option value="inflow">Inflow</option>
              </select>
            </div>
            <div className="form-group">
              <label htmlFor="receipt_file">Receipt File</label>
              <input id="receipt_file" type="file" accept="image/*" onChange={(event) => setUploadFile(event.target.files?.[0] || null)} required />
            </div>
            <button className="btn btn-primary" type="submit" disabled={isUploading}>
              {isUploading ? 'Analyzing receipt with AI...' : 'Analyze & Save'}
            </button>
          </form>
        ) : (
          <form className="transaction-form obligation-form-grid" onSubmit={handleObligationSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="obligation_type">Obligation Type</label>
              <select
                id="obligation_type"
                name="obligation_type"
                value={obligationForm.obligation_type}
                onChange={updateObligationField}
              >
                <option value="loan">Loan</option>
                <option value="insurance">Insurance</option>
              </select>
            </div>
            {obligationForm.obligation_type === 'insurance' ? (
              <>
                <div className="form-group">
                  <label htmlFor="insurance_name">Insurance Policy Name</label>
                  <input id="insurance_name" name="insurance_name" type="text" value={obligationForm.insurance_name} onChange={updateObligationField} required />
                </div>
                <div className="form-group">
                  <label htmlFor="premium_amount">Premium Amount</label>
                  <input id="premium_amount" name="premium_amount" type="number" min="0" step="0.01" value={obligationForm.premium_amount} onChange={updateObligationField} required />
                </div>
                <div className="form-group">
                  <label htmlFor="premium_cycle_days">Premium Cycle (days)</label>
                  <input id="premium_cycle_days" name="premium_cycle_days" type="number" min="1" step="1" value={obligationForm.premium_cycle_days} onChange={updateObligationField} required />
                </div>
                <div className="form-group">
                  <label htmlFor="last_premium_paid_date">Last Premium Paid Date</label>
                  <input id="last_premium_paid_date" name="last_premium_paid_date" type="date" value={obligationForm.last_premium_paid_date} onChange={updateObligationField} required />
                </div>
                <div className="form-group">
                  <label htmlFor="grace_penalty_rate">Grace/Late Penalty %</label>
                  <input id="grace_penalty_rate" name="grace_penalty_rate" type="number" min="0" step="0.01" value={obligationForm.grace_penalty_rate} onChange={updateObligationField} />
                </div>
              </>
            ) : (
              <>
                <div className="form-group">
                  <label htmlFor="loan_name">Loan Name</label>
                  <input id="loan_name" name="loan_name" type="text" value={obligationForm.loan_name} onChange={updateObligationField} required />
                </div>
                <div className="form-group">
                  <label htmlFor="loan_amount">Outstanding Amount</label>
                  <input id="loan_amount" name="loan_amount" type="number" min="0" step="0.01" value={obligationForm.loan_amount} onChange={updateObligationField} required />
                </div>
                <div className="form-group">
                  <label htmlFor="interest_rate">Interest Rate %</label>
                  <input id="interest_rate" name="interest_rate" type="number" min="0" step="0.01" value={obligationForm.interest_rate} onChange={updateObligationField} required />
                </div>
                <div className="form-group">
                  <label htmlFor="late_payment_penalty_rate">Late Penalty %</label>
                  <input id="late_payment_penalty_rate" name="late_payment_penalty_rate" type="number" min="0" step="0.01" value={obligationForm.late_payment_penalty_rate} onChange={updateObligationField} />
                </div>
                <div className="form-group">
                  <label htmlFor="payment_timeline_days">Payment Timeline (days)</label>
                  <input id="payment_timeline_days" name="payment_timeline_days" type="number" min="1" step="1" value={obligationForm.payment_timeline_days} onChange={updateObligationField} required />
                </div>
                <div className="form-group">
                  <label htmlFor="last_payment_date">Last Payment Date</label>
                  <input id="last_payment_date" name="last_payment_date" type="date" value={obligationForm.last_payment_date} onChange={updateObligationField} required />
                </div>
                <div className="form-group">
                  <label htmlFor="emi_amount">Expected Current-Cycle Payable</label>
                  <input id="emi_amount" name="emi_amount" type="number" min="0" step="0.01" value={obligationForm.emi_amount} onChange={updateObligationField} />
                </div>
              </>
            )}
            <button className="btn btn-primary full-width" type="submit" disabled={isSavingObligation}>
              {isSavingObligation ? 'Saving obligation...' : 'Add Obligation'}
            </button>
          </form>
        )}

        <p role="status" aria-live="polite" className={`status ${status.type || ''}`}>
          {status.message}
        </p>
      </section>

      <section className="dashboard-bottom">
        <div className="data-card card-risk">
          <div className="card-title-row">
            <h3>Obligation Risk Ranking</h3>
            <button
              type="button"
              className={`insight-toggle ${intelligentInsightEnabled ? 'insight-toggle-on' : 'insight-toggle-off'}`}
              onClick={() => {
                setIntelligentInsightEnabled((prev) => !prev)
                setInsightError('')
                if (intelligentInsightEnabled) {
                  setIntelligentInsightData(null)
                }
              }}
            >
              Intelligent Insight
            </button>
            <div className="info-anchor" ref={loanInfoAnchorRef}>
              <button
                type="button"
                className="info-mark"
                onClick={() => setShowLoanRiskInfo((prev) => !prev)}
                aria-label="How obligation risk ranking is calculated"
                title="How obligation risk ranking is calculated"
                aria-expanded={showLoanRiskInfo}
              >
                i
              </button>
              {showLoanRiskInfo && (
                <div className="info-popover">
                  <p className="muted popover-title">Loan risk formula</p>
                  <p className="formula-block">
                    Risk Score = 0.35 × DueUrgency + 0.20 × InterestFactor + 0.20 × PenaltyFactor + 0.15 × AffordabilityFactor + 0.10 × ExposureFactor
                  </p>
                  <ul className="list-clean popover-list">
                    <li><strong>DueUrgency:</strong> 100 (overdue), 90 (≤3 days), 75 (≤7), 60 (≤15), 40 (≤30), else 20.</li>
                    <li><strong>InterestFactor:</strong> clamp((interestRate ÷ 24) × 100, 0, 100).</li>
                    <li><strong>PenaltyFactor:</strong> clamp((latePenaltyRate ÷ 8) × 100, 0, 100).</li>
                    <li><strong>AffordabilityFactor:</strong> 100 if cash &lt; payable, else clamp((payable ÷ cash) × 100, 5, 100).</li>
                    <li><strong>ExposureFactor:</strong> clamp((payable ÷ 50000) × 100, 5, 100).</li>
                    <li><strong>ReserveTarget:</strong> min(due, max(due × urgencyRatio, due × 0.4)).</li>
                    <li><strong>ExpectedInflowBeforeDue:</strong> avgDailyInflow × daysUntilDue × 0.65.</li>
                    <li><strong>PayNow:</strong> min(cash, reserveTarget).</li>
                    <li><strong>Arrange:</strong> max(0, reserveTarget - (payNow + inflowSupport)).</li>
                    <li><strong>Defer:</strong> max(0, due - (payNow + inflowSupport)).</li>
                  </ul>
                  {topRiskLoan && (
                    <>
                      <p className="muted popover-title">Worked example: {topRiskLoan.loanName}</p>
                      <p className="formula-block">
                        = 0.35 × {topRiskLoan.factorValues.dueUrgencyFactor.toFixed(2)} + 0.20 × {topRiskLoan.factorValues.interestFactor.toFixed(2)} + 0.20 × {topRiskLoan.factorValues.penaltyFactor.toFixed(2)} + 0.15 × {topRiskLoan.factorValues.affordabilityFactor.toFixed(2)} + 0.10 × {topRiskLoan.factorValues.exposureFactor.toFixed(2)}
                      </p>
                      <p className="formula-result">= {topRiskLoan.riskScore.toFixed(2)}</p>
                      <p className="formula-block">
                        Reserve = {formatCurrency(topRiskLoan.reserveTargetAmount)}; Pay now = {formatCurrency(topRiskLoan.suggestedPayNow)}; Inflow support = {formatCurrency(topRiskLoan.expectedInflowSupport)}; Arrange = {formatCurrency(topRiskLoan.arrangeAmount)}; Defer = {formatCurrency(topRiskLoan.deferAmount)}
                      </p>
                    </>
                  )}
                </div>
              )}
            </div>
          </div>
          {intelligentInsightEnabled && isFetchingInsight ? (
            <p className="muted">Generating intelligent insight from scraped news and obligations...</p>
          ) : intelligentInsightEnabled && insightError ? (
            <p className="text-danger">{insightError}</p>
          ) : intelligentInsightEnabled ? (
            <>
              {Array.isArray(intelligentInsightData?.important_insights) && intelligentInsightData.important_insights.length > 0 && (
                <div className="score-info-panel">
                  <p className="muted popover-title">Important Insights</p>
                  <ul className="list-clean popover-list">
                    {intelligentInsightData.important_insights.map((insight, index) => (
                      <li key={`${insight.headline || 'insight'}-${index}`}>
                        <strong>{insight.headline || `Insight ${index + 1}`}</strong> ({insight.impact_level || 'MEDIUM'})<br />
                        <span className="muted">{insight.reason || '-'}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {aiRanking.length === 0 ? (
                <p className="muted">No AI ranking generated yet.</p>
              ) : (
                <ul className="list-clean risk-list">
                  {aiRanking.map((loan, index) => (
                    <li key={`${loan.loan_name || 'obligation'}-${index}`} className="risk-item">
                      <div className="risk-item-head">
                        <strong>#{loan.rank || index + 1} {loan.loan_name || `Obligation ${index + 1}`}</strong>
                        <span className={`pill ${getRiskPillClass(Math.max(0, 100 - index * 15))}`}>AI Rank</span>
                      </div>
                      <p className="muted risk-item-meta">
                        Pay now: {formatCurrency(safeNumber(loan.pay_now))} · Arrange: {formatCurrency(safeNumber(loan.arrange))} · Defer: {formatCurrency(safeNumber(loan.defer))}
                      </p>
                      <p className="muted risk-item-meta">{loan.reasoning || 'AI reasoning unavailable.'}</p>
                    </li>
                  ))}
                </ul>
              )}

              <p className="risk-item-action">{intelligentInsightData?.overall_reasoning || 'Overall AI reasoning unavailable.'}</p>
            </>
          ) : loanRiskRanking.length === 0 ? (
            <p className="muted">No payment schedule data available.</p>
          ) : (
            <ul className="list-clean risk-list">
              {loanRiskRanking.map((loan, index) => (
                <li key={loan.id} className="risk-item">
                  <div className="risk-item-head">
                    <strong>#{index + 1} {loan.loanName}</strong>
                    <span className={`pill ${getRiskPillClass(loan.riskScore)}`}>Risk {loan.riskScore.toFixed(1)}</span>
                  </div>
                  <p className="muted risk-item-meta">
                    Due: {formatDate(loan.nextDueDate)} ({loan.daysUntilDue} days)
                  </p>
                  <p className="muted risk-item-meta">
                    Payable: {formatCurrency(loan.estimatedDueAmount)} · Interest: {loan.interestRate.toFixed(1)}% · Penalty: {loan.latePenaltyRate.toFixed(1)}%
                  </p>
                  <p className={`risk-item-action ${getRecommendationClass(loan.recommendation)}`}>{loan.recommendation}</p>
                  <p className="muted risk-item-meta">{loan.recommendationDetail}</p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="right-stack">
        <div className="data-card card-score">
          <div className="card-title-row">
            <h3>CIBIL-like Score</h3>
            <div className="info-anchor" ref={scoreInfoAnchorRef}>
              <button
                type="button"
                className="info-mark"
                onClick={() => setShowScoreInfo((prev) => !prev)}
                aria-label="How score is calculated"
                title="How score is calculated"
                aria-expanded={showScoreInfo}
              >
                i
              </button>
              {showScoreInfo && financialMetrics.hasData && (
                <div className="info-popover">
                  <p className="muted popover-title">Score formula</p>
                  <p className="formula-block">
                    Score = round(300 + 6 × (0.35 × Liquidity + 0.25 × CashflowDiscipline + 0.20 × Stability + 0.20 × RepaymentTrack))
                  </p>
                  <p className="muted popover-title">Current factor values</p>
                  <ul className="list-clean popover-list">
                    {financialMetrics.factors.map((factor) => (
                      <li key={factor.label}>
                        <strong>{factor.label}</strong> ({factor.weight}%): {factor.value.toFixed(1)} / 100<br />
                        <span className="muted">{factor.detail}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
          {!financialMetrics.hasData ? (
            <p className="muted">No consented AA history available. Re-register with consent phrase "i consent".</p>
          ) : (
            <>
              <p className="score-value">{financialMetrics.score}</p>
              <p className="metric-row">Band: <strong className={getScoreBandClass(scoreBand)}>{scoreBand}</strong></p>
              <p className="muted metric-row">Assessment Period: {financialMetrics.periodLabel}</p>
            </>
          )}
        </div>

        <div className="data-card card-transactions">
          <div className="card-title-row">
            <h3>Most Recent Transactions</h3>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => setShowAllTransactions((prev) => !prev)}
              disabled={recentTransactions.length <= 5}
            >
              {showAllTransactions ? 'View Recent' : 'View All'}
            </button>
          </div>
          {recentTransactions.length === 0 ? (
            <p className="muted">No recent transactions yet. Add one above to see it here.</p>
          ) : (
            <ul className="list-clean tx-list">
              {transactionsToDisplay.map((tx) => (
                <li key={tx.id} className="tx-item">
                  <div className="tx-item-head">
                    <strong>{formatDate(tx.date)}</strong>
                    <span className={`pill ${getTxTypePillClass(tx.type)}`}>{tx.type}</span>
                  </div>
                  <p className="tx-item-main">{formatCurrency(tx.amount)} · {tx.category} ({tx.source})</p>
                  <p className="muted tx-item-desc">{tx.description}</p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="data-card card-days">
          <h3>Days To Zero</h3>
          {!financialMetrics.hasData ? (
            <p className="muted">No consented AA history available to estimate runway.</p>
          ) : (
            <>
              <p className="score-value">
                {financialMetrics.daysToZero === null ? '∞' : financialMetrics.daysToZero}
              </p>
              <p className="metric-row">Status: <strong className={getRunwayClass(daysToZeroLabel)}>{daysToZeroLabel}</strong></p>
              <div className="metric-grid">
                <p>Avg Daily Inflow <strong>{formatCurrency(financialMetrics.avgDailyInflow)}</strong></p>
                <p>Base Daily Outflow <strong>{formatCurrency(financialMetrics.avgDailyOutflow)}</strong></p>
                <p>Obligation Daily Load <strong>{formatCurrency(financialMetrics.obligationDailyLoad)}</strong></p>
                <p>Adjusted Daily Outflow <strong>{formatCurrency(financialMetrics.adjustedDailyOutflow)}</strong></p>
                <p>Daily Net <strong className={financialMetrics.dailyNet < 0 ? 'text-danger' : 'text-success'}>{formatCurrency(financialMetrics.dailyNet)}</strong></p>
              </div>

              <div className="projection-controls">
                <label>
                  History Days
                  <input
                    type="number"
                    min="30"
                    max="730"
                    step="10"
                    value={historyRangeDays}
                    onChange={(event) => setHistoryRangeDays(Number(event.target.value) || 365)}
                  />
                </label>
                <label>
                  Forecast Days
                  <input
                    type="number"
                    min="30"
                    max="365"
                    step="10"
                    value={predictionRangeDays}
                    onChange={(event) => setPredictionRangeDays(Number(event.target.value) || 120)}
                  />
                </label>
              </div>

              <div className="chart-card">
                <div className="chart-legend">
                  <span><i className="legend-dot history"></i> Historical</span>
                  <span><i className="legend-dot forecast"></i> Forecast</span>
                </div>
                <svg className="cashflow-chart" viewBox="0 0 1000 220" preserveAspectRatio="none">
                  {historyPath && <path d={historyPath} className="chart-line-history" />}
                  {forecastPath && <path d={forecastPath} className="chart-line-forecast" />}
                </svg>
                <p className="muted chart-caption">
                  Range: {projectionSeries.historyPoints[0]?.date || '-'} to {projectionSeries.forecastPoints[projectionSeries.forecastPoints.length - 1]?.date || '-'}
                </p>
              </div>
            </>
          )}
        </div>
        </div>
      </section>
    </main>
  )
}
