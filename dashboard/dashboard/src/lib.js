// Chart geometry (SVG units) and helpers shared by the components.
export const PLOT_L = 270
export const PLOT_R = 910
export const MIN_MS = 0.1
export const MAX_MS = 1000
export const ROW_GAP = 64
export const FIRST_ROW = 70

// Theme-aware color helpers
export const timeColor = (ms) => {
  if (ms >= 100) return 'var(--slow)';
  if (ms >= 10) return 'var(--warn)';
  return 'var(--fast)';
};

export const speedupColor = (before, after) => {
  if (after <= 0) return 'var(--muted)';
  const ratio = before / after;
  if (ratio >= 50) return 'var(--fast)';
  if (ratio >= 5) return 'var(--warn)';
  return 'var(--muted)';
};

export const TICKS = [
  [0.1, '0.1 ms'], [1, '1 ms'], [10, '10 ms'], [100, '100 ms'], [1000, '1 s'],
]

// Log scale, so 0.3 ms and 300 ms both stay visible on one chart.
export function xFor(ms) {
  const v = Math.max(MIN_MS, Math.min(MAX_MS, ms))
  const span = Math.log10(MAX_MS) - Math.log10(MIN_MS)
  return PLOT_L + ((Math.log10(v) - Math.log10(MIN_MS)) / span) * (PLOT_R - PLOT_L)
}

export function fmt(ms) {
  if (ms >= 100) return Math.round(ms).toLocaleString('en-US')
  if (ms >= 10) return ms.toFixed(1)
  return ms.toFixed(2)
}

export function fmtKb(kb) {
  if (kb == null) return '-'
  if (kb >= 1024) return `${(kb / 1024).toFixed(1)} MB`
  return `${Math.round(kb)} KB`
}

export function speedText(before, after) {
  const ratio = after > 0 ? before / after : 0
  if (ratio >= 10) return `${Math.round(ratio)}x faster`
  if (ratio >= 1.05) return `${ratio.toFixed(1)}x faster`
  return 'no change'
}

export function scanPill(type) {
  if (type === 'ALL') return ['Full table scan', 'bad']
  if (['ref', 'eq_ref', 'const', 'range'].includes(type)) return ['Uses an index', 'good']
  if (type) return [type, 'idle']
  return ['Not analyzed yet', 'idle']
}

// Label and colour for a recommendation, depending on how far it got.
export function recStatus(r, mode) {
  if (r.time_before_ms != null) {
    return r.result === 'rolled_back' ? ['Dropped', 'warn'] : ['Kept', 'good']
  }
  switch (r.status) {
    case 'approved': return ['Approved, waiting for test', 'idle']
    case 'rejected': return ['Rejected', 'warn']
    case 'failed': return ['Could not test', 'bad']
    default:
      return mode === 'approval' ? ['Needs your approval', 'idle'] : ['Waiting to be tested', 'idle']
  }
}

export function parseIndex(sql) {
  const m = sql.match(/CREATE INDEX (\w+) ON \w+\.(\w+)\s*\((.*)\)/)
  return m ? { name: m[1], table: m[2], cols: m[3] } : { name: '?', table: '?', cols: '?' }
}

export function formatWhen(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString('en-IN', {
    day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
  })
}

export function costText(r) {
  if (r.time_before_ms == null) return '-'
  const size = fmtKb(r.index_size_kb)
  if (r.insert_overhead_pct == null) return size
  const sign = r.insert_overhead_pct >= 0 ? '+' : ''
  return `${size}, ${sign}${Math.round(r.insert_overhead_pct)}% inserts`
}

// Turn the raw API data into everything the Overview needs.
export function summarize(recs) {
  const tested = recs
    .filter((r) => r.time_before_ms != null)
    .map((r, i) => {
      const { table, cols } = parseIndex(r.suggested_sql)
      const b = r.time_before_ms
      const a = r.time_after_ms
      const xb = +xFor(b).toFixed(1)
      const xa = +xFor(a).toFixed(1)
      return {
        ...r, table, cols, b, a,
        dropped: r.result === 'rolled_back',
        y: FIRST_ROW + i * ROW_GAP, xb, xa, dx: +(xb - xa).toFixed(1),
      }
    })

  const keptItems = tested.filter((t) => !t.dropped)
  const dropped = tested.length - keptItems.length
  let best = null
  for (const t of keptItems) {
    if (t.a > 0 && (!best || t.b / t.a > best.b / best.a)) best = t
  }

  let headline, lede
  if (!tested.length) {
    headline = 'No indexes tested yet.'
    lede = 'Press "Run tuning cycle" to test the pending recommendations. The before and after chart appears here once the first test finishes.'
  } else {
    headline = keptItems.length === tested.length
      ? `All ${tested.length} indexes were worth keeping.`
      : `${keptItems.length} of ${tested.length} indexes were worth keeping.`
    const parts = []
    parts.push(best
      ? `The best one cut a query from ${fmt(best.b)} ms to ${fmt(best.a)} ms.`
      : 'None of them saved enough time to keep.')
    if (dropped) parts.push(`${dropped} did not pay for its cost and was dropped.`)
    lede = parts.join(' ')
  }

  return {
    tested, kept: keptItems.length, dropped, headline, lede,
    bestText: best ? `${Math.round(best.b / best.a)}x` : '-',
  }
}
