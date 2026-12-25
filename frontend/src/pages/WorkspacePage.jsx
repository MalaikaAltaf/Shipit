import { useState, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import api from '../api/client'
import TicketList from '../components/TicketList'
import ClarifyTab from '../components/ClarifyTab'
import SubmitTab from '../components/SubmitTab'
import DevBitmoji from '../components/DevBitmoji'
import WalkthroughModal from '../components/WalkthroughModal'

const TRACK_LABELS = {
  api_design: 'API Design',
  bugfix_async: 'Bugfix & Async',
  database: 'Database',
  security: 'Security',
  refactor: 'Refactor',
}

const QUICK_TRACKS = [
  { slug: 'products-filter', track: 'API Design', title: 'Products API Filtering', blurb: 'Query params, inclusive bounds & pagination', color: '#E5DFED' },
  { slug: 'registration-timeout', track: 'Bugfix & Async', title: 'Registration Timeout', blurb: 'Offload slow email to BackgroundTasks', color: '#F5E6C4' },
  { slug: 'orders-db-integrity', track: 'Database', title: 'Duplicate Order Integrity', blurb: 'SQLite unique constraints & 409 handling', color: '#DCEBD9' },
  { slug: 'notes-idor-security', track: 'Security', title: 'Fix Notes IDOR Leak', blurb: 'Enforce ownership & 401/403 checks', color: '#F2D6D4' },
  { slug: 'checkout-discount-refactor', track: 'Refactor', title: 'Checkout Quote Cleanup', blurb: 'Fix promo math & input validation', color: '#DCE6F2' },
]

const DEV_TIPS = [
  'Always ask the PM about boundary values & invalid inputs!',
  'Run Public Tests before submitting to catch syntax bugs early.',
  'Read Senior PR blockers first — they point straight to failing behavior.',
  'Try "Generate AI" for a fresh custom backend challenge!',
]

const TOUR_STORAGE_KEY = 'shipit_tour_seen_v4'

export default function WorkspacePage() {
  const [params, setParams] = useSearchParams()
  const activeTicketId = params.get('ticket')
  const [result, setResult] = useState(null)
  const [activeTab, setActiveTab] = useState('description')
  const [quickStarting, setQuickStarting] = useState('')
  const [listRefreshKey, setListRefreshKey] = useState(0)
  const [tipIndex, setTipIndex] = useState(0)
  const [tourOpen, setTourOpen] = useState(() => !localStorage.getItem(TOUR_STORAGE_KEY))

  const activeResult = result?.id === activeTicketId ? result : null
  const activeTicket = activeResult?.ticket

  useEffect(() => {
    const timer = setInterval(() => {
      setTipIndex(i => (i + 1) % DEV_TIPS.length)
    }, 6500)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    if (!activeTicketId) return
    const controller = new AbortController()
    api.get(`/tickets/${activeTicketId}`, { signal: controller.signal })
      .then(({ data }) => setResult({ id: activeTicketId, ticket: data }))
      .catch(() => {
        if (!controller.signal.aborted) setResult({ id: activeTicketId, error: true })
      })
    return () => controller.abort()
  }, [activeTicketId])

  const closeTour = () => {
    localStorage.setItem(TOUR_STORAGE_KEY, '1')
    setTourOpen(false)
  }

  const selectTicket = id => {
    setActiveTab('description')
    setParams({ ticket: id })
  }

  const startQuickTrack = async slug => {
    if (quickStarting) return
    setQuickStarting(slug)
    try {
      const { data } = await api.post('/tickets', null, { params: { scenario: slug } })
      setListRefreshKey(k => k + 1)
      selectTicket(data.id)
    } finally {
      setQuickStarting('')
    }
  }

  const quickGenerateAI = async () => {
    if (quickStarting) return
    setQuickStarting('__ai__')
    try {
      const { data } = await api.post('/scenarios/generate', {
        domain: 'fintech',
        track: 'api_design',
        difficulty: 'junior',
      })
      setListRefreshKey(k => k + 1)
      selectTicket(data.ticket.id)
    } finally {
      setQuickStarting('')
    }
  }

  const handleDiscoveryUpdate = (discoveredCount, totalConstraints) => {
    setResult(prev => {
      if (!prev?.ticket) return prev
      return {
        ...prev,
        ticket: {
          ...prev.ticket,
          discovered_count: discoveredCount,
          total_constraints: totalConstraints ?? prev.ticket.total_constraints,
        },
      }
    })
  }

  const companionMood = activeTab === 'clarify' ? 'thinking' : activeTab === 'submit' ? 'coding' : 'walking'
  const companionCaption =
    activeTab === 'clarify'
      ? 'Ask about edge cases!'
      : activeTab === 'submit'
        ? 'Run tests before submitting'
        : 'Read carefully first'

  return (
    <div className="workspace-layout container" style={{ padding: '2rem 1rem', gap: '2rem' }}>
      <WalkthroughModal open={tourOpen} onClose={closeTour} />

      {/* Left Rail: Ticket Selector + Shippy Mascot Companion & Quick Tour */}
      <div className="workspace-left-rail">
        <TicketList key={listRefreshKey} activeTicketId={activeTicketId} onSelectTicket={selectTicket} />

        <section className="opaque-panel companion-card" aria-label="Junior Dev Guide">
          <div className="companion-card-header">
            <span className="mono" style={{ fontSize: '0.78rem', fontWeight: 700 }}>SHIPPY · DEV BUDDY</span>
            <button
              type="button"
              className="btn-secondary"
              style={{ fontSize: '0.75rem', padding: '0.2rem 0.5rem' }}
              onClick={() => setTourOpen(true)}
            >
              30s Tour
            </button>
          </div>
          <DevBitmoji mood={activeTicket ? companionMood : 'walking'} caption={DEV_TIPS[tipIndex]} />
        </section>
      </div>

      {/* Right Main Workspace */}
      <div className="glass-panel" style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        {activeTicket ? (
          <>
            <div style={{ padding: '1.25rem 1.5rem 0', borderBottom: '2px solid var(--ink-solid)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '1rem', flexWrap: 'wrap' }}>
                <div style={{ minWidth: 0 }}>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center', marginBottom: '0.5rem' }}>
                    <span className="mono" style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                      #{activeTicket.id.substring(0, 8)}
                    </span>
                    <span className="track-badge">{TRACK_LABELS[activeTicket.track] ?? activeTicket.track}</span>
                    <span className="track-badge track-badge-muted">{activeTicket.difficulty}</span>
                    {activeTicket.total_constraints > 0 && (
                      <span className="track-badge track-badge-discovery">
                        Requirements uncovered: {activeTicket.discovered_count}/{activeTicket.total_constraints}
                      </span>
                    )}
                  </div>
                  <h2 style={{ marginBottom: '0.9rem' }}>{activeTicket.title}</h2>
                </div>
                <DevBitmoji compact mood={companionMood} caption={companionCaption} />
              </div>

              <div className="guided-steps" aria-label="Recommended workflow">
                <button type="button" className={activeTab === 'description' ? 'step-pill active' : 'step-pill'} onClick={() => setActiveTab('description')}>
                  1. Read ticket
                </button>
                <span className="step-arrow">→</span>
                <button type="button" className={activeTab === 'clarify' ? 'step-pill active' : 'step-pill'} onClick={() => setActiveTab('clarify')}>
                  2. Clarify with PM
                </button>
                <span className="step-arrow">→</span>
                <button type="button" className={activeTab === 'submit' ? 'step-pill active' : 'step-pill'} onClick={() => setActiveTab('submit')}>
                  3. Code, Test &amp; Submit
                </button>
              </div>
            </div>

            <div style={{ flex: 1, overflowY: 'auto', padding: '1.5rem' }}>
              {activeTab === 'description' && (
                <div style={{ lineHeight: 1.65, maxWidth: '72ch' }}>
                  <p style={{ fontSize: '1.05rem', marginBottom: '1.5rem' }}>{activeTicket.description}</p>

                  <div className="info-callout">
                    <h3 style={{ marginBottom: '0.4rem' }}>How to approach this ticket</h3>
                    <ol style={{ paddingLeft: '1.25rem', display: 'grid', gap: '0.35rem' }}>
                      <li>This ticket is intentionally brief — jump to <strong>Clarify with PM</strong> to uncover hidden edge cases and requirements before coding.</li>
                      <li>Open <strong>Code, Test &amp; Submit</strong> where your starter FastAPI project is already pre-loaded in the editor.</li>
                      <li>Click <strong>Run Public Tests</strong> anytime to verify your changes in our cloud sandbox, then submit for a full Senior Engineer review.</li>
                    </ol>
                    <div style={{ marginTop: '1rem', display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                      <button type="button" className="btn-primary" onClick={() => setActiveTab('clarify')}>
                        Start clarifying with PM →
                      </button>
                      <button type="button" className="btn-secondary" onClick={() => setActiveTab('submit')}>
                        Open Code Editor
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === 'clarify' && (
                <ClarifyTab
                  key={activeTicket.id}
                  ticketId={activeTicket.id}
                  hints={activeTicket.clarification_hints}
                  discoveredCount={activeTicket.discovered_count}
                  totalConstraints={activeTicket.total_constraints}
                  onDiscoveryUpdate={handleDiscoveryUpdate}
                />
              )}

              {activeTab === 'submit' && (
                <SubmitTab
                  key={activeTicket.id}
                  ticketId={activeTicket.id}
                  starterCode={activeTicket.starter_code || ''}
                />
              )}
            </div>
          </>
        ) : (
          <div style={{ padding: '1.75rem', display: 'grid', gap: '1.5rem' }}>
            {activeResult?.error ? (
              <p role="alert">Could not open this ticket.</p>
            ) : activeTicketId ? (
              <p role="status">Loading ticket…</p>
            ) : (
              <>
                <div className="welcome-hero-compact">
                  <div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center', marginBottom: '0.5rem' }}>
                      <span className="track-badge">Junior Backend Simulator</span>
                      <button type="button" className="btn-secondary" style={{ fontSize: '0.78rem', padding: '0.2rem 0.6rem' }} onClick={() => setTourOpen(true)}>
                        ▶ Quick 30s Walkthrough
                      </button>
                    </div>
                    <h2 style={{ fontSize: '1.75rem', marginBottom: '0.4rem' }}>Welcome to ShipIt</h2>
                    <p style={{ lineHeight: 1.55, maxWidth: '62ch' }}>
                      Practice the real junior backend loop: clarify vague tickets with an AI PM, write FastAPI code in-browser,
                      and get real cloud-sandbox `pytest` + Senior PR reviews.
                    </p>
                  </div>
                  <div className="welcome-steps-strip">
                    <div className="mini-step"><strong>1. Clarify</strong><span>Uncover hidden specs</span></div>
                    <div className="mini-step"><strong>2. Code &amp; Test</strong><span>In-browser editor + tests</span></div>
                    <div className="mini-step"><strong>3. Ship</strong><span>AI Senior PR review</span></div>
                  </div>
                </div>

                <div>
                  <h3 style={{ marginBottom: '0.75rem', fontSize: '1.05rem' }}>Quick-Start Backend Tracks</h3>
                  <div className="quick-tracks-grid">
                    {QUICK_TRACKS.map(item => (
                      <button
                        key={item.slug}
                        type="button"
                        className="quick-track-card"
                        style={{ background: item.color }}
                        disabled={Boolean(quickStarting)}
                        onClick={() => startQuickTrack(item.slug)}
                      >
                        <span className="mono quick-track-tag">{item.track}</span>
                        <strong>{item.title}</strong>
                        <span className="quick-track-blurb">{item.blurb}</span>
                        <span className="mono quick-track-cta">
                          {quickStarting === item.slug ? 'Opening…' : 'Start ticket →'}
                        </span>
                      </button>
                    ))}

                    <button
                      type="button"
                      className="quick-track-card quick-track-ai"
                      disabled={Boolean(quickStarting)}
                      onClick={quickGenerateAI}
                    >
                      <span className="mono quick-track-tag">CUSTOM AI CHALLENGE</span>
                      <strong>Generate Custom Ticket</strong>
                      <span className="quick-track-blurb">Create a brand-new Fintech backend ticket with pre-tested starter code</span>
                      <span className="mono quick-track-cta">
                        {quickStarting === '__ai__' ? 'Setting up ticket…' : 'Create now →'}
                      </span>
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
