import { useEffect, useState } from 'react'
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

  return (
    <aside className="ticket-sidebar opaque-panel">
      <h2>Tickets</h2>
      <div className="ticket-navigation">
        {!tickets && !loadingFailed && <p role="status">Loading tickets…</p>}
        {loadingFailed && <p role="alert">Could not load saved tickets.</p>}
        {tickets?.length === 0 && (
          <p style={{ fontSize: '0.9rem', color: '#555' }}>No tickets yet. Pick a track or generate one below.</p>
        )}
        {tickets?.map(ticket => (
          <button
            type="button"
            className="ticket-link"
            key={ticket.id}
            aria-current={ticket.id === activeTicketId ? 'true' : undefined}
            onClick={() => onSelectTicket(ticket.id)}
          >
            <div>{ticket.title}</div>
            <div className="mono" style={{ fontSize: '0.75rem', opacity: 0.75, marginTop: '0.2rem' }}>
              {TRACK_LABELS[ticket.track] ?? ticket.track} · {ticket.difficulty}
            </div>
          </button>
        ))}
      </div>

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
          <label htmlFor="scenario" style={{ fontWeight: 700, fontSize: '0.9rem' }}>Backend Track &amp; Scenario</label>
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
          <p style={{ fontSize: '0.82rem', lineHeight: 1.45, opacity: 0.85 }}>
            Create a brand-new custom ticket for your chosen domain. Every ticket is automatically tested so you always get a clean, solvable challenge.
          </p>

          <label htmlFor="gen-domain" style={{ fontWeight: 700, fontSize: '0.85rem' }}>Domain</label>
          <select id="gen-domain" value={domain} onChange={e => setDomain(e.target.value)} disabled={generating}>
            {DOMAIN_OPTIONS.map(opt => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>

          <label htmlFor="gen-track" style={{ fontWeight: 700, fontSize: '0.85rem' }}>Backend Track</label>
          <select id="gen-track" value={track} onChange={e => setTrack(e.target.value)} disabled={generating}>
            {Object.entries(TRACK_LABELS).map(([key, label]) => (
              <option key={key} value={key}>{label}</option>
            ))}
          </select>

          <label htmlFor="gen-difficulty" style={{ fontWeight: 700, fontSize: '0.85rem' }}>Difficulty</label>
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
    </aside>
  )
}
