import { useEffect, useRef, useState } from 'react'
import EventCard from './EventCard'

export default function TracePanel({ events, isRunning }) {
  const bottomRef = useRef(null)
  const [autoScroll, setAutoScroll] = useState(true)

  useEffect(() => {
    if (autoScroll && bottomRef.current) {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }, [events, autoScroll])

  const handleScroll = (e) => {
    const el = e.currentTarget
    const isAtBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 80
    setAutoScroll(isAtBottom)
  }

  return (
    <section className="right-panel">
      <div className="trace-header">
        <div className="trace-title">
          🔍 Reasoning Trace
          {events.length > 0 && (
            <span style={{
              background: 'var(--bg-elevated)',
              border: '1px solid var(--border)',
              borderRadius: 100,
              padding: '1px 10px',
              fontSize: '0.72rem',
              color: 'var(--text-secondary)',
              fontWeight: 400,
            }}>
              {events.length} events
            </span>
          )}
        </div>
        <div className="trace-controls">
          {events.length > 0 && (
            <button
              className="btn btn-ghost"
              onClick={() => bottomRef.current?.scrollIntoView({ behavior: 'smooth' })}
              title="Scroll to bottom"
            >
              ↓ Latest
            </button>
          )}
        </div>
      </div>

      <div className="trace-body" onScroll={handleScroll}>
        {events.length === 0 && !isRunning && (
          <div className="empty-state">
            <div className="empty-icon">🤖</div>
            <div className="empty-title">No trace yet</div>
            <div className="empty-desc">
              Enter a GitHub repo URL and your Gemini API key,
              then click <strong>Start Analysis</strong> to watch the agent work.
            </div>
          </div>
        )}

        {events.map((event, i) => (
          <EventCard key={i} event={event} index={i} />
        ))}

        {isRunning && (
          <div style={{
            display: 'flex', alignItems: 'center', gap: 10,
            padding: '12px 16px',
            background: 'var(--bg-card)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            color: 'var(--text-secondary)',
            fontSize: '0.82rem',
          }}>
            <div className="spinner" />
            Agent is thinking…
          </div>
        )}

        <div ref={bottomRef} />
      </div>
    </section>
  )
}
