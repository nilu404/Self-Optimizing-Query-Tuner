import { useCallback, useEffect, useMemo, useState } from 'react'
import Sidebar from './components/Sidebar'
import Overview from './components/Overview'
import { SlowQueries, Recommendations, Indexes } from './components/Tables'
import Rewrites from './components/Rewrites'
import Cleanup from './components/Cleanup'
import History from './components/History'
import Settings from './components/Settings'
import { summarize } from './lib'

const VIEWS = ['overview', 'slow', 'recs', 'rewrites', 'cleanup', 'history', 'indexes', 'settings']
const currentView = () => {
  const h = window.location.hash.replace('#', '')
  return VIEWS.includes(h) ? h : 'overview'
}
const EMPTY_JOB = { running: false, job: null, step: null, log: [], error: null }

async function call(method, url, body) {
  const res = await fetch(url, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  let json = null
  try { json = await res.json() } catch { /* no body */ }
  return { ok: res.ok, status: res.status, json }
}

function Page({ title, children, actions, description }) {
  return (
    <section>
      <header className="viewhead">
        <div><h1>{title}</h1><p>{description}</p></div>
        {actions && <div className="actions">{actions}</div>}
      </header>
      <div className="card">{children}</div>
    </section>
  )
}

export default function App() {
  const [data, setData] = useState(null)
  const [online, setOnline] = useState(true)
  const [updated, setUpdated] = useState(null)
  const [view, setView] = useState(currentView)
  const [job, setJob] = useState(EMPTY_JOB)
  const [playKey, setPlayKey] = useState(1)
  const [theme, setTheme] = useState('system')
  const [accentColor, setAccentColor] = useState('#12907B')

  const adjustBrightness = useCallback((color, percent) => {
    const hex = color.replace('#', '')
    const r = parseInt(hex.substr(0, 2), 16)
    const g = parseInt(hex.substr(2, 2), 16)
    const b = parseInt(hex.substr(4, 2), 16)

    const brighten = (c, p) => Math.min(255, Math.round(c + (255 - c) * p / 100))

    return `#${brighten(r, percent).toString(16).padStart(2, '0')
}${brighten(g, percent).toString(16).padStart(2, '0')
}${brighten(b, percent).toString(16).padStart(2, '0')}`
  }, [])

  const applyTheme = useCallback((currentTheme, accent) => {
    const root = document.documentElement

    // Set accent color
    root.style.setProperty('--accent', accent)

    // Apply theme mode
    let themeMode = currentTheme
    if (themeMode === 'system') {
      themeMode = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
    }
    // Set data-theme attribute on html element
    document.documentElement.setAttribute('data-theme', themeMode)

    // Update the accent color of sidebar highlight, buttons, etc.
    root.style.setProperty('--fast', accent)
    root.style.setProperty('--accent-highlight', adjustBrightness(accent, 20))
  }, [adjustBrightness])

  // Load appearance preferences from localStorage on mount
  useEffect(() => {
    const savedTheme = localStorage.getItem('dashboard-theme') || 'system'
    const savedAccent = localStorage.getItem('dashboard-accent-color') || '#12907B'
    setTheme(savedTheme)
    setAccentColor(savedAccent)

    // Apply theme to document
    applyTheme(savedTheme, savedAccent)
  }, [applyTheme])

  const handleThemeChange = (newTheme) => {
    setTheme(newTheme)
    localStorage.setItem('dashboard-theme', newTheme)
    applyTheme(newTheme, accentColor)
  }

  const handleAccentChange = (color) => {
    setAccentColor(color)
    localStorage.setItem('dashboard-accent-color', color)
    applyTheme(theme, color)
  }

  const load = useCallback(async () => {
    try {
      const res = await fetch('/api/dashboard')
      if (!res.ok) throw new Error(`Server returned ${res.status}`)
      const jsonData = await res.json()
      setData(jsonData)
      setOnline(true)
      setUpdated(new Date())
    } catch {
      setOnline(false)
    }
  }, [])

  // Fresh data every 5 seconds, no page reload
  useEffect(() => {
    load()
    const t = setInterval(load, 5000)
    return () => clearInterval(t)
  }, [load])

  useEffect(() => {
    const onHash = () => setView(currentView())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  // While a job runs, check its progress every second
  useEffect(() => {
    if (!job.running) return undefined
    const t = setInterval(async () => {
      try {
        const s = await (await fetch('/api/run-status')).json()
        setJob(s)
        if (!s.running) load()
      } catch { /* try again on the next tick */ }
    }, 1000)
    return () => clearInterval(t)
  }, [job.running, load])

  async function runJob(name) {
    if (name === 'reset' && !window.confirm('Reset the demo? This drops the tuner\'s indexes and clears its tables. Your settings are kept.')) return
    try {
      const res = await fetch(`/api/run/${name}`, { method: 'POST' })
      setJob(await res.json())
    } catch {
      setOnline(false)
    }
  }

  async function decide(id, action) { await call('POST', `/api/recommendations/${id}/${action}`); load() }
  async function dismissRewrite(id) { await call('POST', `/api/rewrites/${id}/dismiss`); load() }
  async function cleanupAction(id, action) {
    const r = await call('POST', `/api/cleanup/${id}/${action}`)
    if (!r.ok) window.alert((r.json && r.json.error) || 'That did not work.')
    load()
  }

  async function saveSettings(values) {
    const r = await call('PUT', '/api/settings', values)
    if (r.ok) load()
    return r
  }

  const summary = useMemo(() => (data ? summarize(data.recs) : null), [data])
  const approvedWaiting = data ? data.recs.filter((r) => r.status === 'approved' && r.time_before_ms == null).length : 0

  return (
    <div className="app">
      <Sidebar
        view={view}
        counts={data ? {
          slow: data.queries.length, recs: data.recs.length, rewrites: data.rewrites.length,
          cleanup: data.cleanup.length, indexes: data.indexes.length,
        } : {}}
        updated={updated}
        online={online}
        onReplay={() => { window.location.hash = '#overview'; setPlayKey((k) => k + 1) }}
      />

      <main className="main">
        {!online && (
          <div className="banner">
            Cannot reach the API. Start it in a terminal with <code>python api.py</code> and check that MySQL is running.
          </div>
        )}
        {!data && online && <p className="empty">Loading...</p>}

        {data && view === 'overview' && (
          <Overview data={data} summary={summary} job={job} onRun={runJob} playKey={playKey} />
        )}

        {data && view === 'slow' && (
          <Page title="Slow queries"
                description={`Queries that averaged over ${data.settings.slow_ms} ms when captured, with the plan MySQL uses for each one today.`}>
            <SlowQueries queries={data.queries} />
          </Page>
        )}

        {data && view === 'recs' && (
          <Page title="Recommendations"
                description="Approval mode: approve or reject each index. Only approved indexes are built, timed, and kept if they pay off."
                actions={approvedWaiting > 0 && (
                  <button className="btn primary" disabled={job.running} onClick={() => runJob('tune')}>
                    Test {approvedWaiting} approved index{approvedWaiting > 1 ? 'es' : ''}
                  </button>
                )}>
            <Recommendations recs={data.recs} mode={data.settings.mode} onDecide={decide} />
          </Page>
        )}

        {data && view === 'rewrites' && (
          <Page title="Query rewrites"
                description="Some slow queries cannot be fixed by any index. These are the patterns the tuner spotted and a better way to write each one.">
            <Rewrites rewrites={data.rewrites} onDismiss={dismissRewrite} />
          </Page>
        )}

        {data && view === 'cleanup' && (
          <Page title="Index cleanup"
                description="Indexes cost disk space and slow down writes. These are unused or duplicate indexes. Nothing is dropped until you say so.">
            <Cleanup cleanup={data.cleanup} onAction={cleanupAction} />
          </Page>
        )}

        {data && view === 'history' && (
          <Page title="History"
                description="Average time of all captured queries, measured before and after the tuner acts in every cycle.">
            <History history={data.history} />
          </Page>
        )}

        {data && view === 'indexes' && (
          <Page title="Live indexes"
                description="Indexes the tuner added and kept, with what each one costs. They are active on the database right now.">
            <Indexes indexes={data.indexes} recs={data.recs} />
          </Page>
        )}

        {data && view === 'settings' && (
          <Page title="Settings"
                description="Change how the tuner decides. Saved values are used by the next tuning cycle.">
            <Settings
              settings={data.settings}
              onSave={saveSettings}
              handleThemeChange={handleThemeChange}
              handleAccentChange={handleAccentChange}
              theme={theme}
              accentColor={accentColor}
            />
          </Page>
        )}
      </main>
    </div>
  )
}
