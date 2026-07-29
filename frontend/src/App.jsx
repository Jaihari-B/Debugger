import { useState, useEffect, useRef, useCallback } from 'react'
import Header from './components/Header'
import LeftPanel from './components/LeftPanel'
import TracePanel from './components/TracePanel'

const API_BASE = '/api'

export default function App() {
  const [runs, setRuns]           = useState([])
  const [activeRunId, setActiveRunId] = useState(null)
  const [events, setEvents]       = useState([])
  const [isRunning, setIsRunning] = useState(false)
  const [agentStatus, setAgentStatus] = useState('idle') // idle | running | success | error
  const eventSourceRef = useRef(null)

  // ── Poll runs list ────────────────────────────────────────────────────────
  const fetchRuns = useCallback(async () => {
    try {
      const r = await fetch(`${API_BASE}/runs`)
      const d = await r.json()
      setRuns(d.runs || [])
    } catch (_) {}
  }, [])

  useEffect(() => {
    fetchRuns()
    const id = setInterval(fetchRuns, 5000)
    return () => clearInterval(id)
  }, [fetchRuns])

  // ── Start a new run ───────────────────────────────────────────────────────
  const startRun = useCallback(async ({ repoUrl, apiKey, model, maxIterations }) => {
    if (isRunning) return
    setIsRunning(true)
    setEvents([])
    setAgentStatus('running')

    try {
      const resp = await fetch(`${API_BASE}/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          repo_url: repoUrl,
          api_key: apiKey,
          model,
          max_iterations: maxIterations,
        }),
      })
      const data = await resp.json()
      if (!resp.ok) throw new Error(data.error || 'API error')

      const runId = data.run_id
      setActiveRunId(runId)
      fetchRuns()

      // Connect SSE
      if (eventSourceRef.current) eventSourceRef.current.close()
      const es = new EventSource(`${API_BASE}/stream/${runId}`)
      eventSourceRef.current = es

      es.onmessage = (e) => {
        try {
          const event = JSON.parse(e.data)
          if (event.type === 'done') {
            es.close()
            setIsRunning(false)
            fetchRuns()
            return
          }
          if (event.type === 'success') setAgentStatus('success')
          if (event.type === 'error' || event.type === 'cannot_fix') setAgentStatus('error')

          setEvents(prev => [...prev, event])
        } catch (_) {}
      }

      es.onerror = () => {
        es.close()
        setIsRunning(false)
        setAgentStatus('error')
        fetchRuns()
      }
    } catch (err) {
      setIsRunning(false)
      setAgentStatus('error')
      setEvents(prev => [...prev, {
        type: 'error',
        message: err.message,
        ts: Date.now() / 1000,
      }])
    }
  }, [isRunning, fetchRuns])

  // ── Load a past run ───────────────────────────────────────────────────────
  const loadRun = useCallback(async (runId) => {
    if (runId === activeRunId && isRunning) return
    if (eventSourceRef.current) eventSourceRef.current.close()
    setActiveRunId(runId)

    try {
      const resp = await fetch(`${API_BASE}/run/${runId}/events`)
      const data = await resp.json()
      setEvents(data.events || [])

      const hasSuccess = (data.events || []).some(e => e.type === 'success')
      const hasError   = (data.events || []).some(e => e.type === 'error' || e.type === 'cannot_fix')
      if (hasSuccess) setAgentStatus('success')
      else if (hasError) setAgentStatus('error')
      else setAgentStatus('idle')

      setIsRunning(data.status === 'running')
      if (data.status === 'running') {
        const es = new EventSource(`${API_BASE}/stream/${runId}`)
        eventSourceRef.current = es
        setAgentStatus('running')
        es.onmessage = (e) => {
          try {
            const event = JSON.parse(e.data)
            if (event.type === 'done') { es.close(); setIsRunning(false); fetchRuns(); return }
            if (event.type === 'success') setAgentStatus('success')
            if (event.type === 'error' || event.type === 'cannot_fix') setAgentStatus('error')
            setEvents(prev => [...prev, event])
          } catch (_) {}
        }
        es.onerror = () => { es.close(); setIsRunning(false); fetchRuns() }
      }
    } catch (_) {}
  }, [activeRunId, isRunning, fetchRuns])

  return (
    <div className="app">
      <Header agentStatus={agentStatus} isRunning={isRunning} />
      <div className="main-layout">
        <LeftPanel
          runs={runs}
          activeRunId={activeRunId}
          isRunning={isRunning}
          onStartRun={startRun}
          onSelectRun={loadRun}
        />
        <TracePanel events={events} isRunning={isRunning} />
      </div>
    </div>
  )
}
