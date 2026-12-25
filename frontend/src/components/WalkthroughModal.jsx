import { useState } from 'react'
import DevBitmoji from './DevBitmoji'

const TOUR_STEPS = [
  {
    mood: 'walking',
    badge: 'Step 1 of 4 · Pick a Mission',
    title: 'Choose a Backend Track or Generate with AI',
    body: 'Start with any of the 5 curated Junior Backend tracks (API Design, Bugfix & Async, Database, Security, Refactor) — or switch to "Generate AI" in the sidebar to create a brand-new cloud-verified ticket.',
    tip: 'Every AI-generated ticket is pre-tested in a cloud sandbox so you never get a broken prompt.',
  },
  {
    mood: 'thinking',
    badge: 'Step 2 of 4 · Clarify First',
    title: 'Ask the AI Product Manager Before Coding',
    body: 'Real engineering tickets are vague on purpose! Open the Clarify tab and ask about edge cases, validation, status codes, or pagination. ShipIt tracks how many hidden requirements you uncover.',
    tip: 'Stuck on what to ask? Toggle "Need a hint on what to ask?" for spoiler-free nudges.',
  },
  {
    mood: 'coding',
    badge: 'Step 3 of 4 · Code & Dry-Run',
    title: 'Write FastAPI Code & Run Cloud Tests',
    body: 'Your starter app.py is already pre-loaded in the in-browser code editor. Click "Run Public Tests" anytime to test your changes safely in the cloud.',
    tip: 'No local setup and no OpenAPI JSON pasting — ShipIt extracts app.openapi() automatically!',
  },
  {
    mood: 'celebrating',
    badge: 'Step 4 of 4 · Ship & Iterate',
    title: 'Get Senior PR Feedback & Level Up',
    body: 'Submit your code to run hidden pytest acceptance tests, Ruff/Bandit/Radon static analysis, and an AI Senior Engineer PR review with line-by-line fixes. Revise and resubmit until you hit 100/100!',
    tip: 'Track your growth across Behavioral Tests, Discovery, API Design, and Code Quality in History.',
  },
]

export default function WalkthroughModal({ open, onClose }) {
  const [step, setStep] = useState(0)
  if (!open) return null

  const current = TOUR_STEPS[step]
  const isLast = step === TOUR_STEPS.length - 1

  const handleFinish = () => {
    setStep(0)
    onClose()
  }

  return (
    <div className="tour-backdrop" role="dialog" aria-modal="true" aria-labelledby="tour-title">
      <div className="tour-modal opaque-panel">
        <div className="tour-header">
          <span className="track-badge">{current.badge}</span>
          <button type="button" className="btn-secondary" style={{ fontSize: '0.8rem' }} onClick={handleFinish}>
            Skip tour ✕
          </button>
        </div>

        <div className="tour-body">
          <DevBitmoji mood={current.mood} compact caption={`Step ${step + 1}/${TOUR_STEPS.length}`} />
          <h2 id="tour-title" style={{ marginTop: '0.75rem', marginBottom: '0.5rem' }}>{current.title}</h2>
          <p style={{ lineHeight: 1.6 }}>{current.body}</p>
          <div className="hints-box" style={{ marginTop: '0.85rem', marginBottom: 0 }}>
            <strong>Pro tip:</strong> {current.tip}
          </div>
        </div>

        <div className="tour-footer">
          <div className="tour-dots" aria-hidden="true">
            {TOUR_STEPS.map((_, idx) => (
              <span key={idx} className={idx === step ? 'tour-dot active' : 'tour-dot'} />
            ))}
          </div>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            {step > 0 && (
              <button type="button" className="btn-secondary" onClick={() => setStep(s => s - 1)}>
                ← Back
              </button>
            )}
            {isLast ? (
              <button type="button" className="btn-primary" onClick={handleFinish}>
                Start shipping →
              </button>
            ) : (
              <button type="button" className="btn-primary" onClick={() => setStep(s => s + 1)}>
                Next →
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
