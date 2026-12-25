import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../api/client'
import DevBitmoji from '../components/DevBitmoji'
import { ROADMAP_STAGES } from '../data/backendRoadmap'

const STORAGE_KEY = 'shipit_roadmap_checked_v1'

export default function RoadmapPage() {
  const navigate = useNavigate()
  const [checked, setChecked] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}')
    } catch {
      return {}
    }
  })
  // Selected node: { type: 'stage', stage } or { type: 'topic', stage, topic }
  const [selected, setSelected] = useState(null)
  const [bestScoresByTitle, setBestScoresByTitle] = useState({})
  const [launchingStage, setLaunchingStage] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    api.get('/users/me/history', { signal: controller.signal })
      .then(({ data }) => {
        const scores = {}
        for (const ticket of data ?? []) {
          const attempts = ticket.attempts ?? []
          const best = attempts.reduce((max, attempt) => {
            const val = attempt.behavioral_score ?? attempt.requirements_score
            return typeof val === 'number' && val > max ? val : max
          }, -1)
          if (best >= 0) {
            scores[ticket.title] = Math.max(scores[ticket.title] ?? -1, best)
          }
        }
        setBestScoresByTitle(scores)
      })
      .catch(() => {})
    return () => controller.abort()
  }, [])

  const toggleTopic = topicId => {
    setChecked(prev => {
      const next = { ...prev, [topicId]: !prev[topicId] }
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
      return next
    })
  }

  const handlePractice = async stage => {
    if (launchingStage) return
    setLaunchingStage(stage.id)
    setError('')
    try {
      if (stage.practice.type === 'curated') {
        const { data } = await api.post('/tickets', null, { params: { scenario: stage.practice.slug } })
        navigate(`/workspace?ticket=${data.id}`)
      } else {
        const { data } = await api.post('/scenarios/generate', {
          domain: stage.practice.domain,
          track: stage.practice.track,
          difficulty: stage.practice.difficulty,
        })
        navigate(`/workspace?ticket=${data.ticket.id}`)
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not launch practice ticket right now. Try again.')
      setLaunchingStage('')
    }
  }

  const allTopics = ROADMAP_STAGES.flatMap(stage => stage.topics)
  const completedCount = allTopics.filter(topic => checked[topic.id]).length
  const progressPct = Math.round((completedCount / allTopics.length) * 100)

  const mascotMood = progressPct >= 75 ? 'celebrating' : progressPct >= 25 ? 'coding' : 'walking'
  const mascotCaption =
    progressPct >= 75
      ? 'Almost Senior-ready!'
      : progressPct >= 25
        ? 'Great progress!'
        : 'Click any node to explore!'

  return (
    <main className="container roadmap-page">
      {/* Compact Top Bar */}
      <section className="opaque-panel roadmap-topbar">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.25rem' }}>
              <span className="track-badge">Zero → Advanced</span>
              <span className="mono" style={{ fontSize: '0.82rem', fontWeight: 700 }}>
                {completedCount}/{allTopics.length} completed ({progressPct}%)
              </span>
            </div>
            <h1 style={{ fontSize: '1.65rem' }}>Backend Engineering Roadmap</h1>
            <p style={{ fontSize: '0.9rem', opacity: 0.85 }}>
              Click any stage or topic node on the flowchart to view details, interview questions, and practice tickets.
            </p>
          </div>
          <DevBitmoji compact mood={mascotMood} caption={mascotCaption} />
        </div>

        <div className="roadmap-progress-bar" role="progressbar" aria-valuenow={progressPct} aria-valuemin={0} aria-valuemax={100}>
          <div className="roadmap-progress-fill" style={{ width: `${progressPct}%` }} />
        </div>
        {error && <p role="alert" style={{ color: '#842f2d', fontWeight: 600 }}>{error}</p>}
      </section>

      {/* Interactive Mindmap / Flowchart Canvas */}
      <section className="mindmap-canvas" aria-label="Backend engineering flowchart">
        <div className="mindmap-start-pill mono">START · ZERO EXPERIENCE</div>

        {ROADMAP_STAGES.map((stage, stageIdx) => {
          const leftTopics = stage.topics.slice(0, 2)
          const rightTopics = stage.topics.slice(2, 4)
          const stageDone = stage.topics.filter(t => checked[t.id]).length
          const isStageSelected = selected?.type === 'stage' && selected.stage.id === stage.id
          const bestScore = stage.practice.ticketTitle ? bestScoresByTitle[stage.practice.ticketTitle] : undefined

          return (
            <div key={stage.id} className="mindmap-stage-row">
              {/* Vertical Spine Connector from previous node */}
              <div className="mindmap-spine-connector" aria-hidden="true">
                <div className="spine-line" />
                <div className="spine-arrow">▼</div>
              </div>

              <div className="mindmap-branch-grid">
                {/* Left Branch Topics */}
                <div className="mindmap-side mindmap-left">
                  {leftTopics.map(topic => {
                    const isDone = Boolean(checked[topic.id])
                    const isActive = selected?.type === 'topic' && selected.topic.id === topic.id
                    return (
                      <div key={topic.id} className="branch-item branch-item-left">
                        <button
                          type="button"
                          className={`topic-node ${isDone ? 'done' : ''} ${isActive ? 'active' : ''}`}
                          onClick={() => setSelected({ type: 'topic', stage, topic })}
                        >
                          <span className="node-check">{isDone ? '✓' : '○'}</span>
                          <span className="node-label">{topic.title}</span>
                        </button>
                        <span className="branch-arm" aria-hidden="true" />
                      </div>
                    )
                  })}
                </div>

                {/* Center Stage Hub Node */}
                <button
                  type="button"
                  className={`stage-hub-node ${isStageSelected ? 'active' : ''} ${stageDone === stage.topics.length ? 'complete' : ''}`}
                  style={{ background: stage.color }}
                  onClick={() => setSelected({ type: 'stage', stage })}
                >
                  <div className="stage-hub-meta mono">
                    <span>STAGE {stage.number}</span>
                    <span>{stage.levelLabel}</span>
                  </div>
                  <strong className="stage-hub-title">{stage.title}</strong>
                  <div className="stage-hub-footer mono">
                    <span>{stageDone}/{stage.topics.length} done</span>
                    {typeof bestScore === 'number' && <span className="hub-score-pill">✓ {bestScore}%</span>}
                  </div>
                </button>

                {/* Right Branch Topics */}
                <div className="mindmap-side mindmap-right">
                  {rightTopics.map(topic => {
                    const isDone = Boolean(checked[topic.id])
                    const isActive = selected?.type === 'topic' && selected.topic.id === topic.id
                    return (
                      <div key={topic.id} className="branch-item branch-item-right">
                        <span className="branch-arm" aria-hidden="true" />
                        <button
                          type="button"
                          className={`topic-node ${isDone ? 'done' : ''} ${isActive ? 'active' : ''}`}
                          onClick={() => setSelected({ type: 'topic', stage, topic })}
                        >
                          <span className="node-check">{isDone ? '✓' : '○'}</span>
                          <span className="node-label">{topic.title}</span>
                        </button>
                      </div>
                    )
                  })}
                </div>
              </div>

              {stageIdx === ROADMAP_STAGES.length - 1 && (
                <>
                  <div className="mindmap-spine-connector" aria-hidden="true">
                    <div className="spine-line" />
                    <div className="spine-arrow">▼</div>
                  </div>
                  <div className="mindmap-end-pill mono">PRODUCTION-READY BACKEND ENGINEER ✓</div>
                </>
              )}
            </div>
          )
        })}
      </section>

      {/* Slide-Over Detail Drawer (opens when user clicks any node) */}
      {selected && (
        <div className="drawer-backdrop" onClick={() => setSelected(null)}>
          <aside
            className="roadmap-drawer opaque-panel"
            role="dialog"
            aria-modal="true"
            aria-label="Roadmap topic details"
            onClick={e => e.stopPropagation()}
          >
            <div className="drawer-header" style={{ background: selected.stage.color }}>
              <div>
                <span className="track-badge">Stage {selected.stage.number} · {selected.stage.levelLabel}</span>
                <h2 style={{ marginTop: '0.45rem', fontSize: '1.3rem' }}>
                  {selected.type === 'topic' ? selected.topic.title : selected.stage.title}
                </h2>
              </div>
              <button type="button" className="btn-secondary" onClick={() => setSelected(null)} aria-label="Close details">
                ✕
              </button>
            </div>

            <div className="drawer-body">
              {selected.type === 'topic' ? (
                <>
                  <div className="drawer-section">
                    <h3>What to learn</h3>
                    <p>{selected.topic.summary}</p>
                  </div>

                  <div className="drawer-section">
                    <h3>Why it matters on the job</h3>
                    <p>{selected.topic.whyItMatters}</p>
                  </div>

                  <div className="hints-box" style={{ marginBottom: 0 }}>
                    <strong>Interview question to prepare:</strong>
                    <p style={{ marginTop: '0.3rem', fontStyle: 'italic' }}>“{selected.topic.interviewPrompt}”</p>
                  </div>

                  <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', marginTop: '0.5rem' }}>
                    <button
                      type="button"
                      className={checked[selected.topic.id] ? 'btn-secondary' : 'btn-primary'}
                      onClick={() => toggleTopic(selected.topic.id)}
                    >
                      {checked[selected.topic.id] ? '✓ Completed (Mark incomplete)' : 'Mark topic as completed ✓'}
                    </button>
                  </div>
                </>
              ) : (
                <>
                  <p style={{ lineHeight: 1.55 }}>{selected.stage.subtitle}</p>
                  <div className="drawer-section">
                    <h3>Topics in this stage</h3>
                    <ul className="review-findings">
                      {selected.stage.topics.map(t => (
                        <li key={t.id} className="review-criterion">
                          <label className="roadmap-checkbox-label">
                            <input
                              type="checkbox"
                              checked={Boolean(checked[t.id])}
                              onChange={() => toggleTopic(t.id)}
                            />
                            <span style={{ fontWeight: 600 }}>{t.title}</span>
                          </label>
                          <button
                            type="button"
                            className="btn-secondary"
                            style={{ fontSize: '0.75rem', padding: '0.2rem 0.45rem' }}
                            onClick={() => setSelected({ type: 'topic', stage: selected.stage, topic: t })}
                          >
                            Details →
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                </>
              )}
            </div>

            <div className="drawer-footer">
              <button
                type="button"
                className="btn-primary"
                style={{ width: '100%', padding: '0.75rem' }}
                disabled={Boolean(launchingStage)}
                onClick={() => handlePractice(selected.stage)}
              >
                {launchingStage === selected.stage.id ? 'Opening workspace…' : `${selected.stage.practice.label} →`}
              </button>
            </div>
          </aside>
        </div>
      )}
    </main>
  )
}
