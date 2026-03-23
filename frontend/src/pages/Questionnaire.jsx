import { useState, useRef, useEffect, Fragment } from 'react'
import { useNavigate } from 'react-router-dom'
import axios from 'axios'
import './Questionnaire.css'

// ── Constants ─────────────────────────────────────────────────────────────────

const DEFAULT_WEIGHTS = [30, 20, 20, 15, 15]
const WEIGHT_LABELS   = [
  'Envelope & Energy',
  'Orientation & Solar Exposure',
  'Renewable Energy Access',
  'Passive Design',
  'Climate-Design Alignment',
]
const TOTAL_STEPS = 4

const BUILDING_TYPES = [
  {
    value: 'Residential',
    label: 'Residential',
    sub: 'Houses & apartments',
    img: 'https://images.unsplash.com/photo-1545324418-cc1a3fa10c00?w=400',
  },
  {
    value: 'Commercial',
    label: 'Commercial',
    sub: 'Offices & retail',
    img: 'https://images.unsplash.com/photo-1486325212027-8081e485255e?w=400',
  },
  {
    value: 'Industrial',
    label: 'Industrial',
    sub: 'Factories & warehouses',
    img: 'https://images.unsplash.com/photo-1504307651254-35680f356dfd?w=400',
  },
  {
    value: 'Institutional',
    label: 'Institutional',
    sub: 'Schools & hospitals',
    img: 'https://images.unsplash.com/photo-1562774053-701939374585?w=400',
  },
]

const STEP_LABELS = ['Building', 'Energy', 'Facade', 'Review']

const YEAR_MIN = 1900
const YEAR_MAX = 2015

function getEraLabel(year) {
  const y = Number(year)
  if (y <= 1944) return 'Pre-war construction'
  if (y <= 1969) return 'Post-war reconstruction era'
  if (y <= 1984) return 'Energy crisis era — high retrofit priority'
  if (y <= 1999) return 'Late 20th century build'
  return 'Early 21st century — check regulations'
}

// ── Step 2 SVG icons ──────────────────────────────────────────────────────────

const IconArrowUp = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <line x1="14" y1="22" x2="14" y2="6" />
    <polyline points="8,12 14,6 20,12" />
  </svg>
)
const IconArrowDown = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <line x1="14" y1="6" x2="14" y2="22" />
    <polyline points="8,16 14,22 20,16" />
  </svg>
)
const IconArrowRight = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <line x1="6" y1="14" x2="22" y2="14" />
    <polyline points="16,8 22,14 16,20" />
  </svg>
)
const IconArrowLeft = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <line x1="22" y1="14" x2="6" y2="14" />
    <polyline points="12,8 6,14 12,20" />
  </svg>
)

// Glazing cross-section icons (side-profile, panes as vertical lines)
const IconSinglePane = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
    <line x1="14" y1="4" x2="14" y2="24" />
  </svg>
)
const IconSingleTinted = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
    <rect x="11" y="4" width="6" height="20" fill="currentColor" fillOpacity="0.18" stroke="none" />
    <line x1="14" y1="4" x2="14" y2="24" />
  </svg>
)
const IconDoublePane = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
    <line x1="10" y1="4" x2="10" y2="24" />
    <line x1="18" y1="4" x2="18" y2="24" />
  </svg>
)
const IconDoubleLowE = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
    <line x1="9" y1="4" x2="9" y2="24" />
    <line x1="19" y1="4" x2="19" y2="24" />
    <line x1="14" y1="4" x2="14" y2="24" strokeDasharray="2.5 2" />
  </svg>
)
const IconTriplePane = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
    <line x1="7" y1="4" x2="7" y2="24" />
    <line x1="14" y1="4" x2="14" y2="24" />
    <line x1="21" y1="4" x2="21" y2="24" />
  </svg>
)
const IconTripleLowE = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
    <line x1="6" y1="4" x2="6" y2="24" />
    <line x1="14" y1="4" x2="14" y2="24" />
    <line x1="22" y1="4" x2="22" y2="24" />
    <line x1="10" y1="4" x2="10" y2="24" strokeDasharray="2.5 2" />
    <line x1="18" y1="4" x2="18" y2="24" strokeDasharray="2.5 2" />
  </svg>
)

// Insulation icons
const IconLeaf = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <path d="M14 22 C14 22 6 17 6 11 C6 6 10 4 14 4 C18 4 22 6 22 11 C22 17 14 22 14 22Z" />
    <line x1="14" y1="22" x2="10" y2="13" />
  </svg>
)
const IconLayers = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
    <line x1="4" y1="8"  x2="24" y2="8"  />
    <line x1="4" y1="13" x2="24" y2="13" />
    <line x1="4" y1="18" x2="24" y2="18" />
    <line x1="4" y1="23" x2="24" y2="23" />
  </svg>
)
const IconNoInsulation = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
    <line x1="4" y1="14" x2="24" y2="14" />
    <line x1="10" y1="8"  x2="18" y2="20" />
    <line x1="18" y1="8"  x2="10" y2="20" />
  </svg>
)

// HVAC icons
const IconFlame = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <path d="M14 24 C9 24 6 20 6 16 C6 12 9 10 9 10 C9 14 12 15 12 15 C10 12 13 7 14 4 C17 8 19 11 18 15 C20 13 21 10 19 8 C22 11 23 15 22 18 C21 22 18 24 14 24Z" />
  </svg>
)
const IconCircleArrow = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <path d="M22 14 A8 8 0 1 1 14 6" />
    <polyline points="14,2 14,6 18,6" />
  </svg>
)

// Roof icons (filled silhouettes)
const IconFlatRoof = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <rect x="4" y="11" width="20" height="7" rx="1" />
  </svg>
)
const IconPitchedRoof = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="4,22 14,6 24,22" />
    <line x1="4" y1="22" x2="24" y2="22" />
  </svg>
)
const IconGreenRoof = () => (
  <svg className="s2-icon" width="28" height="28" viewBox="0 0 28 28" fill="none"
    stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <path d="M4 20 Q14 7 24 20Z" />
    <line x1="10" y1="17" x2="10" y2="13" />
    <line x1="14" y1="14" x2="14" y2="10" />
    <line x1="18" y1="17" x2="18" y2="13" />
  </svg>
)

const ORIENT_ICONS = {
  'North-facing': <IconArrowUp />,
  'South-facing': <IconArrowDown />,
  'East-facing':  <IconArrowRight />,
  'West-facing':  <IconArrowLeft />,
}

const GLAZING_ICONS = {
  single:        <IconSinglePane />,
  single_tinted: <IconSingleTinted />,
  double_clear:  <IconDoublePane />,
  double_low_e:  <IconDoubleLowE />,
  triple_clear:  <IconTriplePane />,
  triple_low_e:  <IconTripleLowE />,
}

const INSULATION_ICONS = {
  Eco:      <IconLeaf />,
  Standard: <IconLayers />,
  None:     <IconNoInsulation />,
}

const HVAC_ICONS = {
  Conventional: <IconFlame />,
  Renewable:    <IconCircleArrow />,
}

const ROOF_ICONS = {
  flat:    <IconFlatRoof />,
  pitched: <IconPitchedRoof />,
  green:   <IconGreenRoof />,
}

// ── Step progress indicator ───────────────────────────────────────────────────

function StepIndicator({ currentStep }) {
  return (
    <div className="q-stepper">
      {STEP_LABELS.map((label, i) => {
        const done   = i < currentStep
        const active = i === currentStep
        return (
          <Fragment key={i}>
            {i > 0 && <div className={`q-step-line ${done ? 'done' : ''}`} />}
            <div className="q-step-node">
              <div className={`q-step-dot ${done ? 'done' : active ? 'active' : ''}`}>
                {done ? '✓' : i + 1}
              </div>
              <span className={`q-step-lbl ${done ? 'done' : active ? 'active' : ''}`}>
                {label}
              </span>
            </div>
          </Fragment>
        )
      })}
    </div>
  )
}

// ── Main component ────────────────────────────────────────────────────────────

export default function Questionnaire() {
  const navigate = useNavigate()

  // ── Form state ─────────────────────────────────────────────────────────────
  const [step, setStep] = useState(0)
  const [form, setForm] = useState({
    building_function:    '',
    location:             '',
    year_built:           '1975',   // slider default
    building_height_m:    '',
    orientation:          '',
    glazing_type:         '',
    insulation_type:      '',
    hvac_type:            '',
    roof_type:            '',
    solar_panels:         false,
    smart_systems:        false,
    rainwater_harvesting: false,
  })

  // ── Step 0 specific state ──────────────────────────────────────────────────
  const [heightVisible,     setHeightVisible]     = useState(false)
  const [addrSuggestions,   setAddrSuggestions]   = useState([])
  const [showSuggestions,   setShowSuggestions]   = useState(false)
  const [showUnlockPulse,   setShowUnlockPulse]   = useState(false)

  // ── Image state ────────────────────────────────────────────────────────────
  const [imageFile,    setImageFile]    = useState(null)
  const [imagePreview, setImagePreview] = useState(null)
  const fileInputRef = useRef(null)

  // ── Weight state ───────────────────────────────────────────────────────────
  const [weights,     setWeights]     = useState([...DEFAULT_WEIGHTS])
  const [showWeights, setShowWeights] = useState(false)

  // ── Submission state ───────────────────────────────────────────────────────
  const [submitting, setSubmitting] = useState(false)
  const [error,      setError]      = useState('')

  // ── Refs ───────────────────────────────────────────────────────────────────
  const addrWrapRef  = useRef(null)
  const debounceRef  = useRef(null)
  const prevCanRef   = useRef(false)

  // ── Helpers ────────────────────────────────────────────────────────────────
  const set = (key, val) => setForm(f => ({ ...f, [key]: val }))

  const updateWeight = (index, newVal) => {
    const updated = [...weights]
    updated[index] = newVal
    setWeights(updated)
  }

  const handleImage = (file) => {
    if (!file) return
    setImageFile(file)
    setImagePreview(URL.createObjectURL(file))
  }

  // ── Validation ─────────────────────────────────────────────────────────────
  const canProceed = () => {
    if (step === 0) return !!(form.building_function && form.location && form.year_built)
    if (step === 1) return !!(form.orientation && form.glazing_type && form.insulation_type && form.hvac_type && form.roof_type)
    if (step === 2) return true
    if (step === 3) return !!imageFile
    return true
  }

  // Pulse animation when Continue first becomes enabled
  useEffect(() => {
    if (step !== 0) return
    const current = canProceed()
    if (current && !prevCanRef.current) {
      setShowUnlockPulse(true)
      const t = setTimeout(() => setShowUnlockPulse(false), 700)
      return () => clearTimeout(t)
    }
    prevCanRef.current = current
  })

  // Close address dropdown on outside click
  useEffect(() => {
    const fn = (e) => {
      if (addrWrapRef.current && !addrWrapRef.current.contains(e.target)) {
        setShowSuggestions(false)
      }
    }
    document.addEventListener('mousedown', fn)
    return () => document.removeEventListener('mousedown', fn)
  }, [])

  // ── Address autocomplete ───────────────────────────────────────────────────
  const handleAddressChange = (val) => {
    set('location', val)
    clearTimeout(debounceRef.current)
    if (val.length < 3) {
      setAddrSuggestions([])
      setShowSuggestions(false)
      return
    }
    debounceRef.current = setTimeout(async () => {
      try {
        const res  = await fetch(
          `https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(val)}&limit=5`,
          { headers: { 'Accept-Language': 'en' } }
        )
        const data = await res.json()
        const names = data.map(d => d.display_name)
        setAddrSuggestions(names)
        setShowSuggestions(names.length > 0)
      } catch {
        // Nominatim unavailable — silently ignore
      }
    }, 400)
  }

  // ── Submit ─────────────────────────────────────────────────────────────────
  const handleSubmit = async () => {
    setSubmitting(true)
    setError('')
    try {
      const formData = new FormData()
      formData.append('image',   imageFile)
      formData.append('form',    JSON.stringify(form))
      formData.append('weights', JSON.stringify(weights))

      const res = await axios.post('/api/submit', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 300000,
      })

      navigate('/success', {
        state: {
          sessionId: res.data.session_id,
          form,
          steps: res.data.steps,
        },
      })
    } catch (err) {
      setError(err.response?.data?.detail || 'Something went wrong. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  // ── Derived values for year slider ─────────────────────────────────────────
  const yearVal  = Number(form.year_built) || 1975
  const fillPct  = `${((yearVal - YEAR_MIN) / (YEAR_MAX - YEAR_MIN)) * 100}%`
  const eraLabel = getEraLabel(yearVal)

  // ── Nav row helpers ────────────────────────────────────────────────────────
  const stepsRemaining = TOTAL_STEPS - 1 - step

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="q-page">

      {/* Sticky header with progress line */}
      <div className="q-sticky-header" style={{ flexDirection: 'column', gap: 0, padding: 0, zIndex: 100 }}>
        <div style={{ display: 'flex', alignItems: 'center', padding: '14px 24px', width: '100%' }}>
          <span style={{ fontSize: '0.85rem', fontWeight: 700, letterSpacing: 2, color: '#fff' }}>
            RETRO<span style={{ color: '#f47a49' }}>GRADE</span>
          </span>
        </div>
        <div style={{ width: '100%', height: 2, background: '#1e1e1e' }}>
          <div style={{
            height: '100%',
            width: `${(step / (TOTAL_STEPS - 1)) * 100}%`,
            background: '#00c896',
            transition: 'width 0.4s ease',
            borderRadius: '0 2px 2px 0',
          }} />
        </div>
      </div>

      {/* Progress dots (below header) */}
      <div className="progress-bar" style={{ maxWidth: 640, width: '100%', marginTop: 32, position: 'relative', zIndex: 1 }}>
        {Array.from({ length: TOTAL_STEPS }).map((_, i) => (
          <div
            key={i}
            className={`progress-step ${i < step ? 'done' : i === step ? 'current' : ''}`}
          />
        ))}
      </div>

      {/* Main card */}
      <div className="card" style={{ maxWidth: 640, width: '100%', position: 'relative', zIndex: 1 }}>

        {/* ── Step progress indicator (inside card) ── */}
        <StepIndicator currentStep={step} />

        {/* ══════════════════════════════════════════════════════════════════ */}
        {/* STEP 0 — Building Information                                      */}
        {/* ══════════════════════════════════════════════════════════════════ */}
        {step === 0 && (
          <>
            <p className="card-title" style={{ marginBottom: 4 }}>Building Information</p>
            <p className="card-subtitle">Tell us about the building you want to assess.</p>

            {/* ── Building Type — photo cards ── */}
            <span className="q-label">Building Function</span>
            <div className="q-photo-grid">
              {BUILDING_TYPES.map(bt => {
                const selected = form.building_function === bt.value
                return (
                  <div
                    key={bt.value}
                    className={`q-photo-card ${selected ? 'q-photo-card--selected' : ''}`}
                    onClick={() => set('building_function', bt.value)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={e => e.key === 'Enter' && set('building_function', bt.value)}
                    aria-pressed={selected}
                  >
                    <img
                      className="q-photo-img"
                      src={bt.img}
                      alt={bt.label}
                      loading="lazy"
                      draggable={false}
                    />
                    <div className="q-photo-overlay">
                      <span className="q-photo-label">{bt.label}</span>
                      <span className="q-photo-sub">{bt.sub}</span>
                    </div>
                    {selected && <div className="q-photo-check">✓</div>}
                  </div>
                )
              })}
            </div>

            <div className="q-section-divider" />

            {/* ── Building Address with autocomplete ── */}
            <span className="q-label">Building Address</span>
            <div className="q-addr-wrap" ref={addrWrapRef}>
              <div className="q-addr-field">
                {/* Location pin icon */}
                <svg
                  className="q-addr-icon"
                  width="14" height="14" viewBox="0 0 24 24"
                  fill="none" stroke="currentColor" strokeWidth="2"
                  strokeLinecap="round" strokeLinejoin="round"
                >
                  <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" />
                  <circle cx="12" cy="10" r="3" />
                </svg>
                <input
                  className="q-addr-input"
                  type="text"
                  placeholder="e.g. Carrer de Provença 123, Barcelona, Spain"
                  value={form.location}
                  onChange={e => handleAddressChange(e.target.value)}
                  onFocus={() => addrSuggestions.length > 0 && setShowSuggestions(true)}
                  autoComplete="off"
                />
              </div>
              {showSuggestions && addrSuggestions.length > 0 && (
                <div className="q-addr-dropdown">
                  {addrSuggestions.map((s, i) => (
                    <div
                      key={i}
                      className="q-addr-item"
                      onMouseDown={() => {
                        set('location', s)
                        setShowSuggestions(false)
                        setAddrSuggestions([])
                      }}
                    >
                      {s}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="q-section-divider" />

            {/* ── Year Built — slider ── */}
            <span className="q-label">Year Built</span>
            <div className="q-year-display">
              <span className="q-year-value">{yearVal}</span>
              <span className="q-era-tag">{eraLabel}</span>
            </div>
            <input
              type="range"
              className="q-year-range"
              min={YEAR_MIN}
              max={YEAR_MAX}
              step={1}
              value={yearVal}
              onChange={e => set('year_built', e.target.value)}
              style={{ '--pct': fillPct }}
            />
            <div className="q-year-ticks">
              <span className="q-year-tick">1900</span>
              <span className="q-year-tick">1940</span>
              <span className="q-year-tick">1970</span>
              <span className="q-year-tick">2000</span>
              <span className="q-year-tick">2015</span>
            </div>

            <div className="q-section-divider" />

            {/* ── Building Height — collapsible optional ── */}
            <button
              className="q-height-toggle"
              type="button"
              onClick={() => setHeightVisible(v => !v)}
              aria-expanded={heightVisible}
            >
              <span style={{ fontSize: '0.95rem', lineHeight: 1 }}>
                {heightVisible ? '−' : '+'}
              </span>
              {heightVisible ? 'Hide building height' : 'Add building height (optional)'}
            </button>
            <div className={`q-height-collapse ${heightVisible ? 'open' : ''}`}>
              <input
                className="q-field-input"
                type="number"
                placeholder="e.g. 12.5 m"
                min="2" max="500" step="0.5"
                value={form.building_height_m}
                onChange={e => set('building_height_m', e.target.value)}
              />
            </div>
          </>
        )}

        {/* ══════════════════════════════════════════════════════════════════ */}
        {/* STEP 1 — Orientation & Building Systems                            */}
        {/* ══════════════════════════════════════════════════════════════════ */}
        {step === 1 && (
          <>
            <p className="card-title">Orientation & Building Systems</p>
            <p className="card-subtitle">Select the primary facade orientation and the building's mechanical systems.</p>

            <p className="section-label">Primary Facade Orientation</p>
            <div className="option-grid cols-2">
              {['North-facing', 'South-facing', 'East-facing', 'West-facing'].map(o => (
                <div
                  key={o}
                  className={`option-card ${form.orientation === o ? 'selected' : ''}`}
                  onClick={() => set('orientation', o)}
                >
                  <span className="option-icon">{ORIENT_ICONS[o]}</span>
                  <span className="option-label">{o}</span>
                </div>
              ))}
            </div>

            <p className="section-label">Glazing Type</p>
            <div className="option-grid cols-2" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
              {[
                { key: 'single',        label: 'Single Pane'   },
                { key: 'single_tinted', label: 'Single Tinted' },
                { key: 'double_clear',  label: 'Double Clear'  },
                { key: 'double_low_e',  label: 'Double Low-E'  },
                { key: 'triple_clear',  label: 'Triple Clear'  },
                { key: 'triple_low_e',  label: 'Triple Low-E'  },
              ].map(({ key, label }) => (
                <div
                  key={key}
                  className={`option-card ${form.glazing_type === key ? 'selected' : ''}`}
                  onClick={() => set('glazing_type', key)}
                >
                  <span className="option-icon">{GLAZING_ICONS[key]}</span>
                  <span className="option-label">{label}</span>
                </div>
              ))}
            </div>

            <p className="section-label">Insulation Type</p>
            <div className="option-grid cols-2" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
              {['Eco', 'Standard', 'None'].map(ins => (
                <div
                  key={ins}
                  className={`option-card ${form.insulation_type === ins ? 'selected' : ''}`}
                  onClick={() => set('insulation_type', ins)}
                >
                  <span className="option-icon">{INSULATION_ICONS[ins]}</span>
                  <span className="option-label">{ins}</span>
                </div>
              ))}
            </div>

            <p className="section-label">HVAC Type</p>
            <div className="option-grid cols-2">
              {['Conventional', 'Renewable'].map(h => (
                <div
                  key={h}
                  className={`option-card ${form.hvac_type === h ? 'selected' : ''}`}
                  onClick={() => set('hvac_type', h)}
                >
                  <span className="option-icon">{HVAC_ICONS[h]}</span>
                  <span className="option-label">{h}</span>
                </div>
              ))}
            </div>

            <p className="section-label">Roof Type</p>
            <div className="option-grid cols-2" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
              {[
                { key: 'flat',    label: 'Flat'    },
                { key: 'pitched', label: 'Pitched' },
                { key: 'green',   label: 'Green'   },
              ].map(({ key, label }) => (
                <div
                  key={key}
                  className={`option-card ${form.roof_type === key ? 'selected' : ''}`}
                  onClick={() => set('roof_type', key)}
                >
                  <span className="option-icon">{ROOF_ICONS[key]}</span>
                  <span className="option-label">{label}</span>
                </div>
              ))}
            </div>
          </>
        )}

        {/* ══════════════════════════════════════════════════════════════════ */}
        {/* STEP 2 — Green Features                                            */}
        {/* ══════════════════════════════════════════════════════════════════ */}
        {step === 2 && (
          <>
            <p className="card-title">Green Features</p>
            <p className="card-subtitle">Toggle which green systems are currently present in the building.</p>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {[
                { key: 'solar_panels',         label: 'Solar Panels',                sub: 'Photovoltaic or solar thermal'    },
                { key: 'smart_systems',        label: 'Smart Building Systems',      sub: 'BMS / automated demand control'  },
                { key: 'rainwater_harvesting', label: 'Rainwater Harvesting System', sub: 'Collection and reuse of rainfall' },
              ].map(({ key, label, sub }) => (
                <div className="toggle-row" key={key}>
                  <div>
                    <div className="toggle-label">{label}</div>
                    <div className="toggle-sub">{sub}</div>
                  </div>
                  <label className="toggle">
                    <input
                      type="checkbox"
                      checked={form[key]}
                      onChange={e => set(key, e.target.checked)}
                    />
                    <span className="toggle-track" />
                  </label>
                </div>
              ))}
            </div>
          </>
        )}

        {/* ══════════════════════════════════════════════════════════════════ */}
        {/* STEP 3 — Facade Image + optional weights                           */}
        {/* ══════════════════════════════════════════════════════════════════ */}
        {step === 3 && (
          <>
            <p className="card-title">Facade Image</p>
            <p className="card-subtitle">Upload a clear photo of the building's primary facade. This is used for automated image segmentation.</p>

            <div
              className="upload-area"
              onDragOver={e => { e.preventDefault(); e.currentTarget.classList.add('drag-over') }}
              onDragLeave={e => e.currentTarget.classList.remove('drag-over')}
              onDrop={e => {
                e.preventDefault()
                e.currentTarget.classList.remove('drag-over')
                handleImage(e.dataTransfer.files[0])
              }}
              onClick={() => !imagePreview && fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png"
                style={{ display: 'none' }}
                onChange={e => handleImage(e.target.files[0])}
              />
              {imagePreview ? (
                <>
                  <img src={imagePreview} alt="facade preview" className="image-preview" />
                  <button
                    className="btn-ghost"
                    style={{ marginTop: 12 }}
                    onClick={e => { e.stopPropagation(); setImageFile(null); setImagePreview(null) }}
                  >
                    Remove image
                  </button>
                </>
              ) : (
                <>
                  <div className="upload-icon">📷</div>
                  <div className="upload-text">Click to upload or drag & drop</div>
                  <div className="upload-hint">JPG or PNG · Max 20 MB</div>
                </>
              )}
            </div>

            <div style={{ marginTop: 28 }}>
              <button
                className="btn-ghost"
                style={{ width: '100%', justifyContent: 'center' }}
                onClick={() => setShowWeights(v => !v)}
              >
                {showWeights ? '▲ Hide weight settings' : '⚖️ Customise feasibility weights (optional)'}
              </button>

              {showWeights && (
                <div style={{ marginTop: 18, padding: '18px 0' }}>
                  <p style={{ fontSize: '0.78rem', color: 'var(--muted)', marginBottom: 16 }}>
                    Adjust how much each parameter contributes to the final feasibility score.
                    The default weights sum to 100.
                  </p>
                  {WEIGHT_LABELS.map((label, i) => (
                    <div className="slider-row" key={label}>
                      <span className="slider-name">{label}</span>
                      <input
                        type="range"
                        className="slider-input"
                        min={0} max={50} step={1}
                        value={weights[i]}
                        onChange={e => updateWeight(i, Number(e.target.value))}
                      />
                      <span className="slider-value">{weights[i]}</span>
                    </div>
                  ))}
                  <div style={{
                    marginTop: 12, padding: '10px 14px',
                    background: 'var(--surface2)', borderRadius: 'var(--radius)',
                    fontSize: '0.8rem', display: 'flex', justifyContent: 'space-between',
                  }}>
                    <span style={{ color: 'var(--muted)' }}>Total weight</span>
                    <span style={{
                      color: weights.reduce((a, b) => a + b, 0) === 100 ? 'var(--green)' : 'var(--orange)',
                      fontWeight: 700, fontFamily: 'Roboto Mono, monospace',
                    }}>
                      {weights.reduce((a, b) => a + b, 0)} / 100
                    </span>
                  </div>
                </div>
              )}
            </div>

            {error && (
              <p style={{ color: 'var(--orange)', fontSize: '0.85rem', marginTop: 14 }}>
                ⚠ {error}
              </p>
            )}
          </>
        )}

        {/* ── Navigation row ─────────────────────────────────────────────── */}
        <div className="q-nav-row">
          {/* Left — Back button */}
          <div className="q-nav-left">
            {step === 0 ? (
              <button className="q-back-btn" onClick={() => navigate('/')}>
                ← Back to Home
              </button>
            ) : (
              <button className="q-back-btn" onClick={() => setStep(s => s - 1)}>
                ← Back
              </button>
            )}
          </div>

          {/* Center — Step counter */}
          <div className="q-nav-center">
            Step {step + 1} of {TOTAL_STEPS}
            {stepsRemaining > 0 && ` · ${stepsRemaining} step${stepsRemaining > 1 ? 's' : ''} remaining`}
          </div>

          {/* Right — Continue / Submit */}
          <div className="q-nav-right">
            {step < TOTAL_STEPS - 1 ? (
              <button
                className={`btn-primary ${showUnlockPulse ? 'btn-unlock-pulse' : ''}`}
                style={{ opacity: canProceed() ? 1 : 0.4, cursor: canProceed() ? 'pointer' : 'not-allowed' }}
                disabled={!canProceed()}
                onClick={() => setStep(s => s + 1)}
              >
                Continue →
              </button>
            ) : (
              <button
                className="btn-primary"
                style={{ opacity: (canProceed() && !submitting) ? 1 : 0.4 }}
                disabled={!canProceed() || submitting}
                onClick={handleSubmit}
              >
                {submitting ? 'Analysing…' : 'Run Analysis →'}
              </button>
            )}
          </div>
        </div>

      </div>
    </div>
  )
}
