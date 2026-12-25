import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../api/client'

const reviewStatus = {
  queued: 'Reviewing in cloud…',
  reviewed: 'Reviewed',
  review_delayed: 'Review delayed',
  review_failed: 'Review failed',
  api_audit_only: 'API audit only',
}

function averageScore(attempts, field) {
  const values = attempts.map(a => a[field]).filter(v => typeof v === 'number')
  if (!values.length) return '—'
  return `${Math.round(values.reduce((sum, v) => sum + v, 0) / values.length)}/100`
}

export default function HistoryPage() {
  const [tickets, setTickets] = useState(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    api.get('/users/me/history', { signal: controller.signal })
      .then(({ data }) => setTickets(data))
      .catch(() => { if (!controller.signal.aborted) setError(true) })
    return () => controller.abort()
  }, [])

  const allAttempts = (tickets ?? []).flatMap(t => t.attempts ?? [])

  return (
    <main className="container report-page">
      <h1>Engineering History</h1>
      {error && <p role="alert">Could not load your history.</p>}
      {!tickets && !error && <p role="status">Loading history…</p>}

      {allAttempts.length > 0 && (
        <section className="opaque-panel report-panel">
          <h2>Skill Profile (Across {allAttempts.length} attempt{allAttempts.length === 1 ? '' : 's'})</h2>
          <div className="skill-grid">
            <div className="skill-stat">
              <span>Behavioral Tests</span>
              <strong className="mono">{averageScore(allAttempts, 'behavioral_score')}</strong>
            </div>
            <div className="skill-stat">
              <span>Requirements Discovery</span>
              <strong className="mono">{averageScore(allAttempts, 'discovery_score')}</strong>
            </div>
            <div className="skill-stat">
              <span>API Design</span>
              <strong className="mono">{averageScore(allAttempts, 'api_score')}</strong>
            </div>
            <div className="skill-stat">
              <span>Code Quality</span>
              <strong className="mono">{averageScore(allAttempts, 'code_score')}</strong>
            </div>
          </div>
        </section>
      )}

      {tickets?.length === 0 && (
        <p>No tickets yet. <Link to="/workspace">Open the workspace</Link> to pick a backend track and start.</p>
      )}

      {tickets?.map(ticket => (
        <section key={ticket.id} className="opaque-panel report-panel">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
            <h2 style={{ marginBottom: 0 }}>
              <Link to={`/workspace?ticket=${ticket.id}`}>{ticket.title}</Link>
            </h2>
            <span className="mono" style={{ fontSize: '0.8rem', opacity: 0.75 }}>
              {ticket.track} · {ticket.difficulty}
            </span>
          </div>

          {ticket.attempts.length === 0 ? (
            <p style={{ marginTop: '0.5rem' }}>No attempts yet.</p>
          ) : (
            <ul className="review-findings">
              {ticket.attempts.map((attempt, index) => (
                <li className="review-criterion" key={attempt.id}>
                  <Link to={`/review/${attempt.id}`}>Attempt {index + 1}</Link>
                  <span>{reviewStatus[attempt.status] ?? attempt.status}</span>
                  <span className="mono" style={{ fontSize: '0.85rem' }}>
                    {attempt.behavioral_score !== null
                      ? `Tests ${attempt.behavioral_score}/100`
                      : attempt.requirements_score !== null
                        ? `Contract ${attempt.requirements_score}/100`
                        : 'Pending'}
                    {attempt.discovery_score !== null ? ` · Discovery ${attempt.discovery_score}/100` : ''}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
    </main>
  )
}
