import { fmtKb } from '../lib'

export default function Cleanup({ cleanup, onAction }) {
  if (!cleanup.length) {
    return <p className="empty">Nothing to clean up. Every index is in use and none duplicates another.</p>
  }
  return (
    <div className="tablewrap">
      <table>
        <thead><tr><th>Index</th><th>Why it is suggested</th><th className="num">Disk size</th><th>Action</th></tr></thead>
        <tbody>
          {cleanup.map((c) => (
            <tr key={c.cs_id}>
              <td>
                <span className="idx">{c.index_name}</span> <span className="small">on {c.table_name}</span>
                <span className={`pill ${c.reason === 'redundant' ? 'warn' : 'idle'}`} style={{ marginLeft: 8 }}>{c.reason}</span>
                <code className="sql">{c.drop_sql}</code>
              </td>
              <td>{c.detail}</td>
              <td className="num">{fmtKb(c.size_kb)}</td>
              <td>
                <div className="rowbtns">
                  <button className="btn small danger"
                    onClick={() => { if (window.confirm(`Drop index ${c.index_name}?`)) onAction(c.cs_id, 'drop') }}>
                    Drop index
                  </button>
                  <button className="btn small" onClick={() => onAction(c.cs_id, 'dismiss')}>Keep it</button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
