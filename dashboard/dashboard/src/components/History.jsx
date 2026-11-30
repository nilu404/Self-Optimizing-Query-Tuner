import { fmt, fmtKb } from '../lib'

const W = 900
const H = 300
const L = 64
const R = 24
const T = 20
const B = 42

// Average time of all captured queries at each snapshot, on a log scale.
export default function History({ history }) {
  if (!history.length) {
    return <p className="empty">No history yet. Every tuning cycle records two points: one before the tuner acts and one after.</p>
  }
  const vals = history.map((h) => Math.max(h.avg_ms, 0.05))
  let lo = 10 ** Math.floor(Math.log10(Math.min(...vals)))
  let hi = 10 ** Math.ceil(Math.log10(Math.max(...vals)))
  if (hi <= lo) hi = lo * 10
  const span = Math.log10(hi) - Math.log10(lo)
  const y = (v) => T + (1 - (Math.log10(v) - Math.log10(lo)) / span) * (H - T - B)
  const x = (i) => (history.length === 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (history.length - 1))

  const ticks = []
  for (let p = Math.log10(lo); p <= Math.log10(hi) + 0.001; p += 1) ticks.push(10 ** Math.round(p))
  const path = history.map((h, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(vals[i]).toFixed(1)}`).join(' ')
  const showLabels = history.length <= 14
  const time = (iso) => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })

  return (
    <>
      <div className="legend">
        <span><i className="dot slow" />Before the tuner acted</span>
        <span><i className="dot fast" />After the tuner acted</span>
      </div>
      <div className="chartbox">
        <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-labelledby="ht hd">
          <title id="ht">Average query time at each snapshot</title>
          <desc id="hd">Line chart on a log scale. Each tuning cycle adds a point before and a point after the tuner acts.</desc>
          {ticks.map((v) => (
            <g key={v}>
              <line className="grid" x1={L} x2={W - R} y1={y(v)} y2={y(v)} />
              <text className="ax" x={L - 10} y={y(v) + 4} style={{ textAnchor: 'end' }}>{v >= 1000 ? `${v / 1000} s` : `${v} ms`}</text>
            </g>
          ))}
          <path d={path} fill="none" stroke="var(--line)" strokeWidth="3" strokeLinejoin="round" />
          {history.map((h, i) => (
            <g key={h.snap_id}>
              <circle cx={x(i)} cy={y(vals[i])} r="7" fill={h.label === 'after' ? 'var(--fast)' : 'var(--slow)'} />
              {showLabels && <text className="val" x={x(i)} y={y(vals[i]) - 13} textAnchor="middle">{fmt(h.avg_ms)}</text>}
              {showLabels && <text className="ax" x={x(i)} y={H - 16}>{time(h.taken_at)}</text>}
            </g>
          ))}
        </svg>
      </div>

      <div className="tablewrap" style={{ marginTop: 16 }}>
        <table>
          <thead><tr><th>Time</th><th>Point</th><th className="num">Average query</th><th className="num">Slowest query</th><th className="num">Extra indexes</th><th className="num">Index size</th></tr></thead>
          <tbody>
            {[...history].reverse().map((h) => (
              <tr key={h.snap_id}>
                <td>{new Date(h.taken_at).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' })}</td>
                <td><span className={`pill ${h.label === 'after' ? 'good' : 'bad'}`}>{h.label}</span></td>
                <td className="num">{fmt(h.avg_ms)} ms</td>
                <td className="num">{fmt(h.max_ms)} ms</td>
                <td className="num">{h.live_indexes}</td>
                <td className="num">{fmtKb(h.index_kb)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
