import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Editor from '@monaco-editor/react'
import api from '../api/client'

export default function SubmitTab({ ticketId, starterCode = '', initialCode = '' }) {
  const [codeText, setCodeText] = useState(initialCode || starterCode || '')
  const [runningTests, setRunningTests] = useState(false)
  const [dryRunResult, setDryRunResult] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const handleDryRun = async () => {
    if (!codeText.trim() || runningTests) return
    setRunningTests(true)
    setError('')
    setDryRunResult(null)
    try {
      const { data } = await api.post(`/tickets/${ticketId}/dry-run`, { code_text: codeText })
      setDryRunResult(data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not run tests in the cloud sandbox. Try again.')
    } finally {
      setRunningTests(false)
    }
  }

  const handleSubmit = async event => {
    event.preventDefault()
    setError('')
    if (!codeText.trim()) {
      setError('Write or paste your Python FastAPI solution before submitting.')
      return
    }

    setSubmitting(true)
    try {
      const res = await api.post(`/tickets/${ticketId}/submissions`, {
        code_text: codeText,
      })
      navigate(`/review/${res.data.id}`)
    } catch {
      setError('Could not submit this attempt. Your code is still here.')
      setSubmitting(false)
    }
  }

  return (
    <form className="submit-form" onSubmit={handleSubmit}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
        <div>
          <span className="mono" style={{ fontWeight: 700 }}>app.py (Python / FastAPI)</span>
          <span style={{ fontSize: '0.82rem', marginLeft: '0.75rem', opacity: 0.75 }}>
            OpenAPI contract is auto-extracted from your FastAPI app in the cloud sandbox.
          </span>
        </div>
        {starterCode && (
          <button
            type="button"
            className="btn-secondary"
            style={{ fontSize: '0.8rem' }}
            onClick={() => {
              setCodeText(starterCode)
              setDryRunResult(null)
            }}
          >
            Reset starter code
          </button>
        )}
      </div>

      <div className="editor-frame">
        <Editor
          height="380px"
          defaultLanguage="python"
          value={codeText}
          onChange={value => setCodeText(value ?? '')}
          theme="vs-light"
          options={{
            minimap: { enabled: false },
            fontSize: 14,
            fontFamily: "'IBM Plex Mono', monospace",
            scrollBeyondLastLine: false,
            tabSize: 4,
            automaticLayout: true,
          }}
        />
      </div>

      <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
        <button
          type="button"
          className="btn-secondary"
          disabled={runningTests || submitting || !codeText.trim()}
          onClick={handleDryRun}
          style={{ padding: '0.75rem 1.25rem', fontWeight: 700 }}
        >
          {runningTests ? 'Running in cloud sandbox…' : '▶ Run Public Tests'}
        </button>

        <button
          className="btn-primary"
          type="submit"
          disabled={submitting || runningTests || !codeText.trim()}
          style={{ flex: 1, padding: '0.75rem 1.25rem', fontSize: '1rem' }}
        >
          {submitting ? 'Submitting to cloud review…' : 'Submit for Full Senior Review →'}
        </button>
      </div>

      {error && <p role="alert" style={{ color: '#842f2d', fontWeight: 600 }}>{error}</p>}

      {dryRunResult && (
        <div className="dry-run-panel">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <strong>Public Starter Test Results (Cloud Sandbox)</strong>
            <span className="mono" style={{ fontWeight: 700, color: dryRunResult.import_ok && dryRunResult.tests_passed === dryRunResult.tests_total ? '#315e3e' : '#842f2d' }}>
              {dryRunResult.import_ok
                ? `${dryRunResult.tests_passed} / ${dryRunResult.tests_total} passed`
                : 'Import / Syntax Error'}
            </span>
          </div>

          {!dryRunResult.import_ok && dryRunResult.import_error && (
            <pre className="mono error-trace">{dryRunResult.import_error}</pre>
          )}

          {dryRunResult.tests?.length > 0 && (
            <ul className="review-findings">
              {dryRunResult.tests.map((t, idx) => (
                <li key={idx}>
                  <div className="review-criterion">
                    <span className="mono">{t.name}</span>
                    <span className={t.passed ? 'criterion-pass' : 'criterion-fail'}>
                      {t.passed ? `Pass (${t.duration_ms}ms)` : 'Fail'}
                    </span>
                  </div>
                  {t.error && <pre className="mono error-trace">{t.error}</pre>}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </form>
  )
}
