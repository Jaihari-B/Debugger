import { useState } from 'react'
import RunForm from './RunForm'

const MODELS = [
  'gemini-2.0-flash',
  'gemini-2.5-flash',
  'gemini-2.5-flash-lite',
  'gemini-1.5-flash',
]

function timeAgo(ts) {
  const diff = Date.now() / 1000 - ts
  if (diff < 60) return `${Math.round(diff)}s ago`
  if (diff < 3600) return `${Math.round(diff / 60)}m ago`
  return `${Math.round(diff / 3600)}h ago`
}

function shortUrl(url) {
  return url.replace('https://github.com/', '').replace('https://', '')
}

export default function LeftPanel({ runs, activeRunId, isRunning, onStartRun, onSelectRun }) {
  return (
    <aside className="left-panel">
      {/* Config card */}
      <div className="card">
        <div className="card-title">New Analysis</div>
        <RunForm
          isRunning={isRunning}
          models={MODELS}
          onSubmit={onStartRun}
        />
      </div>

      {/* Runs history */}
      {runs.length > 0 && (
        <div className="card">
          <div className="card-title">Recent Runs</div>
          <div className="runs-list">
            {runs.map(run => (
              <button
                key={run.run_id}
                className={`run-item ${activeRunId === run.run_id ? 'active' : ''}`}
                onClick={() => onSelectRun(run.run_id)}
                id={`run-item-${run.run_id.slice(0,8)}`}
              >
                <div className="run-info">
                  <div className="run-url" title={run.repo_url}>
                    {shortUrl(run.repo_url)}
                  </div>
                  <div className="run-meta">
                    {run.events_count} events · {timeAgo(run.started_at)}
                  </div>
                </div>
                <span className={`badge badge-${run.status === 'running' ? 'running' : run.status}`}>
                  {run.status === 'running' && '⟳ '}
                  {run.status}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Info card */}
      <div className="card">
        <div className="card-title">How it works</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {[
            ['1', '🔀', 'Clone', 'Clones the repo into a sandbox'],
            ['2', '🧪', 'Test', 'Detects & runs the test suite'],
            ['3', '🤖', 'Analyze', 'Gemini identifies root causes'],
            ['4', '🔧', 'Fix', 'Applies minimal patches'],
            ['5', '🔁', 'Iterate', 'Repeats until tests pass'],
          ].map(([n, ico, title, desc]) => (
            <div key={n} style={{ display: 'flex', gap: 12, alignItems: 'flex-start' }}>
              <div style={{
                width: 28, height: 28, borderRadius: 8, flexShrink: 0,
                background: 'var(--bg-elevated)',
                border: '1px solid var(--border)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontSize: 14
              }}>{ico}</div>
              <div>
                <div style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                  {title}
                </div>
                <div className="helper">{desc}</div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </aside>
  )
}
