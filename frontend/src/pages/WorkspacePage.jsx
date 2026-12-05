import { useState, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import api from '../api/client'
import TicketList from '../components/TicketList'
import ClarifyTab from '../components/ClarifyTab'
import SubmitTab from '../components/SubmitTab'

export default function WorkspacePage() {
  const [params, setParams] = useSearchParams()
  const activeTicketId = params.get('ticket')
  const [result, setResult] = useState(null)
  const [activeTab, setActiveTab] = useState('description') // description, clarify, submit
  const activeResult = result?.id === activeTicketId ? result : null
  const activeTicket = activeResult?.ticket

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

  const selectTicket = id => {
    setActiveTab('description')
    setParams({ ticket: id })
  }

  return (
    <div className="workspace-layout container" style={{ padding: '2rem 1rem', gap: '2rem' }}>
      
      {/* Left rail: Opaque list */}
      <TicketList activeTicketId={activeTicketId} onSelectTicket={selectTicket} />

      {/* Right pane: Brutalist panel */}
      <div className="glass-panel" style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        
        {activeTicket ? (
          <>
            <div style={{ padding: '1.5rem 1.5rem 0', borderBottom: '2px solid var(--ink-solid)' }}>
              <div className="mono" style={{ color: 'var(--ink-solid)', fontSize: '0.9rem', marginBottom: '0.5rem', fontWeight: 600 }}>#{activeTicket.id.substring(0,8)} — {activeTicket.difficulty}</div>
              <h2 style={{ marginBottom: '1.5rem' }}>{activeTicket.title}</h2>
              
              <div style={{ display: 'flex', gap: '1.5rem' }}>
                <button 
                  style={{ paddingBottom: '0.75rem', borderBottom: activeTab === 'description' ? '4px solid var(--brand-bolt)' : '4px solid transparent', color: 'var(--ink-solid)', fontWeight: 700 }}
                  onClick={() => setActiveTab('description')}
                >Description</button>
                <button 
                  style={{ paddingBottom: '0.75rem', borderBottom: activeTab === 'clarify' ? '4px solid var(--brand-bolt)' : '4px solid transparent', color: 'var(--ink-solid)', fontWeight: 700 }}
                  onClick={() => setActiveTab('clarify')}
                >Clarify</button>
                <button 
                  style={{ paddingBottom: '0.75rem', borderBottom: activeTab === 'submit' ? '4px solid var(--brand-bolt)' : '4px solid transparent', color: 'var(--ink-solid)', fontWeight: 700 }}
                  onClick={() => setActiveTab('submit')}
                >Submit</button>
              </div>
            </div>

            <div style={{ flex: 1, overflowY: 'auto', padding: '1.5rem' }}>
              {activeTab === 'description' && (
                <div style={{ lineHeight: 1.6 }}>
                  <p>{activeTicket.description}</p>
                  {activeTicket.title === 'Add filtering to the Products API' && (
                    <div className="starter-resources">
                      <h3>Starter project</h3>
                      <p>Download these files into one directory. Use the local tests to verify behavior and submit your updated Python file and OpenAPI JSON.</p>
                      <ul>
                        <li><a href="/starters/products-api/app.py" download>Starter API</a></li>
                        <li><a href="/starters/products-api/acceptance_checks.py" download>Acceptance tests</a></li>
                        <li><a href="/starters/products-api/README.md" download>Setup instructions</a></li>
                      </ul>
                    </div>
                  )}
                </div>
              )}
              {activeTab === 'clarify' && <ClarifyTab key={activeTicket.id} ticketId={activeTicket.id} />}
              {activeTab === 'submit' && <SubmitTab key={activeTicket.id} ticketId={activeTicket.id} />}
            </div>
          </>
        ) : (
          <div style={{ padding: '1.5rem' }}>
            {activeResult?.error ? <p role="alert">Could not open this ticket.</p>
              : activeTicketId ? <p role="status">Loading ticket…</p>
              : <p>Select or request a ticket to begin.</p>}
          </div>
        )}
      </div>

    </div>
  )
}
