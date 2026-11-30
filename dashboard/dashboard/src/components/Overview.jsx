import Chart from './Chart'

const StatIcon = ({ children, sw = 2.2 }) => (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor"
       strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{children}</svg>
)

export default function Overview({ data, summary, job, onRun, playKey }) {
  const { counts, queries, settings, recs } = data
  const { tested, kept, dropped, headline, lede, bestText } = summary
  const busy = job.running
  const waiting = recs.filter((r) => r.status === 'pending' && r.time_before_ms == null).length

  const steps = [
    ['Capture', counts.captured, 'queries recorded', counts.captured > 0],
    ['Analyze', counts.analyzed, 'plans read', counts.analyzed > 0],
    ['Recommend', counts.recommended, 'indexes suggested', counts.recommended > 0],
    ['Test', tested.length, 'timed before and after', tested.length > 0],
    ['Decide', `${kept} / ${dropped}`, 'kept / dropped', tested.length > 0],
  ]

  return (
    <section>
      <header className="viewhead">
        <div>
          <h1>Overview</h1>
          <p>Watches the database, finds slow queries, tests an index for each one, and keeps only the indexes that help.</p>
        </div>
        <div className="actions">
          <button className="btn" disabled={busy} onClick={() => onRun('workload')}>Send sample queries</button>
          <button className="btn primary" disabled={busy} onClick={() => onRun('cycle')}>Run tuning cycle</button>
          <button className="btn danger" disabled={busy} onClick={() => onRun('reset')}>Reset demo</button>
        </div>
      </header>

      {busy && (
        <div className="running" role="status">
          <span className="spin" aria-hidden="true" />
          Running {job.step || job.job}...
        </div>
      )}

      {settings.mode === 'approval' && (
        <div className="notice">
          Approval mode is on. {waiting > 0
            ? <><b>{waiting}</b> recommendation{waiting > 1 ? 's are' : ' is'} waiting for you. <a href="#recs">Review them</a>.</>
            : 'Nothing is waiting for your decision right now.'}
        </div>
      )}

      {counts.captured === 0 && (
        <div className="card start">
          <h2>Get started</h2>
          <p className="lede">The tuner has not seen any queries yet.</p>
          <ol>
            <li>Press <code>Send sample queries</code> to run some slow queries on the database.</li>
            <li>Press <code>Run tuning cycle</code> to capture, analyze, recommend and test indexes.</li>
            <li>Watch the numbers and the chart fill in below.</li>
          </ol>
        </div>
      )}

      <div className="card">
        <h2>The tuning loop</h2>
        <p className="lede">Each cycle moves queries through these five steps, then checks for query rewrites and unused indexes.</p>
        <div className="pipe">
          {steps.map(([name, count, desc, done], i) => (
            <div key={name} className={`step ${done ? 'done' : ''}`}>
              <div className="bubble">{i + 1}</div>
              <b>{name}</b>
              <div className="cnt">{count}</div>
              <span className="d">{desc}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="stats">
        <div className="card stat">
          <div className="ico red"><StatIcon><circle cx="11" cy="11" r="6.5" /><path d="M16 16l5 5" /></StatIcon></div>
          <div><div className="num">{queries.length}</div><div className="lbl">slow queries found</div></div>
        </div>
        <div className="card stat">
          <div className="ico green"><StatIcon sw={2.6}><path d="M5 12.5l4.5 4.5L19 7" /></StatIcon></div>
          <div><div className="num">{kept}</div><div className="lbl">indexes kept</div></div>
        </div>
        <div className="card stat">
          <div className="ico amber"><StatIcon sw={2.6}><path d="M6 6l12 12M18 6L6 18" /></StatIcon></div>
          <div><div className="num">{dropped}</div><div className="lbl">dropped after testing</div></div>
        </div>
        <div className="card stat">
          <div className="ico blue"><StatIcon><path d="M13 3L5 14h6l-1 7 8-11h-6z" /></StatIcon></div>
          <div><div className="num">{bestText}</div><div className="lbl">biggest speedup</div></div>
        </div>
      </div>

      <div className="card">
        <h2 className="verdict">{headline}</h2>
        <p className="lede">{lede}</p>
        {tested.length > 0 && (
          <>
            <div className="legend">
              <span><i className="dot slow" />Before the index</span>
              <span><i className="dot fast" />After the index, kept</span>
              <span><i className="dot drop" />After the index, dropped</span>
            </div>
            <Chart key={playKey} tested={tested} playKey={playKey} />
          </>
        )}
      </div>

      <div className="card">
        <h2>Export</h2>
        <p className="lede">Take the results into your report.</p>
        <div className="actions">
          <a className="btn" href="/api/export/results.csv" download>Download CSV</a>
          <a className="btn primary" href="/api/export/report" target="_blank" rel="noreferrer">Open printable report</a>
        </div>
      </div>

      {job.log.length > 0 && !busy && (
        <div className="card">
          <h2>Last run</h2>
          <p className="lede">{job.error ? `Stopped: ${job.error}.` : 'Finished without errors.'} Open a step to see what it printed.</p>
          {job.log.map((l) => (
            <details key={l.script}>
              <summary>{l.script} {l.ok ? '' : '(failed)'}</summary>
              <pre className="log">{l.output || '(no output)'}</pre>
            </details>
          ))}
        </div>
      )}
    </section>
  )
}
