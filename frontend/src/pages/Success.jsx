import { useLocation, useNavigate } from 'react-router-dom'

// ── Shared sub-components ─────────────────────────────────────────────────────

const MetricCard = ({ label, value, unit }) => (
  <div style={{
    background: 'var(--surface2)', border: '1px solid var(--border)',
    borderRadius: 'var(--radius)', padding: '12px 16px',
    flex: 1, minWidth: 120,
  }}>
    <div style={{ fontSize: '0.7rem', color: 'var(--muted)', marginBottom: 4,
                  textTransform: 'uppercase', letterSpacing: '0.5px' }}>
      {label}
    </div>
    <div style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--text)' }}>
      {value ?? '—'}
      {value != null && unit && (
        <span style={{ fontSize: '0.72rem', color: 'var(--muted)', marginLeft: 4, fontWeight: 400 }}>
          {unit}
        </span>
      )}
    </div>
  </div>
)

const ScoreGauge = ({ score, verdict }) => {
  const color = score > 90 ? '#2563a8' : score >= 50 ? 'var(--green)' : '#e05555'
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center',
                  padding: '24px 0 16px', gap: 8 }}>
      <div style={{ fontSize: '0.7rem', color: 'var(--muted)',
                    textTransform: 'uppercase', letterSpacing: '1px' }}>
        Retrofit Viability Score
      </div>
      <div style={{ fontSize: '4.5rem', fontWeight: 900, color,
                    lineHeight: 1, fontFamily: 'Roboto Mono, monospace' }}>
        {score?.toFixed(1)}
      </div>
      <div style={{
        fontSize: '0.72rem', fontWeight: 700, letterSpacing: '1.5px',
        color, textTransform: 'uppercase',
        background: `${color}18`, border: `1px solid ${color}40`,
        borderRadius: 20, padding: '4px 14px',
      }}>
        {verdict}
      </div>
    </div>
  )
}

// One category bar — weight comes dynamically from the API response
const CategoryBar = ({ label, score, max, weightPct }) => {
  const pct   = max > 0 ? (score / max) * 100 : 0
  const color = pct >= 70 ? 'var(--green)' : pct >= 45 ? 'var(--orange)' : '#e05555'
  return (
    <div style={{ marginBottom: 12 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between',
                    fontSize: '0.75rem', marginBottom: 5 }}>
        <span style={{ color: 'var(--text)', fontWeight: 500 }}>{label}</span>
        <span style={{ color: 'var(--muted)', fontFamily: 'Roboto Mono, monospace' }}>
          {score?.toFixed(1)} / {max}
          <span style={{ marginLeft: 8, color: 'var(--surface3, #555)' }}>{weightPct}</span>
        </span>
      </div>
      <div style={{ height: 6, background: 'var(--surface2)', borderRadius: 3, overflow: 'hidden' }}>
        <div style={{ height: '100%', width: `${pct}%`, background: color,
                      borderRadius: 3, transition: 'width 0.6s ease' }} />
      </div>
    </div>
  )
}

// Category keys and labels — weights come from API response
const CAT_KEYS = [
  { key: 'envelope_energy',     label: 'Envelope & Thermal'  },
  { key: 'orientation_solar',   label: 'Orientation & Solar' },
  { key: 'renewable_access',    label: 'Renewable Energy'    },
  { key: 'passive_design',      label: 'Passive Design'      },
  { key: 'climate_design',      label: 'Climate-Design Fit'  },
]
const DEFAULT_WEIGHTS = [30, 20, 20, 15, 15]

// ── Main page ─────────────────────────────────────────────────────────────────
export default function Success() {
  const { state } = useLocation()
  const navigate  = useNavigate()

  const sessionId = state?.sessionId || '—'
  const form      = state?.form      || {}
  const steps     = state?.steps     || {}

  const seg     = steps.image_segmentation || {}
  const geo     = steps.geocoding          || {}
  const climate = steps.climate            || {}
  const reg     = steps.regression         || {}
  const feas    = steps.feasibility        || {}
  const report  = steps.report             || {}

  const hasScore  = feas.status === 'ok'
  const hasPDF    = report.status === 'ok'
  const breakdown = feas.category_breakdown || {}

  // Compute weight percentages from API response (reflects user's slider values)
  const rawWeights = feas.weights || DEFAULT_WEIGHTS
  const weightTotal = rawWeights.reduce((a, b) => a + b, 0) || 100
  const weightPcts  = rawWeights.map(w => `${Math.round(w / weightTotal * 100)}%`)

  return (
    <div className="page-shell">

      {/* Logo */}
      <div style={{ width: '100%', maxWidth: 640, marginBottom: 32 }}>
        <span style={{ fontSize: '0.85rem', fontWeight: 700, letterSpacing: 2 }}>
          RETRO<span style={{ color: 'var(--orange)' }}>GRADE</span>
        </span>
      </div>

      <div className="card">

        {/* Header */}
        <p className="card-title" style={{ marginBottom: 4 }}>Analysis complete</p>
        <p className="card-subtitle" style={{ marginBottom: 24 }}>
          Results saved to RetroGrade-Data.csv
        </p>

        {/* Session ID */}
        <div style={{
          background: 'var(--surface2)', border: '1px solid var(--border)',
          borderRadius: 'var(--radius)', padding: '10px 16px',
          display: 'flex', justifyContent: 'space-between', alignItems: 'center',
          marginBottom: 28,
        }}>
          <span style={{ fontSize: '0.75rem', color: 'var(--muted)',
                         textTransform: 'uppercase', letterSpacing: '0.5px' }}>Session ID</span>
          <span style={{ fontFamily: 'Roboto Mono, monospace', fontSize: '0.9rem', color: 'var(--green)' }}>
            {sessionId}
          </span>
        </div>

        {/* ── Feasibility score ─────────────────────────────────────────────── */}
        {hasScore && (
          <>
            <ScoreGauge score={feas.score} verdict={feas.verdict} />

            {/* Hard fails warning */}
            {feas.hard_fails?.length > 0 && (
              <div style={{
                background: '#e0555518', border: '1px solid #e0555540',
                borderRadius: 'var(--radius)', padding: '12px 16px',
                fontSize: '0.8rem', color: '#e05555', marginTop: 8, marginBottom: 16,
              }}>
                <strong>Structural limitations detected:</strong>
                <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
                  {feas.hard_fails.map((f, i) => <li key={i}>{f}</li>)}
                </ul>
              </div>
            )}

            {/* Category breakdown — weights reflect user sliders */}
            <p className="section-label" style={{ marginTop: 20 }}>Category Breakdown</p>
            <div style={{ marginBottom: 24 }}>
              {CAT_KEYS.map(({ key, label }, i) => (
                <CategoryBar
                  key={key}
                  label={label}
                  score={breakdown[key] ?? 0}
                  max={100}
                  weightPct={weightPcts[i]}
                />
              ))}
            </div>

            {/* Recommendations */}
            {feas.recommendations?.length > 0 && (
              <>
                <p className="section-label">Recommendations</p>
                <div style={{ marginBottom: 24 }}>
                  {feas.recommendations.map((rec, i) => {
                    const isPriority = rec.startsWith('PRIORITY:')
                    const text = rec.replace('PRIORITY: ', '')
                    return (
                      <div key={i} style={{
                        display: 'flex', gap: 12, padding: '10px 0',
                        borderBottom: '1px solid var(--border)', fontSize: '0.8rem',
                      }}>
                        <span style={{
                          minWidth: 20, fontWeight: 700,
                          color: isPriority ? 'var(--orange)' : 'var(--green)',
                          fontFamily: 'Roboto Mono, monospace',
                        }}>
                          {i + 1}.
                        </span>
                        <span style={{ color: 'var(--text)', lineHeight: 1.5 }}>{text}</span>
                      </div>
                    )
                  })}
                </div>
              </>
            )}
          </>
        )}

        {/* ── Key metrics ───────────────────────────────────────────────────── */}
        <p className="section-label">Key Results</p>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 24 }}>
          <MetricCard label="WWR"     value={seg.wwr_percent != null ? `${seg.wwr_percent}%` : null} />
          <MetricCard label="Facade"  value={seg.facade_material} />
          <MetricCard label="Climate" value={climate.koppen_class} unit={climate.koppen_label} />
          <MetricCard label="Energy"  value={reg.energy_kwh} unit="kWh/m²/yr" />
          <MetricCard label="Carbon"  value={reg.carbon_kg}  unit="kgCO₂e/m²" />
        </div>

        {/* ── Location ──────────────────────────────────────────────────────── */}
        {geo.status === 'ok' && (
          <>
            <p className="section-label">Location</p>
            <div style={{
              display: 'flex', gap: 10, marginBottom: 24, fontSize: '0.83rem',
              color: 'var(--muted)', background: 'var(--surface2)',
              border: '1px solid var(--border)', borderRadius: 'var(--radius)',
              padding: '10px 14px',
            }}>
              <span>{form.location}</span>
              <span style={{ marginLeft: 'auto', fontFamily: 'Roboto Mono, monospace', color: 'var(--text)' }}>
                {geo.lat?.toFixed(4)}, {geo.lon?.toFixed(4)}
              </span>
            </div>
          </>
        )}

        {/* ── Building inputs ───────────────────────────────────────────────── */}
        <p className="section-label">Building Inputs</p>
        <div style={{ marginBottom: 28 }}>
          {[
            ['Function',    form.building_function],
            ['Year Built',  form.year_built],
            ['Height',      form.building_height_m ? `${form.building_height_m} m` : null],
            ['Orientation', form.orientation],
            ['Glazing',     form.glazing_type ? form.glazing_type.replace(/_/g, ' ') : null],
            ['Insulation',  form.insulation_type],
            ['HVAC',        form.hvac_type],
          ].map(([label, value]) => value ? (
            <div key={label} style={{
              display: 'flex', justifyContent: 'space-between',
              padding: '9px 0', borderBottom: '1px solid var(--border)', fontSize: '0.83rem',
            }}>
              <span style={{ color: 'var(--muted)' }}>{label}</span>
              <span>{value}</span>
            </div>
          ) : null)}
        </div>

        {/* ── PDF download ──────────────────────────────────────────────────── */}
        {hasPDF && (
          <a
            href={`/api/report/${sessionId}`}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-primary"
            style={{ display: 'flex', justifyContent: 'center', marginBottom: 12, textDecoration: 'none' }}
          >
            Download PDF Report
          </a>
        )}

        <button
          className="btn-ghost"
          style={{ width: '100%', justifyContent: 'center' }}
          onClick={() => navigate('/questionnaire')}
        >
          + Assess another building
        </button>

      </div>
    </div>
  )
}
