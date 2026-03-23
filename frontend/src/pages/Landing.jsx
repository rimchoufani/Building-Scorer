import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import SampleModal from './SampleModal'
import './Landing.css'

// ── Static data ──────────────────────────────────────────────────────────────

const STEPS = [
  {
    n: '01', label: 'Input', desc: 'Building data + facade photo',
    tooltip: 'Fill four screens of building metadata and upload one facade JPG or PNG — takes about 2 minutes.',
    highlight: false,
  },
  {
    n: '02', label: 'Analysis', desc: 'Image segmentation & climate data',
    tooltip: 'SegFormer detects WWR, facade material and vegetation. Open-Meteo provides 3-year Köppen climate classification.',
    highlight: false,
  },
  {
    n: '03', label: 'Prediction', desc: 'Energy & carbon regression model',
    tooltip: 'Our ML regression model estimates energy use intensity (kWh/m²/yr) and carbon output (kgCO₂e/m²).',
    highlight: true,
  },
  {
    n: '04', label: 'Score', desc: 'Weighted feasibility score 0–100',
    tooltip: 'A 5-category rule engine with 12+ compound rules, interaction penalties, and user-adjustable weights.',
    highlight: false,
  },
  {
    n: '05', label: 'Report', desc: 'Detailed PDF assessment report',
    tooltip: '7-section PDF: score summary, building profile, segmentation images, climate charts, energy predictions, retrofit solutions, and impact estimates.',
    highlight: true,
  },
]

const TRUST_STATS = [
  { value: '5', label: 'Analysis dimensions', desc: 'Envelope, solar, renewables, passive, climate' },
  { value: '12+', label: 'Compound rules', desc: 'Context-aware scoring logic' },
  { value: '< 5 min', label: 'Full assessment', desc: 'From address to PDF report' },
]

const POWERED_BY = ['SegFormer', 'CLIP', 'Open-Meteo', 'RandomForest', 'Nominatim']

const PREVIEW_BARS = [
  { label: 'Thermal Performance',  score: 52 },
  { label: 'Structural Readiness', score: 71 },
  { label: 'Cost Feasibility',     score: 64 },
]

// ── Framer-motion variants ───────────────────────────────────────────────────

const fadeUp = {
  hidden:  { opacity: 0, y: 28 },
  visible: (i) => ({
    opacity: 1, y: 0,
    transition: { delay: i * 0.12, duration: 0.55, ease: [0.22, 1, 0.36, 1] },
  }),
}

// ── Sub-components ────────────────────────────────────────────────────────────

function ScoreGaugeMini({ score = 74, size = 110 }) {
  const sw   = 9
  const r    = (size - sw) / 2
  const circ = 2 * Math.PI * r
  const fill = circ - (score / 100) * circ
  return (
    <div style={{ position: 'relative', width: size, height: size, flexShrink: 0 }}>
      <svg width={size} height={size}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#252525" strokeWidth={sw} />
        <circle
          cx={size / 2} cy={size / 2} r={r} fill="none"
          stroke="#00c896" strokeWidth={sw} strokeLinecap="round"
          strokeDasharray={circ} strokeDashoffset={fill}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <div style={{
        position: 'absolute', top: '50%', left: '50%',
        transform: 'translate(-50%,-50%)', textAlign: 'center',
      }}>
        <div style={{ fontSize: '1.6rem', fontWeight: 900, color: '#00c896', fontFamily: 'Roboto Mono, monospace', lineHeight: 1 }}>
          {score}
        </div>
        <div style={{ fontSize: '0.55rem', color: '#555' }}>/ 100</div>
      </div>
    </div>
  )
}

function PreviewBar({ label, score }) {
  const color = score >= 70 ? '#00c896' : score >= 45 ? '#f47a49' : '#e05555'
  return (
    <div style={{ marginBottom: 9 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', marginBottom: 4 }}>
        <span style={{ color: '#aaa' }}>{label}</span>
        <span style={{ color, fontFamily: 'Roboto Mono, monospace', fontWeight: 700 }}>{score}</span>
      </div>
      <div style={{ height: 4, background: '#1e1e1e', borderRadius: 2, overflow: 'hidden' }}>
        <div style={{ height: '100%', width: `${score}%`, background: color, borderRadius: 2 }} />
      </div>
    </div>
  )
}

function MethodologyModal({ onClose }) {
  useEffect(() => {
    const fn = (e) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', fn)
    return () => window.removeEventListener('keydown', fn)
  }, [onClose])

  useEffect(() => {
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = '' }
  }, [])

  return (
    <motion.div
      className="modal-overlay"
      initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      onClick={onClose}
    >
      <motion.div
        className="modal-box modal-box--sm"
        initial={{ opacity: 0, y: 24, scale: 0.96 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={{ opacity: 0, y: 16, scale: 0.97 }}
        transition={{ type: 'spring', stiffness: 300, damping: 28 }}
        onClick={(e) => e.stopPropagation()}
      >
        <button className="modal-close-btn" onClick={onClose}>✕</button>
        <p className="modal-tag">METHODOLOGY</p>
        <h2 className="modal-title">About RetroGrade</h2>

        <p className="method-body">
          RetroGrade is a Stage 1 technical feasibility tool. It uses image segmentation
          (SegFormer + CLIP), geocoding (Nominatim / OpenStreetMap), climate data
          (Open-Meteo / PVGIS 2020–2022), and a Random Forest regression model to
          estimate energy use intensity and retrofit viability.
        </p>
        <div className="method-warning">
          <strong>Disclaimer:</strong> Scores are indicative only. This tool does not
          constitute a legally binding Energy Performance Certificate (EPC), structural
          survey, or professional engineering assessment. Prediction accuracy is
          approximately ±12% on holdout test data. Always commission a qualified energy
          assessor before committing to retrofit works.
        </div>
        <p className="method-footer">
          Data: PVGIS (EU) · Open-Meteo · OpenStreetMap / Nominatim · EU EPC registries ·
          Model: scikit-learn RandomForestRegressor · IAAC Research Studio II · 2026
        </p>
      </motion.div>
    </motion.div>
  )
}

// ── Main component ────────────────────────────────────────────────────────────

export default function Landing() {
  const navigate = useNavigate()

  const [modalOpen,    setModalOpen]    = useState(false)
  const [methodOpen,   setMethodOpen]   = useState(false)
  const [menuOpen,     setMenuOpen]     = useState(false)
  const [scrolled,     setScrolled]     = useState(false)

  // Glassmorphism header on scroll
  useEffect(() => {
    const fn = () => setScrolled(window.scrollY > 30)
    window.addEventListener('scroll', fn, { passive: true })
    return () => window.removeEventListener('scroll', fn)
  }, [])

  // Close menu on ESC
  useEffect(() => {
    const fn = (e) => { if (e.key === 'Escape') setMenuOpen(false) }
    window.addEventListener('keydown', fn)
    return () => window.removeEventListener('keydown', fn)
  }, [])

  // Lock body scroll when menu open
  useEffect(() => {
    document.body.style.overflow = menuOpen ? 'hidden' : ''
    return () => { document.body.style.overflow = '' }
  }, [menuOpen])

  return (
    <div className="landing">

      {/* ── STICKY HEADER ──────────────────────────────────────────────────── */}
      <header className={`site-header ${scrolled ? 'site-header--glass' : ''}`}>
        <div className="site-header__inner">
          <span className="logo">RETRO<span>GRADE</span></span>
          <span className="logo-sub hide-mobile">IAAC · Research Studio II · 2026</span>
          <nav className="site-nav hide-mobile">
            <button className="nav-text-btn" onClick={() => setModalOpen(true)}>
              Sample Result
            </button>
            <button className="btn-primary nav-cta" onClick={() => navigate('/questionnaire')}>
              Start Assessment →
            </button>
          </nav>
          {/* Hamburger */}
          <button
            className="hamburger show-mobile"
            onClick={() => setMenuOpen(v => !v)}
            aria-label="Toggle menu"
            aria-expanded={menuOpen}
          >
            <span className={`ham-bar ${menuOpen ? 'ham-open' : ''}`} />
            <span className={`ham-bar ${menuOpen ? 'ham-open' : ''}`} />
            <span className={`ham-bar ${menuOpen ? 'ham-open' : ''}`} />
          </button>
        </div>
      </header>

      {/* Mobile drawer */}
      <AnimatePresence>
        {menuOpen && (
          <motion.div
            className="mobile-drawer"
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.2 }}
          >
            <button
              className="mobile-drawer__item"
              onClick={() => { setModalOpen(true); setMenuOpen(false) }}
            >
              See a Sample Result →
            </button>
            <button
              className="btn-primary mobile-drawer__cta"
              onClick={() => navigate('/questionnaire')}
            >
              Start Assessment →
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── HERO ───────────────────────────────────────────────────────────── */}
      <section className="hero">
        <motion.p
          className="hero-tag"
          variants={fadeUp} custom={0}
          initial="hidden" animate="visible"
        >
          Early Feasibility Assessment
        </motion.p>

        <motion.h1
          className="hero-title"
          variants={fadeUp} custom={1}
          initial="hidden" animate="visible"
        >
          Is your building <br />
          <span className="accent-green">ready to retrofit</span>?
        </motion.h1>

        <motion.p
          className="hero-desc"
          variants={fadeUp} custom={2}
          initial="hidden" animate="visible"
        >
          Get a retrofit feasibility score in under 5 minutes — no engineer required.
        </motion.p>

        <motion.p
          className="hero-secondary"
          variants={fadeUp} custom={3}
          initial="hidden" animate="visible"
        >
          You'll need: building address, construction year, and a facade photo.
        </motion.p>

        <motion.div
          className="hero-btns"
          variants={fadeUp} custom={4}
          initial="hidden" animate="visible"
        >
          <button
            className="btn-primary hero-cta btn-pulse"
            onClick={() => navigate('/questionnaire')}
          >
            Start Assessment →
          </button>
          <button className="btn-ghost hero-ghost" onClick={() => setModalOpen(true)}>
            See a Sample Result →
          </button>
        </motion.div>
      </section>

      {/* ── INTERACTIVE STEPS ─────────────────────────────────────────────── */}
      <section className="steps-section">
        <p className="section-tag">How it works</p>
        <div className="steps-row">
          {STEPS.map((s, i) => (
            <motion.div
              key={s.n}
              className={`step-card ${s.highlight ? 'step-card--hl' : ''}`}
              initial={{ opacity: 0, y: 24 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.07, duration: 0.45, ease: 'easeOut' }}
              whileHover={{ scale: 1.04, y: -3 }}
            >
              <span className="step-n">{s.n}</span>
              <span className="step-label">{s.label}</span>
              <span className="step-short">{s.desc}</span>
              <p className="step-tooltip">{s.tooltip}</p>
              <span className="step-underline" />
            </motion.div>
          ))}
        </div>
      </section>

      {/* ── TRUST SIGNALS ─────────────────────────────────────────────────── */}
      <section className="trust-section">
        <p className="section-tag">Why trust RetroGrade?</p>
        <div className="trust-grid">
          {TRUST_STATS.map((t, i) => (
            <motion.div
              key={t.value}
              className="trust-card"
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.08, duration: 0.45 }}
            >
              <span className="trust-value">{t.value}</span>
              <span className="trust-label">{t.label}</span>
              <span className="trust-desc">{t.desc}</span>
            </motion.div>
          ))}
        </div>
        <div className="powered-row">
          <span className="powered-label">Powered by:</span>
          {POWERED_BY.map((src) => (
            <span key={src} className="source-badge">{src}</span>
          ))}
        </div>
      </section>

      {/* ── SAMPLE OUTPUT PREVIEW ─────────────────────────────────────────── */}
      <section className="preview-section">
        <p className="section-tag">What you'll get</p>
        <motion.div
          className="preview-card"
          initial={{ opacity: 0, y: 24 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.5 }}
        >
          {/* Fade overlay at bottom */}
          <div className="preview-fade" />

          <div className="preview-inner">
            {/* Score + label */}
            <div className="preview-score-row">
              <ScoreGaugeMini score={74} size={110} />
              <div className="preview-score-text">
                <p className="preview-score-lbl">Retrofit Viability Score</p>
                <p className="preview-verdict">74 — Good Retrofit Potential</p>
                <p className="preview-bldg">Apartment Block · Barcelona · 1975</p>
              </div>
            </div>

            {/* Sub-score bars */}
            <div className="preview-bars">
              {PREVIEW_BARS.map((b) => <PreviewBar key={b.label} {...b} />)}
            </div>

            {/* PDF mock */}
            <div className="pdf-teaser">
              <div className="pdf-mock">
                <div className="pdf-line w-55" />
                <div className="pdf-line w-35" />
                <div className="pdf-block" />
                <div className="pdf-line w-75" />
                <div className="pdf-line w-50" />
                <div className="pdf-line w-65" />
              </div>
              <p className="pdf-label">Your report will look like this</p>
            </div>
          </div>
        </motion.div>
      </section>

      {/* ── FOOTER ────────────────────────────────────────────────────────── */}
      <footer className="landing-footer">
        <div className="footer-disc">
          <button className="info-icon-btn" onClick={() => setMethodOpen(true)} title="Methodology & limitations">
            ℹ
          </button>
          <span>RetroGrade — Stage 1: Technical Viability · Not a legally binding EPC</span>
          <button className="footer-link-btn" onClick={() => setMethodOpen(true)}>
            Methodology
          </button>
        </div>
        <span className="footer-credits">IAAC · Research Studio II · 2026</span>
      </footer>

      {/* ── SAMPLE RESULT MODAL ─────────────────────────────────────────────── */}
      <AnimatePresence>
        {modalOpen && <SampleModal onClose={() => setModalOpen(false)} />}
      </AnimatePresence>

      {/* ── METHODOLOGY MODAL ───────────────────────────────────────────────── */}
      <AnimatePresence>
        {methodOpen && <MethodologyModal onClose={() => setMethodOpen(false)} />}
      </AnimatePresence>

    </div>
  )
}
