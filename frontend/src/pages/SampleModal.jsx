import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'

// ── Sample building data ────────────────────────────────────────────────────
const SAMPLE_SCORE = 68

const SAMPLE_BARS = [
  { label: 'Envelope & Energy',   score: 52 },
  { label: 'Orientation & Solar', score: 65 },
  { label: 'Renewable Access',    score: 40 },
  { label: 'Passive Design',      score: 78 },
  { label: 'Climate-Design Fit',  score: 60 },
]

const SAMPLE_RECS = [
  'Install facade insulation — pre-1975 concrete panels have near-zero thermal resistance',
  'Replace single-pane glazing with double low-E glass — est. 18% energy reduction',
  'Rooftop PV feasible (south-facing flat roof) — 55% renewable access potential',
]

// ── SVG Score Gauge ─────────────────────────────────────────────────────────
function ScoreGauge({ score, size = 130 }) {
  const sw   = 10
  const r    = (size - sw) / 2
  const circ = 2 * Math.PI * r
  const fill = circ - (score / 100) * circ
  const color = score >= 50 ? '#00c896' : '#e05555'

  return (
    <div style={{ position: 'relative', width: size, height: size, flexShrink: 0 }}>
      <svg width={size} height={size} style={{ display: 'block' }}>
        <circle
          cx={size / 2} cy={size / 2} r={r}
          fill="none" stroke="#252525" strokeWidth={sw}
        />
        <motion.circle
          cx={size / 2} cy={size / 2} r={r}
          fill="none" stroke={color} strokeWidth={sw}
          strokeLinecap="round"
          strokeDasharray={circ}
          initial={{ strokeDashoffset: circ }}
          animate={{ strokeDashoffset: fill }}
          transition={{ duration: 1.1, ease: 'easeOut', delay: 0.3 }}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <div style={{
        position: 'absolute', top: '50%', left: '50%',
        transform: 'translate(-50%,-50%)', textAlign: 'center', pointerEvents: 'none',
      }}>
        <div style={{
          fontSize: '2rem', fontWeight: 900, color,
          fontFamily: 'Roboto Mono, monospace', lineHeight: 1,
        }}>
          {score}
        </div>
        <div style={{ fontSize: '0.6rem', color: '#555', marginTop: 2 }}>/ 100</div>
      </div>
    </div>
  )
}

// ── Animated category bar ────────────────────────────────────────────────────
function CategoryBar({ label, score, delay = 0 }) {
  const color = score >= 70 ? '#00c896' : score >= 45 ? '#f47a49' : '#e05555'
  return (
    <div style={{ marginBottom: 10 }}>
      <div style={{
        display: 'flex', justifyContent: 'space-between',
        fontSize: '0.75rem', marginBottom: 5,
      }}>
        <span style={{ color: '#ccc' }}>{label}</span>
        <span style={{ color, fontFamily: 'Roboto Mono, monospace', fontWeight: 700 }}>{score}</span>
      </div>
      <div style={{ height: 4, background: '#222', borderRadius: 2, overflow: 'hidden' }}>
        <motion.div
          style={{ height: '100%', background: color, borderRadius: 2 }}
          initial={{ width: 0 }}
          animate={{ width: `${score}%` }}
          transition={{ duration: 0.7, ease: 'easeOut', delay: 0.4 + delay }}
        />
      </div>
    </div>
  )
}

// ── Main modal component ─────────────────────────────────────────────────────
export default function SampleModal({ onClose }) {
  const navigate = useNavigate()

  // ESC key close
  useEffect(() => {
    const fn = (e) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', fn)
    return () => window.removeEventListener('keydown', fn)
  }, [onClose])

  // Lock body scroll
  useEffect(() => {
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = '' }
  }, [])

  return (
    <motion.div
      className="modal-overlay"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      onClick={onClose}
    >
      <motion.div
        className="modal-box"
        initial={{ opacity: 0, y: 28, scale: 0.96 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={{ opacity: 0, y: 16, scale: 0.97 }}
        transition={{ type: 'spring', stiffness: 300, damping: 28 }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Close */}
        <button className="modal-close-btn" onClick={onClose} aria-label="Close modal">✕</button>

        {/* Header */}
        <p className="modal-tag">SAMPLE RESULT</p>
        <h2 className="modal-title">Apartment Block, Barcelona, 1972</h2>
        <p className="modal-sub">Residential · South-facing · Concrete construction</p>

        {/* Score row */}
        <div className="modal-score-row">
          <ScoreGauge score={SAMPLE_SCORE} size={120} />
          <div className="modal-score-info">
            <p className="modal-score-lbl">Feasibility Score</p>
            <p className="modal-verdict">RETROFIT RECOMMENDED</p>
            <p className="modal-score-note">
              Medium viability — targeted interventions advised
            </p>
          </div>
        </div>

        {/* Category bars */}
        <p className="modal-section-label">Category Breakdown</p>
        <div className="modal-bars">
          {SAMPLE_BARS.map((b, i) => (
            <CategoryBar key={b.label} {...b} delay={i * 0.07} />
          ))}
        </div>

        {/* Recommendations */}
        <p className="modal-section-label">Top Recommendations</p>
        <div className="modal-recs">
          {SAMPLE_RECS.map((r, i) => (
            <div key={i} className="modal-rec">
              <span className="modal-rec-n">{i + 1}.</span>
              <span className="modal-rec-text">{r}</span>
            </div>
          ))}
        </div>

        {/* CTA */}
        <button
          className="btn-primary modal-cta"
          onClick={() => { onClose(); navigate('/questionnaire') }}
        >
          Start Your Assessment →
        </button>

        <p className="modal-disclaimer">
          Scores shown are illustrative only. Actual results depend on your building data.
        </p>
      </motion.div>
    </motion.div>
  )
}
