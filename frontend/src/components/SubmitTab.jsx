import { useId, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../api/client'

export default function SubmitTab({ ticketId, initialCode = '', initialSpec = '' }) {
  const fieldId = useId()
  const [codeText, setCodeText] = useState(initialCode)
  const [openapiSpec, setOpenapiSpec] = useState(initialSpec)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const handleSubmit = async event => {
    event.preventDefault()
    setError('')
    if (!codeText.trim() || !openapiSpec.trim()) {
      setError('Provide Python code and an OpenAPI specification.')
      return
    }
    
    let parsedSpec
    try {
      parsedSpec = JSON.parse(openapiSpec)
    } catch {
      setError('Enter valid OpenAPI JSON.')
      return
    }
    if (!parsedSpec || typeof parsedSpec !== 'object' || Array.isArray(parsedSpec)) {
      setError('The OpenAPI specification must be a JSON object.')
      return
    }

    setSubmitting(true)
    try {
      const res = await api.post(`/tickets/${ticketId}/submissions`, {
        code_text: codeText,
        openapi_spec: parsedSpec
      })
      // Navigate to review report
      navigate(`/review/${res.data.id}`)
    } catch {
      setError('Could not submit this attempt. Your work is still here.')
      setSubmitting(false)
    }
  }

  return (
    <form className="submit-form" onSubmit={handleSubmit}>
      
      <div style={{ display: 'flex', flexDirection: 'column', flex: 1 }}>
        <label htmlFor={`${fieldId}-code`} className="mono">Code (Python)</label>
        <textarea 
          className="mono opaque-panel"
          id={`${fieldId}-code`}
          maxLength={100000}
          spellCheck={false}
          value={codeText}
          onChange={e => setCodeText(e.target.value)}
          placeholder="Paste your python code here..."
          style={{ flex: 1, width: '100%', padding: '1rem', border: '2px solid var(--ink-solid)', color: 'var(--ink-solid)', resize: 'none' }}
        />
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', height: '200px' }}>
        <label htmlFor={`${fieldId}-spec`} className="mono">OpenAPI spec (JSON)</label>
        <textarea 
          className="mono opaque-panel"
          id={`${fieldId}-spec`}
          spellCheck={false}
          value={openapiSpec}
          onChange={e => setOpenapiSpec(e.target.value)}
          placeholder="{ ... }"
          style={{ flex: 1, width: '100%', padding: '1rem', border: '2px solid var(--ink-solid)', color: 'var(--ink-solid)', resize: 'none' }}
        />
      </div>

      {error && <p role="alert">{error}</p>}
      <div>
        <button 
          className="btn-primary" 
          type="submit"
          disabled={submitting}
          style={{ width: '100%', padding: '1rem', fontSize: '1.1rem' }}
        >
          {submitting ? 'Submitting...' : 'Submit →'}
        </button>
      </div>
    </form>
  )
}
