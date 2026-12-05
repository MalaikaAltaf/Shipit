import { useState, useEffect, useRef } from 'react'
import api from '../api/client'

export default function ClarifyTab({ ticketId }) {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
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
      setMessages(prev => [...prev, { id: `question-${res.data.id}`, role: 'student', message: currentInput }, res.data])
      setInput('')
    } catch {
      setError('Could not send your question. Try again.')
    } finally {
      setSending(false)
    }
  }

  if (loading) return <div>Loading...</div>

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '1rem', paddingBottom: '1rem' }}>
        {messages.length === 0 && (
          <div style={{ color: 'var(--ink-solid)', textAlign: 'center', marginTop: '2rem', fontWeight: 600 }}>
            Ask the PM engine a clarifying question.
          </div>
        )}
        
        {messages.map((msg, i) => {
          const isStudent = msg.role === 'student'
          const isVague = !isStudent && msg.message.includes('not sure')

          return (
            <div key={msg.id || i} style={{ alignSelf: isStudent ? 'flex-end' : 'flex-start', maxWidth: '80%' }}>
              <div style={{ 
                background: isStudent ? 'var(--brand-bolt)' : '#fff',
                color: 'var(--ink-solid)',
                border: '2px solid var(--ink-solid)',
                padding: '0.75rem 1rem',
                borderRadius: '0',
                boxShadow: '2px 2px 0 var(--ink-solid)',
                lineHeight: 1.5,
                fontWeight: 500
              }}>
                {msg.message}
              </div>
              {isVague && (
                <div style={{ fontSize: '0.8rem', color: 'var(--status-pending)', marginTop: '0.5rem', fontStyle: 'italic', fontWeight: 600 }}>
                  The PM isn't sure — use your judgment
                </div>
              )}
            </div>
          )
        })}
        <div ref={bottomRef} />
      </div>

      {error && <p role="alert">{error}</p>}
      <form onSubmit={handleSend} style={{ display: 'flex', gap: '0.5rem', marginTop: 'auto' }}>
        <input 
          type="text" 
          aria-label="Clarification question"
          maxLength={2000}
          disabled={sending}
          value={input}
          onChange={e => setInput(e.target.value)}
          placeholder="Ask a question..."
          style={{ flex: 1, padding: '0.75rem', borderRadius: '0', border: '2px solid var(--ink-solid)', background: '#fff', color: 'var(--ink-solid)' }}
        />
        <button type="submit" className="btn-primary" disabled={sending || !input.trim()}>{sending ? 'Sending…' : 'Send'}</button>
      </form>
    </div>
  )
}
