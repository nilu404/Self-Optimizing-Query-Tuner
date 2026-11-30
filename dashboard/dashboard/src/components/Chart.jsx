import { useEffect, useState } from 'react'
import { TICKS, xFor, fmt } from '../lib'

function lastPlayed() {
  try { return Number(sessionStorage.getItem('tunerPlayKey') || 0) } catch { return 0 }
}

// Log-scale "dumbbell" chart: red dot = before the index, green dot = after.
export default function Chart({ tested, playKey }) {
  const [playing, setPlaying] = useState(() => playKey > lastPlayed())

  useEffect(() => {
    if (!playing) return undefined
    try { sessionStorage.setItem('tunerPlayKey', String(playKey)) } catch { /* ignore */ }
    const t = setTimeout(() => setPlaying(false), 3600)
    return () => clearTimeout(t)
  }, [playing, playKey])

  const height = 70 + Math.max(tested.length, 1) * 64 - 20

  return (
    <div className={`chartbox ${playing ? 'playing' : ''}`}>
      <svg className="chart" viewBox={`0 0 980 ${height}`} role="img" aria-labelledby="ct cd">
        <title id="ct">Query time before and after each index</title>
        <desc id="cd">Each row is one tested index. The left dot is the query time before the index and the right-hand end of the line is the time after, on a log scale from 0.1 milliseconds to 1 second.</desc>

        {TICKS.map(([v, label]) => (
          <g key={v}>
            <line className="grid" x1={xFor(v)} x2={xFor(v)} y1="44" y2={height - 8} />
            <text className="ax" x={xFor(v)} y="30">{label}</text>
          </g>
        ))}

        {tested.map((r, i) => (
          <g key={r.rec_id} style={{ '--i': i }}>
            <text className="rl" x="0" y={r.y - 2}>{r.cols}</text>
            <text className="rs" x="0" y={r.y + 16}>index on {r.table}</text>
            <path className="drawline" pathLength="1" d={`M${r.xb} ${r.y} L${r.xa} ${r.y}`} />
            <circle className="beforedot" cx={r.xb} cy={r.y} r="7" />
            <circle className={`afterdot ${r.dropped ? 'dropped' : ''}`} cx={r.xa} cy={r.y} r="7"
                    style={{ '--dx': `${r.dx}px` }} />
            <text className="val" x={r.xb + 14} y={r.y + 4}>{fmt(r.b)} ms</text>
            <text className="val va" x={r.xa - 14} y={r.y + 4} textAnchor="end">
              {fmt(r.a)} ms{r.dropped ? ', dropped' : ''}
            </text>
          </g>
        ))}
      </svg>
    </div>
  )
}
