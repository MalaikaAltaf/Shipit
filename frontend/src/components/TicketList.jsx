import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../api/client'

const TRACK_LABELS = {
  api_design: 'API Design',
  bugfix_async: 'Bugfix & Async',
  database: 'Database',
  security: 'Security',
  refactor: 'Refactor',
}

const DOMAIN_OPTIONS = [
  { value: 'ecommerce', label: 'E-commerce' },
  { value: 'fintech', label: 'Fintech & Payments' },
  { value: 'saas_auth', label: 'SaaS & Auth' },
  { value: 'webhooks', label: 'Webhooks & Events' },
  { value: 'healthcare', label: 'Healthcare Booking' },
  { value: 'logistics', label: 'Shipping & Logistics' },
]

export default function TicketList({ activeTicketId, onSelectTicket }) {
  const [tickets, setTickets] = useState(null)
  const [scenarios, setScenarios] = useState([])
  const [loadingFailed, setLoadingFailed] = useState(false)
  const [mode, setMode] = useState('curated') // 'curated' | 'generate'
  const [showRecent, setShowRecent] = useState(false)

  // Curated mode state
  const [scenario, setScenario] = useState('products-filter')
  const [creating, setCreating] = useState(false)

  // Dynamic AI generator mode state
  const [domain, setDomain] = useState('fintech')
  const [track, setTrack] = useState('api_design')
  const [difficulty, setDifficulty] = useState('junior')
  const [generating, setGenerating] = useState(false)
  const [verificationNote, setVerificationNote] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      api.get('/users/me/history', { signal: controller.signal }),
      api.get('/scenarios', { signal: controller.signal }),
    ])
      .then(([historyRes, scenariosRes]) => {
        setTickets(historyRes.data)
        setScenarios(scenariosRes.data)
        if (scenariosRes.data.length > 0) {
          setScenario(scenariosRes.data[0].slug)
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setLoadingFailed(true)
      })
    return () => controller.abort()
  }, [])

  const requestTicket = async event => {
    event.preventDefault()
    setCreating(true)
    setError('')
    setVerificationNote('')
    try {
      const { data } = await api.post('/tickets', null, { params: { scenario } })
      setTickets(current => [data, ...(current ?? [])])
      onSelectTicket(data.id)
    } catch {
      setError('Could not request a ticket. Try again.')
    } finally {
      setCreating(false)
    }
  }

  const generateTicket = async event => {
    event.preventDefault()
    setGenerating(true)
    setError('')
    setVerificationNote('')
    try {
      const { data } = await api.post('/scenarios/generate', { domain, track, difficulty })
      const { ticket, verification } = data
      setTickets(current => [ticket, ...(current ?? [])])
      setVerificationNote(
        `Ticket ready! Starter project & ${verification.reference_tests_total} tests verified.`
      )
      onSelectTicket(ticket.id)
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not generate a verified ticket right now. Try again.')
    } finally {
      setGenerating(false)
    }
  }

  const ticketCount = tickets?.length ?? 0

  return (
    <aside className="ticket-sidebar opaque-panel">
      <h2>New Ticket</h2>

      <div className="mode-toggle" role="tablist" aria-label="Ticket source">
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'curated'}
          className={mode === 'curated' ? 'mode-tab active' : 'mode-tab'}
          onClick={() => { setMode('curated'); setError('') }}
        >
          Curated
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'generate'}
          className={mode === 'generate' ? 'mode-tab active' : 'mode-tab'}
          onClick={() => { setMode('generate'); setError('') }}
        >
          Generate AI
        </button>
      </div>

      {mode === 'curated' ? (
        <form className="ticket-request" onSubmit={requestTicket}>
          <label htmlFor="scenario" style={{ fontWeight: 700, fontSize: '0.88rem' }}>Backend Track &amp; Scenario</label>
          <select id="scenario" value={scenario} onChange={event => setScenario(event.target.value)}>
            {scenarios.length > 0 ? (
              scenarios.map(item => (
                <option key={item.id} value={item.slug}>
                  [{TRACK_LABELS[item.track] ?? item.track}] {item.title} ({item.difficulty})
                </option>
              ))
            ) : (
              <>
                <option value="products-filter">[API Design] Products API filtering</option>
                <option value="registration-timeout">[Bugfix &amp; Async] Registration timeout</option>
              </>
            )}
          </select>
          <button className="btn-primary" disabled={creating || (!tickets && !loadingFailed)}>
            {creating ? 'Requesting…' : '+ Request ticket'}
          </button>
          {error && <p role="alert" style={{ color: '#842f2d', fontSize: '0.85rem' }}>{error}</p>}
        </form>
      ) : (
        <form className="ticket-request" onSubmit={generateTicket}>
          <p style={{ fontSize: '0.8rem', lineHeight: 1.4, opacity: 0.8 }}>
            Pick a domain &amp; track to create a custom, pre-tested ticket.
          </p>

          <label htmlFor="gen-domain" style={{ fontWeight: 700, fontSize: '0.84rem' }}>Domain</label>
          <select id="gen-domain" value={domain} onChange={e => setDomain(e.target.value)} disabled={generating}>
            {DOMAIN_OPTIONS.map(opt => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>

          <label htmlFor="gen-track" style={{ fontWeight: 700, fontSize: '0.84rem' }}>Backend Track</label>
          <select id="gen-track" value={track} onChange={e => setTrack(e.target.value)} disabled={generating}>
            {Object.entries(TRACK_LABELS).map(([key, label]) => (
              <option key={key} value={key}>{label}</option>
            ))}
          </select>

          <label htmlFor="gen-difficulty" style={{ fontWeight: 700, fontSize: '0.84rem' }}>Difficulty</label>
          <select id="gen-difficulty" value={difficulty} onChange={e => setDifficulty(e.target.value)} disabled={generating}>
            <option value="junior">Junior</option>
            <option value="mid">Mid-level</option>
          </select>

          <button className="btn-primary" disabled={generating || (!tickets && !loadingFailed)}>
            {generating ? 'Creating your ticket…' : 'Create custom ticket'}
          </button>

          {generating && (
            <p role="status" className="mono" style={{ fontSize: '0.78rem', opacity: 0.8 }}>
              Setting up your workspace &amp; checking starter tests…
            </p>
          )}
          {verificationNote && (
            <p className="mono" style={{ fontSize: '0.78rem', color: '#315e3e', fontWeight: 700 }}>
              ✓ {verificationNote}
            </p>
          )}
          {error && <p role="alert" style={{ color: '#842f2d', fontSize: '0.85rem' }}>{error}</p>}
        </form>
      )}

      {/* Collapsible Recent Tickets Drawer (keeps sidebar clean!) */}
      <div className="recent-tickets-section">
        <button
          type="button"
          className="recent-tickets-toggle"
          aria-expanded={showRecent}
          onClick={() => setShowRecent(v => !v)}
        >
          <span>Recent Tickets ({ticketCount})</span>
          <span className="mono">{showRecent ? '▴' : '▾'}</span>
        </button>

        {showRecent && (
          <div className="ticket-navigation">
            {!tickets && !loadingFailed && <p role="status">Loading…</p>}
            {loadingFailed && <p role="alert">Could not load saved tickets.</p>}
            {tickets?.length === 0 && (
              <p style={{ fontSize: '0.85rem', opacity: 0.75 }}>No tickets yet.</p>
            )}
            {tickets?.slice(0, 5).map(ticket => (
              <button
                type="button"
                className="ticket-link ticket-link-compact"
                key={ticket.id}
                title={ticket.title}
                aria-current={ticket.id === activeTicketId ? 'true' : undefined}
                onClick={() => onSelectTicket(ticket.id)}
              >
                {ticket.title}
              </button>
            ))}
            {ticketCount > 5 && (
              <Link to="/history" className="ticket-link-all mono">
                View all {ticketCount} in History →
              </Link>
            )}
          </div>
        )}
      </div>
    </aside>
  )
}
