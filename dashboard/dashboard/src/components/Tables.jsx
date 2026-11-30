import { scanPill, parseIndex, recStatus, fmt, fmtKb, speedText, formatWhen, costText } from '../lib'

export function SlowQueries({ queries }) {
  if (!queries.length) {
    return <p className="empty">No slow queries captured yet. Press <code>Send sample queries</code>, then <code>Run tuning cycle</code> on the Overview.</p>
  }
  return (
    <div className="tablewrap">
      <table>
        <thead>
          <tr><th>Query</th><th className="num">Runs</th><th className="num">Average time</th><th>Plan</th><th className="num">Rows read</th></tr>
        </thead>
        <tbody>
          {queries.map((q) => {
            const [label, cls] = scanPill(q.scan_type)
            return (
              <tr key={q.query_id}>
                <td><code>{q.query_text}</code></td>
                <td className="num">{q.calls}</td>
                <td className="num">{Math.round(q.avg_time_ms)} ms</td>
                <td><span className={`pill ${cls}`}>{label}</span></td>
                <td className="num">{q.rows_examined ? q.rows_examined.toLocaleString('en-US') : '-'}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export function Recommendations({ recs, mode, onDecide }) {
  if (!recs.length) {
    return <p className="empty">No recommendations yet. Press <code>Run tuning cycle</code> on the Overview.</p>
  }
  return (
    <div className="tablewrap">
      <table>
        <thead>
          <tr><th>Index</th><th>For query</th><th className="num">Before</th><th className="num">After</th><th>Cost of the index</th><th>Result</th></tr>
        </thead>
        <tbody>
          {recs.map((r) => {
            const { table, cols } = parseIndex(r.suggested_sql)
            const tested = r.time_before_ms != null
            const [label, cls] = recStatus(r, mode)
            const canDecide = mode === 'approval' && r.status === 'pending' && !tested
            return (
              <tr key={r.rec_id}>
                <td>
                  <span className="idx">{cols}</span> <span className="small">on {table}</span>
                  <code className="sql">{r.suggested_sql}</code>
                </td>
                <td>Query {r.query_id}</td>
                <td className="num">{tested ? `${fmt(r.time_before_ms)} ms` : '-'}</td>
                <td className="num">{tested ? `${fmt(r.time_after_ms)} ms` : '-'}</td>
                <td>{costText(r)}</td>
                <td>
                  <span className={`pill ${cls}`}>{label}</span>
                  {tested && <span className="small block">{speedText(r.time_before_ms, r.time_after_ms)}, {formatWhen(r.applied_at)}</span>}
                  {canDecide && (
                    <div className="rowbtns">
                      <button className="btn small primary" onClick={() => onDecide(r.rec_id, 'approve')}>Approve</button>
                      <button className="btn small" onClick={() => onDecide(r.rec_id, 'reject')}>Reject</button>
                    </div>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export function Indexes({ indexes, recs }) {
  if (!indexes.length) {
    return <p className="empty">The tuner has not kept any index yet. Press <code>Run tuning cycle</code> on the Overview.</p>
  }
  const cost = {}
  recs.forEach((r) => { cost[parseIndex(r.suggested_sql).name] = r })
  return (
    <div className="tablewrap">
      <table>
        <thead><tr><th>Index</th><th>Table</th><th>Columns</th><th className="num">Disk size</th><th>Insert cost</th><th>Added</th></tr></thead>
        <tbody>
          {indexes.map((i) => {
            const r = cost[i.index_name]
            return (
              <tr key={i.index_name}>
                <td><code>{i.index_name}</code></td><td>{i.table_name}</td>
                <td>{i.column_name}</td>
                <td className="num">{r ? fmtKb(r.index_size_kb) : '-'}</td>
                <td>{r && r.insert_overhead_pct != null ? `${r.insert_overhead_pct >= 0 ? '+' : ''}${Math.round(r.insert_overhead_pct)}% slower inserts` : '-'}</td>
                <td>{formatWhen(i.created_at)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
