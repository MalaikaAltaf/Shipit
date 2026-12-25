import { useState, useEffect, useRef } from 'react'
import api from '../api/client'

export default function ClarifyTab({
  ticketId,
  hints = [],
  discoveredCount = 0,
  totalConstraints = 0,
  onDiscoveryUpdate,
}) {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [showHints, setShowHints] = useState(false)
  const [error, setError] = useState('')
  const bottomRef = useRef(null)

  useEffect(() => {
    const controller = new AbortController()
    const fetchMessages = async () => {
      try {
        const res = await api.get(`/tickets/${ticketId}/clarifications`, { signal: controller.signal })
        setMessages(res.data)
      } catch {
        if (!controller.signal.aborted) setError('Could not load the clarification thread.')
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }
    fetchMessages()
    return () => controller.abort()
  }, [ticketId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSend = async (e) => {
    e.preventDefault()
    const currentInput = input.trim()
    if (!currentInput || sending) return

    setSending(true)
    setError('')

    try {
      const res = await api.post(`/tickets/${ticketId}/clarifications`, { message: currentInput })
      const pmMsg = res.data
      setMessages(prev => [
        ...prev,
        { id: `question-${pmMsg.id}`, role: 'student', message: currentInput },
        pmMsg,
      ])
      if (typeof pmMsg.discovered_count === 'number' && onDiscoveryUpdate) {
        onDiscoveryUpdate(pmMsg.discovered_count, pmMsg.total_constraints)
      }
      setInput('')
    } catch {
      setError('Could not send your question. Try again.')
    } finally {
      setSending(false)
    }
  }

  if (loading) return <div>Loading clarification thread…</div>

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: '420px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.75rem' }}>
        <span className="mono" style={{ fontSize: '0.85rem', fontWeight: 600 }}>
          {totalConstraints > 0
            ? `Ambiguity Discovery: ${discoveredCount} of ${totalConstraints} hidden requirements uncovered`
            : 'Ask the Product Manager about requirements & edge cases'}
        </span>
        {hints.length > 0 && (
          <button
            type="button"
            className="btn-secondary"
            style={{ fontSize: '0.82rem' }}
            onClick={() => setShowHints(v => !v)}
          >
            {showHints ? 'Hide hints' : 'Need a hint on what to ask?'}
          </button>
        )}
      </div>

      {showHints && hints.length > 0 && (
        <div className="hints-box">
          <strong>Junior tip — areas worth clarifying:</strong>
          <ul>
            {hints.map((hint, idx) => (
              <li key={idx}>{hint}</li>
            ))}
          </ul>
        </div>
      )}

      <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '1rem', paddingBottom: '1rem' }}>
        {messages.length === 0 && (
          <div style={{ color: 'var(--ink-solid)', textAlign: 'center', marginTop: '2rem', fontWeight: 600 }}>
            Ask the PM a clarifying question before writing code.
          </div>
        )}

        {messages.map((msg, i) => {
          const isStudent = msg.role === 'student'
          const isVague = !isStudent && (msg.pm_uncertain || msg.message.includes('not completely sure'))
          const discovered = !isStudent && Array.isArray(msg.newly_discovered) ? msg.newly_discovered : []

          return (
            <div key={msg.id || i} style={{ alignSelf: isStudent ? 'flex-end' : 'flex-start', maxWidth: '82%' }}>
              <div
                style={{
                  background: isStudent ? 'var(--brand-bolt)' : '#fff',
                  color: 'var(--ink-solid)',
                  border: '2px solid var(--ink-solid)',
                  padding: '0.75rem 1rem',
                  borderRadius: '0',
                  boxShadow: '2px 2px 0 var(--ink-solid)',
                  lineHeight: 1.5,
                  fontWeight: 500,
                }}
              >
                {msg.message}
              </div>
              {discovered.length > 0 && (
                <div className="mono" style={{ fontSize: '0.78rem', color: '#315e3e', marginTop: '0.35rem', fontWeight: 700 }}>
                  ✓ Uncovered {discovered.length} hidden requirement{discovered.length > 1 ? 's' : ''}
                </div>
              )}
              {isVague && (
                <div style={{ fontSize: '0.8rem', color: '#6e4a16', marginTop: '0.35rem', fontStyle: 'italic', fontWeight: 600 }}>
                  The PM deferred this technical detail — use your best engineering judgment.
                </div>
              )}
            </div>
          )
        })}
        <div ref={bottomRef} />
      </div>

      {error && <p role="alert" style={{ color: '#842f2d', marginBottom: '0.5rem' }}>{error}</p>}
      <form onSubmit={handleSend} style={{ display: 'flex', gap: '0.5rem', marginTop: 'auto' }}>
        <input
          type="text"
          aria-label="Clarification question"
          maxLength={2000}
          disabled={sending}
          value={input}
          onChange={e => setInput(e.target.value)}
          placeholder="Ask about edge cases, validation, status codes, or scope..."
          style={{
            flex: 1,
            padding: '0.75rem',
            borderRadius: '0',
            border: '2px solid var(--ink-solid)',
            background: '#fff',
            color: 'var(--ink-solid)',
          }}
        />
        <button type="submit" className="btn-primary" disabled={sending || !input.trim()}>
          {sending ? 'Asking PM…' : 'Send'}
        </button>
      </form>
    </div>
  )
}
