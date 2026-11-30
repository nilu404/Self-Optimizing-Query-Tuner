export default function Rewrites({ rewrites, onDismiss }) {
  if (!rewrites.length) {
    return <p className="empty">No rewrite suggestions. Run the tuning cycle after sending sample queries; the tuner checks every captured query for patterns that no index can fix.</p>
  }
  const cls = { high: 'bad', medium: 'warn', low: 'idle' }
  const label = {
    function_on_column: 'Function on a column',
    leading_wildcard: 'Leading wildcard in LIKE',
    or_on_different_columns: 'OR on different columns',
    select_star: 'SELECT *',
  }
  return (
    <div>
      {rewrites.map((w) => (
        <div className="item" key={w.rw_id}>
          <div className="top">
            <span className={`pill ${cls[w.severity] || 'idle'}`}>{w.severity}</span>
            <b>{label[w.issue] || w.issue}</b>
            <span className="small">query {w.query_id}</span>
            <button className="btn small" style={{ marginLeft: 'auto' }} onClick={() => onDismiss(w.rw_id)}>Dismiss</button>
          </div>
          <code>{w.query_text}</code>
          <p>{w.advice}</p>
          <pre className="ex">{w.example_sql}</pre>
        </div>
      ))}
    </div>
  )
}
