import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../api/client'

const reviewStatus = {
  queued: 'Code review queued',
  reviewed: 'Reviewed',
  review_delayed: 'Code review delayed',
  review_failed: 'Code review unavailable',
  api_audit_only: 'API audit only',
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

  return (
    <main className="container report-page">
      <h1>History</h1>
      {error && <p role="alert">Could not load your history.</p>}
      {!tickets && !error && <p role="status">Loading history…</p>}
      {tickets?.length === 0 && <p>No tickets yet. <Link to="/workspace">Open the workspace</Link> to request one.</p>}
      {tickets?.map(ticket => (
        <section key={ticket.id} className="opaque-panel report-panel">
          <h2><Link to={`/workspace?ticket=${ticket.id}`}>{ticket.title}</Link></h2>
          {ticket.attempts.length === 0 ? <p>No attempts yet.</p> : (
            <ul className="review-findings">
              {ticket.attempts.map((attempt, index) => (
                <li className="review-criterion" key={attempt.id}>
                  <Link to={`/review/${attempt.id}`}>Attempt {index + 1}</Link>
                  <span>{reviewStatus[attempt.status] ?? attempt.status}</span>
                  <span>{attempt.requirements_score === null
                    ? (attempt.api_score === null ? 'Awaiting score' : `API design ${attempt.api_score}/100`)
                    : `Requirements ${attempt.requirements_score}/100`}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
    </main>
  )
}
