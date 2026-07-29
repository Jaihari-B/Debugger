export default function Header({ agentStatus, isRunning }) {
  const statusMap = {
    idle:    { dot: '',        label: 'Ready' },
    running: { dot: 'running', label: 'Agent Running…' },
    success: { dot: 'success', label: 'All Tests Pass' },
    error:   { dot: 'error',   label: 'Stopped' },
  }
  const s = statusMap[agentStatus] || statusMap.idle

  return (
    <header className="header">
      <div className="header-brand">
        <div className="header-logo">🐛</div>
        <div>
          <div className="header-title">DebugAgent</div>
          <div className="header-subtitle">AI-Powered Codebase Debugger</div>
        </div>
      </div>
      <div className="header-status">
        <span className={`status-dot ${s.dot}`} />
        {s.label}
        {isRunning && <div className="spinner" style={{ width: 12, height: 12 }} />}
      </div>
    </header>
  )
}
