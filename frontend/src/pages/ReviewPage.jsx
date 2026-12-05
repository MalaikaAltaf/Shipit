import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import api from '../api/client'
import SubmitTab from '../components/SubmitTab'

const statusLabels = { pass: 'Pass', fail: 'Needs work', local: 'Verify locally' }
const reviewMessages = {
  queued: 'Static analysis is queued. The contract review is ready below.',
  review_delayed: 'Static analysis is taking longer than expected. Refresh to check again.',
  review_failed: 'Static analysis could not complete. The contract review is still available.',
  api_audit_only: 'Only the API design audit ran for this attempt.',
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
  if (!review) return <p>Ticket-specific grading is available on new attempts.</p>
  const { checks, rubric_version: version } = review.categorized_result
  const priorChecks = previous?.categorized_result.rubric_version === version
    ? previous.categorized_result.checks
    : []
  const priorStatuses = new Map(priorChecks.map(check => [check.id, check.status]))

  return (
    <section className="opaque-panel report-panel">
      <h2>Ticket requirements <span className="report-score">{review.score}/100</span></h2>
      <p>This score covers the submitted API contract. Runtime checks are listed with local verification steps.</p>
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

  if (!submission && !error) return <main className="container report-page"><p role="status">Loading review…</p></main>

  const retry = <button className="btn-secondary" onClick={() => setRefresh(value => value + 1)}>Refresh review</button>
  if (!submission) return <main className="container report-page"><p role="alert">{error}</p>{retry}</main>

  const findReview = (attempt, type) => attempt?.reviews.find(review => review.review_type === type)
  const attemptNumber = submission.attempts.findIndex(attempt => attempt.id === submission.id) + 1
  return (
    <main className="container report-page">
      <header>
        <Link to="/history">← History</Link>
        <h1>{submission.ticket_title}</h1>
        <p>Review of attempt {attemptNumber}</p>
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
      {error && <div role="alert" className="report-actions">{error}{retry}</div>}
      {reviewMessages[submission.status] && (
        <div className="report-actions">
          <p role="status">{reviewMessages[submission.status]}</p>
          {['review_delayed', 'review_failed'].includes(submission.status) && retry}
        </div>
      )}
      <Requirements
        review={findReview(submission, 'ticket_requirements')}
        previous={findReview(submission.previous_attempt, 'ticket_requirements')}
      />
      <div className="review-grid">
        <ReviewSection title="API design" review={findReview(submission, 'api_audit')} />
        <ReviewSection title="Static analysis" review={findReview(submission, 'code_review')} />
      </div>
      <div className="report-actions">
        <button className="btn-primary" aria-expanded={revising} onClick={() => setRevising(value => !value)}>
          {revising ? 'Hide revision form' : 'Revise and resubmit'}
        </button>
        <Link to={`/workspace?ticket=${submission.ticket_id}`}>Open ticket and clarifications</Link>
      </div>
      {revising && (
        <SubmitTab
          ticketId={submission.ticket_id}
          initialCode={submission.code_text}
          initialSpec={JSON.stringify(submission.openapi_spec, null, 2)}
        />
      )}
    </main>
  )
}
