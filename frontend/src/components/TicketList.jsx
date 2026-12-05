import { useEffect, useState } from 'react'
import api from '../api/client'

export default function TicketList({ activeTicketId, onSelectTicket }) {
  const [tickets, setTickets] = useState(null)
  const [loadingFailed, setLoadingFailed] = useState(false)
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)
  const [scenario, setScenario] = useState('products-filter')

  useEffect(() => {
    const controller = new AbortController()
    api.get('/users/me/history', { signal: controller.signal })
      .then(({ data }) => setTickets(data))
      .catch(() => { if (!controller.signal.aborted) setLoadingFailed(true) })
    return () => controller.abort()
  }, [])

  const requestTicket = async event => {
    event.preventDefault()
    setCreating(true)
    setError('')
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

  return (
    <aside className="ticket-sidebar opaque-panel">
      <h2>Tickets</h2>
      <div className="ticket-navigation">
        {!tickets && !loadingFailed && <p role="status">Loading tickets…</p>}
        {loadingFailed && <p role="alert">Could not load saved tickets.</p>}
        {tickets?.map(ticket => (
          <button type="button" className="ticket-link" key={ticket.id}
            aria-current={ticket.id === activeTicketId ? 'true' : undefined}
            onClick={() => onSelectTicket(ticket.id)}>
            {ticket.title}
          </button>
        ))}
      </div>
      <form className="ticket-request" onSubmit={requestTicket}>
        <label htmlFor="scenario">Scenario</label>
        <select id="scenario" value={scenario} onChange={event => setScenario(event.target.value)}>
          <option value="products-filter">Products API filtering</option>
          <option value="registration-timeout">Registration timeout</option>
        </select>
        <button className="btn-primary" disabled={creating || (!tickets && !loadingFailed)}>
          {creating ? 'Requesting…' : 'Request ticket'}
        </button>
        {error && <p role="alert">{error}</p>}
      </form>
    </aside>
  )
}
