import { useState } from 'react'

export default function RunForm({ isRunning, models, onSubmit }) {
  const [repoUrl, setRepoUrl]         = useState('')
  const [apiKey, setApiKey]           = useState('')
  const [model, setModel]             = useState(models[0])
  const [maxIterations, setMaxIter]   = useState(5)
  const [showKey, setShowKey]         = useState(false)

  const handleSubmit = (e) => {
    e.preventDefault()
    if (!repoUrl.trim() || !apiKey.trim()) return
    onSubmit({ repoUrl: repoUrl.trim(), apiKey: apiKey.trim(), model, maxIterations })
  }

  return (
    <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="field">
        <label htmlFor="repo-url">GitHub Repository URL</label>
        <input
          id="repo-url"
          className="input input-mono"
          type="url"
          placeholder="https://github.com/user/repo"
          value={repoUrl}
          onChange={e => setRepoUrl(e.target.value)}
          required
          disabled={isRunning}
        />
        <span className="helper">Public repos only (no auth required)</span>
      </div>

      <div className="field">
        <label htmlFor="api-key">Gemini API Key</label>
        <div style={{ position: 'relative' }}>
          <input
            id="api-key"
            className="input"
            type={showKey ? 'text' : 'password'}
            placeholder="AIza…"
            value={apiKey}
            onChange={e => setApiKey(e.target.value)}
            required
            disabled={isRunning}
            style={{ paddingRight: 44 }}
          />
          <button
            type="button"
            onClick={() => setShowKey(v => !v)}
            style={{
              position: 'absolute', right: 10, top: '50%',
              transform: 'translateY(-50%)',
              background: 'none', border: 'none', cursor: 'pointer',
              color: 'var(--text-muted)', fontSize: 14, padding: 4,
            }}
          >{showKey ? '🙈' : '👁'}</button>
        </div>
        <span className="helper">Never stored — used only for this session</span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
        <div className="field">
          <label htmlFor="model-select">Model</label>
          <select
            id="model-select"
            className="input"
            value={model}
            onChange={e => setModel(e.target.value)}
            disabled={isRunning}
          >
            {models.map(m => <option key={m} value={m}>{m}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="max-iter">Max Iterations</label>
          <input
            id="max-iter"
            className="input"
            type="number"
            min={1}
            max={10}
            value={maxIterations}
            onChange={e => setMaxIter(Number(e.target.value))}
            disabled={isRunning}
          />
        </div>
      </div>

      <button
        id="start-analysis-btn"
        type="submit"
        className="btn btn-primary"
        disabled={isRunning || !repoUrl || !apiKey}
      >
        {isRunning
          ? <><div className="spinner" />Running Agent…</>
          : <>▶ Start Analysis</>
        }
      </button>
    </form>
  )
}
