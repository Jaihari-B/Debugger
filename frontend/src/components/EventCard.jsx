import { useState } from 'react'

/* ── helpers ──────────────────────────────────────────────────────────────── */
function formatTime(ts) {
  if (!ts) return ''
  const d = new Date(ts * 1000)
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

function DiffView({ original, replacement, file }) {
  if (!original && !replacement) return null
  const origLines = (original || '').split('\n')
  const replLines = (replacement || '').split('\n')
  return (
    <div className="diff-viewer">
      {file && <div className="diff-file-header">📄 {file}</div>}
      <div className="diff-block">
        {origLines.map((l, i) => (
          <div key={`d-${i}`} className="diff-line del">
            <span className="diff-sign">−</span>
            <span className="diff-text">{l || ' '}</span>
          </div>
        ))}
        {replLines.map((l, i) => (
          <div key={`a-${i}`} className="diff-line add">
            <span className="diff-sign">+</span>
            <span className="diff-text">{l || ' '}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

/* ── event type metadata ──────────────────────────────────────────────────── */
const EVENT_META = {
  status:          { icon: '⚙️',  cls: 'info',    label: 'Status' },
  clone:           { icon: '📥',  cls: 'clone',   label: 'Cloning' },
  clone_done:      { icon: '✅',  cls: 'clone',   label: 'Clone Done' },
  reading:         { icon: '📖',  cls: 'info',    label: 'Reading Files' },
  files_read:      { icon: '📁',  cls: 'info',    label: 'Files Read' },
  iteration_start: { icon: '🔁',  cls: 'info',    label: 'Iteration' },
  test_result:     { icon: '🧪',  cls: 'test',    label: 'Test Results' },
  analyzing:       { icon: '🤖',  cls: 'analyze', label: 'Analyzing' },
  analysis_result: { icon: '💡',  cls: 'analyze', label: 'Analysis' },
  applying_fixes:  { icon: '🔧',  cls: 'fix',     label: 'Applying Fixes' },
  fixes_applied:   { icon: '✔️',  cls: 'fix',     label: 'Fixes Applied' },
  success:         { icon: '🎉',  cls: 'success', label: 'Success!' },
  cannot_fix:      { icon: '🚫',  cls: 'error',   label: 'Cannot Fix' },
  error:           { icon: '❌',  cls: 'error',   label: 'Error' },
  max_iterations:  { icon: '⏱️',  cls: 'error',   label: 'Max Iterations' },
  cleanup:         { icon: '🧹',  cls: 'info',    label: 'Cleanup' },
  no_tests:        { icon: '🔍',  cls: 'error',   label: 'No Tests Found' },
  gemini_error:    { icon: '❌',  cls: 'error',   label: 'Gemini Error' },
  no_fixes:        { icon: '⚠️',  cls: 'error',   label: 'No Fixes' },
}

/* ── body renderers per event type ───────────────────────────────────────── */
function EventBody({ event }) {
  switch (event.type) {

    case 'files_read':
      return (
        <div>
          <div className="files-grid">
            {(event.files || []).map(f => (
              <span key={f} className="file-chip">{f}</span>
            ))}
          </div>
        </div>
      )

    case 'test_result':
      return (
        <div>
          <div className="test-summary">
            <span className="test-stat passed">✓ {event.passed} passed</span>
            {event.failed > 0 && <span className="test-stat failed">✗ {event.failed} failed</span>}
            {event.errors > 0 && <span className="test-stat errors">⚠ {event.errors} errors</span>}
          </div>
          {(event.failures || []).length > 0 && (
            <div className="failure-list">
              {event.failures.map((f, i) => (
                <div key={i} className="failure-item">
                  <div className="failure-name">✗ {f.name}</div>
                  {f.message && (
                    <div className="failure-msg">{String(f.message).slice(0, 800)}</div>
                  )}
                  {f.traceback && typeof f.traceback === 'string' && (
                    <div className="failure-msg" style={{ marginTop: 4, opacity: 0.7 }}>
                      {f.traceback.slice(0, 400)}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
          {event.raw_output && (
            <details style={{ marginTop: 10 }}>
              <summary style={{ fontSize: '0.75rem', color: 'var(--text-muted)', cursor: 'pointer' }}>
                Raw output
              </summary>
              <div className="code-block" style={{ marginTop: 6 }}>
                {event.raw_output.slice(0, 3000)}
              </div>
            </details>
          )}
        </div>
      )

    case 'analysis_result':
      return (
        <div className="analysis-block">
          {event.analysis && (
            <div className="analysis-text">{event.analysis}</div>
          )}
          {typeof event.confidence === 'number' && (
            <div className="confidence-bar">
              <span className="confidence-label">Confidence</span>
              <div className="confidence-track">
                <div
                  className="confidence-fill"
                  style={{ width: `${Math.round(event.confidence * 100)}%` }}
                />
              </div>
              <span className="confidence-value">{Math.round(event.confidence * 100)}%</span>
            </div>
          )}
        </div>
      )

    case 'applying_fixes':
      return (
        <div>
          {(event.fixes || []).map((fix, i) => (
            <div key={i} style={{ marginBottom: 14 }}>
              {fix.explanation && (
                <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: 6 }}>
                  {fix.explanation}
                </div>
              )}
              <DiffView
                file={fix.file}
                original={fix.original}
                replacement={fix.replacement}
              />
            </div>
          ))}
        </div>
      )

    case 'fixes_applied':
      return (
        <div>
          {Object.entries(event.apply_results || {}).map(([file, msgs]) => (
            <div key={file} style={{ marginBottom: 8 }}>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: 'var(--accent)', marginBottom: 4 }}>
                {file}
              </div>
              {msgs.map((m, i) => (
                <div key={i} style={{
                  fontSize: '0.72rem',
                  color: m.startsWith('OK') ? 'var(--success)' : m.startsWith('FAIL') ? 'var(--danger)' : 'var(--warning)',
                }}>
                  {m}
                </div>
              ))}
            </div>
          ))}
        </div>
      )

    case 'success':
      return (
        <div className="success-banner" style={{ marginTop: 8 }}>
          <h3>🎉 All Tests Pass!</h3>
          <p>The agent successfully fixed all failing tests.</p>
        </div>
      )

    case 'no_tests':
      return (
        <div style={{
          marginTop: 8,
          background: 'var(--bg-elevated)',
          border: '1px solid rgba(251,191,36,0.25)',
          borderRadius: 'var(--radius-sm)',
          padding: '14px 16px',
          borderLeft: '3px solid var(--warning)',
        }}>
          <div style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--warning)', marginBottom: 6 }}>
            No test suite detected
          </div>
          <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: 1.7 }}>
            {event.message}
          </div>
        </div>
      )

    case 'error':
      return event.reason || event.message ? (
        <div className="code-block" style={{ color: 'var(--danger)', marginTop: 8 }}>
          {event.reason || event.message}
        </div>
      ) : null

    case 'iteration_start':
      return (
        <div className="iteration-header">
          <span className="iter-num">Iteration {event.iteration}</span>
          <span className="iter-label">of {event.max_iterations}</span>
        </div>
      )

    default:
      return null
  }
}

/* ── Main EventCard ───────────────────────────────────────────────────────── */
export default function EventCard({ event, index }) {
  const meta = EVENT_META[event.type] || { icon: '•', cls: 'info', label: event.type }

  // Some events are always expanded by default
  const defaultExpanded = ['test_result', 'analysis_result', 'applying_fixes', 'success', 'cannot_fix', 'error'].includes(event.type)
  const [expanded, setExpanded] = useState(defaultExpanded)

  const hasBody = [
    'files_read', 'test_result', 'analysis_result',
    'applying_fixes', 'fixes_applied', 'success',
    'cannot_fix', 'no_tests', 'error', 'iteration_start',
  ].includes(event.type)

  return (
    <div className="event-card" id={`event-${index}`}>
      <div
        className="event-header"
        onClick={() => hasBody && setExpanded(v => !v)}
        style={{ cursor: hasBody ? 'pointer' : 'default' }}
      >
        <div className={`event-icon ${meta.cls}`}>{meta.icon}</div>
        <div className="event-content">
          <div className="event-label">{meta.label}</div>
          <div className="event-message">{event.message}</div>
        </div>
        <span className="event-time">{formatTime(event.ts)}</span>
        {hasBody && (
          <span className={`event-chevron ${expanded ? 'open' : ''}`}>▶</span>
        )}
      </div>

      {hasBody && expanded && (
        <div className="event-body">
          <EventBody event={event} />
        </div>
      )}
    </div>
  )
}
