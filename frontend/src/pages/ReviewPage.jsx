import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import api from '../api/client'
import SubmitTab from '../components/SubmitTab'
import DevBitmoji from '../components/DevBitmoji'

const statusLabels = { pass: 'Pass', fail: 'Needs work', local: 'Verify locally', missed: 'Missed' }
const stageLabels = {
  queued: 'Queued for cloud sandbox review…',
  sandbox_running: 'Running acceptance tests & checking your API contract…',
  analyzing: 'Auditing API contract & static code quality…',
  ai_reviewing: 'Senior Engineer AI is writing PR feedback…',
  review_delayed: 'Cloud review is taking longer than expected. You can retry below.',
  review_failed: 'Cloud review could not complete. Click Retry review to run it again.',
}

function BehavioralTestsSection({ review }) {
  if (!review) return null
  const { import_ok: importOk, import_error: importError, passed, total, tests = [] } = review.categorized_result
  return (
    <section className="opaque-panel report-panel">
      <h2>
        Behavioral acceptance tests <span className="report-score">{review.score}/100</span>
      </h2>
      <p>
        Executed in isolated cloud sandbox ({passed}/{total} acceptance tests passed).
      </p>
      {!importOk && importError && (
        <pre className="mono error-trace" style={{ marginTop: '0.75rem' }}>{importError}</pre>
      )}
      {tests.length > 0 && (
        <ul className="review-findings">
          {tests.map((test, idx) => (
            <li key={idx}>
              <div className="review-criterion">
                <strong className="mono">{test.name}</strong>
                <span className={test.passed ? 'criterion-pass' : 'criterion-fail'}>
                  {test.passed ? `Pass (${test.duration_ms}ms)` : 'Needs work'}
                </span>
              </div>
              {test.error && <pre className="mono error-trace">{test.error}</pre>}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function AmbiguityDiscoverySection({ review }) {
  if (!review) return null
  const { discovered, total, question_count: questionCount, items = [] } = review.categorized_result
  if (!total) return null
  return (
    <section className="opaque-panel report-panel">
      <h2>
        Requirements discovery <span className="report-score">{review.score}/100</span>
      </h2>
      <p>
        You uncovered <strong>{discovered} of {total}</strong> hidden constraints in {questionCount} PM question{questionCount === 1 ? '' : 's'}.
      </p>
      <ul className="review-findings">
        {items.map(item => (
          <li key={item.id}>
            <div className="review-criterion">
              <strong>{item.label}</strong>
              <span className={item.status === 'pass' ? 'criterion-pass' : 'criterion-fail'}>
                {item.status === 'pass' ? 'Uncovered' : 'Missed'}
              </span>
            </div>
            <p style={{ fontSize: '0.92rem' }}>{item.detail}</p>
          </li>
        ))}
      </ul>
    </section>
  )
}

function SeniorCodeReviewSection({ review }) {
  if (!review) return null
  const feedback = review.categorized_result.feedback ?? []
  const senior = review.categorized_result.senior_review

  return (
    <section className="opaque-panel report-panel">
      <h2>
        Code quality &amp; Senior PR review <span className="report-score">{review.score}/100</span>
      </h2>

      {senior && (
        <div className="senior-review-block">
          <p style={{ fontWeight: 600, marginBottom: '0.75rem' }}>{senior.summary}</p>
          {senior.comments?.length > 0 && (
            <ul className="review-findings">
              {senior.comments.map((comment, idx) => (
                <li key={idx}>
                  <div className="review-criterion">
                    <strong>
                      {comment.title}
                      {comment.line ? <span className="mono"> · line {comment.line}</span> : ''}
                    </strong>
                    <span className={`severity-badge severity-${comment.severity}`}>
                      {comment.severity}
                    </span>
                  </div>
                  <p style={{ marginTop: '0.25rem' }}>{comment.explanation}</p>
                  {comment.suggestion && (
                    <p style={{ marginTop: '0.25rem', fontSize: '0.9rem', color: '#315e3e', fontWeight: 600 }}>
                      Fix: {comment.suggestion}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div style={{ marginTop: senior ? '1rem' : 0 }}>
        <strong style={{ fontSize: '0.9rem' }}>Static analysis (Ruff · Bandit · Radon)</strong>
        {feedback.length ? (
          <ul className="review-findings">
            {feedback.map(({ category, issue, line }, index) => (
              <li key={index}>
                <strong>{category}{line ? ` · line ${line}` : ''}</strong>
                <p>{issue}</p>
              </li>
            ))}
          </ul>
        ) : (
          <p style={{ marginTop: '0.35rem' }}>No static analysis issues found.</p>
        )}
      </div>
    </section>
  )
}

function ReviewSection({ title, review }) {
  if (!review) return null
  const feedback = review.categorized_result.feedback ?? []
  return (
    <section className="opaque-panel report-panel">
      <h2>{title} <span className="report-score">{review.score}/100</span></h2>
      {feedback.length ? (
        <ul className="review-findings">
          {feedback.map(({ category, issue, line }, index) => (
            <li key={index}><strong>{category}{line ? ` · line ${line}` : ''}</strong><p>{issue}</p></li>
          ))}
        </ul>
      ) : <p>No findings from the completed checks.</p>}
    </section>
  )
}

function Requirements({ review, previous }) {
  if (!review) return null
  const { checks, rubric_version: version } = review.categorized_result
  const priorChecks = previous?.categorized_result.rubric_version === version
    ? previous.categorized_result.checks
    : []
  const priorStatuses = new Map(priorChecks.map(check => [check.id, check.status]))

  return (
    <section className="opaque-panel report-panel">
      <h2>API contract rubric <span className="report-score">{review.score}/100</span></h2>
      <p>Checked automatically against the OpenAPI schema extracted from your running FastAPI app.</p>
      <ul className="review-findings">
        {checks.map(check => {
          const before = priorStatuses.get(check.id)
          return (
            <li key={check.id}>
              <div className="review-criterion">
                <strong>{check.label}</strong>
                <span className={`criterion-${check.status}`}>
                  {before && before !== check.status && `${statusLabels[before]} → `}
                  {statusLabels[check.status]}
                </span>
              </div>
              <p>{check.evidence}</p>
              {check.next_step && <p>{check.next_step}</p>}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

export default function ReviewPage() {
  const { submissionId } = useParams()
  return <SubmissionReport key={submissionId} submissionId={submissionId} />
}

function SubmissionReport({ submissionId }) {
  const [submission, setSubmission] = useState(null)
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)
  const [retrying, setRetrying] = useState(false)
  const [revising, setRevising] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    let timeout
    const fetchSubmission = async () => {
      try {
        const { data } = await api.get(`/tickets/submissions/${submissionId}`, { signal: controller.signal })
        if (controller.signal.aborted) return
        setSubmission(data)
        setError('')
        if (data.status === 'queued') timeout = setTimeout(fetchSubmission, 2000)
      } catch (err) {
        if (controller.signal.aborted) return
        setError(err.response?.status === 404 ? 'This submission could not be found.' : 'Could not load the review.')
      }
    }
    fetchSubmission()
    return () => {
      controller.abort()
      clearTimeout(timeout)
    }
  }, [submissionId, refresh])

  const handleRetryReview = async () => {
    setRetrying(true)
    setError('')
    try {
      await api.post(`/tickets/submissions/${submissionId}/retry`)
      setRefresh(v => v + 1)
    } catch {
      setError('Could not restart the cloud review. Try again.')
    } finally {
      setRetrying(false)
    }
  }

  if (!submission && !error) return <main className="container report-page"><p role="status">Loading review…</p></main>
  if (!submission) {
    return (
      <main className="container report-page">
        <p role="alert">{error}</p>
        <button className="btn-secondary" onClick={() => setRefresh(v => v + 1)}>Refresh review</button>
      </main>
    )
  }

  const findReview = (attempt, type) => attempt?.reviews.find(review => review.review_type === type)
  const attemptNumber = submission.attempts.findIndex(attempt => attempt.id === submission.id) + 1
  const statusBanner = stageLabels[submission.pipeline_stage] || stageLabels[submission.status]
  const behavioralScore = findReview(submission, 'behavioral_tests')?.score
  const reviewMood =
    submission.status !== 'reviewed'
      ? 'coding'
      : typeof behavioralScore === 'number' && behavioralScore >= 80
        ? 'celebrating'
        : 'encouraging'
  const reviewCaption =
    submission.status !== 'reviewed'
      ? 'Running cloud checks…'
      : typeof behavioralScore === 'number' && behavioralScore >= 80
        ? 'Nice work — LGTM!'
        : 'Check the PR notes & retry!'

  return (
    <main className="container report-page">
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <Link to="/history">← History</Link>
          <h1>{submission.ticket_title}</h1>
          <p>Review of attempt {attemptNumber}</p>
        </div>
        <DevBitmoji compact mood={reviewMood} caption={reviewCaption} />
      </header>

      {submission.attempts.length > 1 && (
        <nav aria-label="Attempts" className="report-actions">
          {submission.attempts.map((attempt, index) => (
            <Link key={attempt.id} to={`/review/${attempt.id}`} aria-current={attempt.id === submission.id ? 'page' : undefined}>
              Attempt {index + 1}
            </Link>
          ))}
        </nav>
      )}

      {error && <div role="alert" className="report-actions">{error}</div>}

      {submission.status !== 'reviewed' && statusBanner && (
        <div className="opaque-panel report-panel report-actions" style={{ justifyContent: 'space-between' }}>
          <p role="status" style={{ fontWeight: 600 }}>{statusBanner}</p>
          {['review_delayed', 'review_failed'].includes(submission.status) && (
            <button className="btn-primary" disabled={retrying} onClick={handleRetryReview}>
              {retrying ? 'Retrying…' : 'Retry cloud review'}
            </button>
          )}
        </div>
      )}

      <BehavioralTestsSection review={findReview(submission, 'behavioral_tests')} />
      <SeniorCodeReviewSection review={findReview(submission, 'code_review')} />

      <div className="review-grid">
        <AmbiguityDiscoverySection review={findReview(submission, 'ambiguity_discovery')} />
        <ReviewSection title="API design audit" review={findReview(submission, 'api_audit')} />
      </div>

      <Requirements
        review={findReview(submission, 'ticket_requirements')}
        previous={findReview(submission.previous_attempt, 'ticket_requirements')}
      />

      <div className="report-actions">
        <button className="btn-primary" aria-expanded={revising} onClick={() => setRevising(value => !value)}>
          {revising ? 'Hide code editor' : 'Revise and resubmit'}
        </button>
        <Link to={`/workspace?ticket=${submission.ticket_id}`}>Open ticket and clarifications</Link>
      </div>

      {revising && (
        <SubmitTab
          ticketId={submission.ticket_id}
          initialCode={submission.code_text}
        />
      )}
    </main>
  )
}
