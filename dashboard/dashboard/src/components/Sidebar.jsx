const Icon = ({ children }) => (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
       strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
)

export default function Sidebar({ view, counts, updated, online, onReplay }) {
  const items = [
    ['overview', 'Overview', null,
      <><rect x="3" y="3" width="7.5" height="7.5" rx="1.5" /><rect x="13.5" y="3" width="7.5" height="7.5" rx="1.5" /><rect x="3" y="13.5" width="7.5" height="7.5" rx="1.5" /><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.5" /></>],
    ['slow', 'Slow queries', counts.slow,
      <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>],
    ['recs', 'Recommendations', counts.recs, <path d="M4 6h16M4 12h16M4 18h10" />],
    ['rewrites', 'Query rewrites', counts.rewrites, <path d="M4 20h4L19 9l-4-4L4 16v4zM13 7l4 4" />],
    ['cleanup', 'Index cleanup', counts.cleanup,
      <><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" /></>],
    ['history', 'History', null, <path d="M3 17l5-6 4 3 8-9M3 21h18" />],
    ['indexes', 'Live indexes', counts.indexes,
      <><path d="M12 3l9 5-9 5-9-5 9-5z" /><path d="M3 13l9 5 9-5" /></>],
    ['settings', 'Settings', null,
      <><circle cx="12" cy="12" r="3" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2" /></>],
  ]
  return (
    <aside className="side">
      <div className="logo">
        <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true">
          <rect x="4" y="3" width="10" height="28" rx="3" fill="var(--slow)" />
          <rect x="20" y="22" width="10" height="9" rx="3" fill="var(--fast)" />
        </svg>
        <div><b>Query Tuner</b><small>MySQL, self-optimizing</small></div>
      </div>

      <nav className="nav" aria-label="Sections">
        {items.map(([id, label, count, icon]) => (
          <a key={id} href={`#${id}`} className={view === id ? 'active' : ''}
             aria-current={view === id ? 'page' : undefined}>
            <Icon>{icon}</Icon>
            {label}
            {count != null && count > 0 && <span className="badge">{count}</span>}
          </a>
        ))}
      </nav>

      <div className="sidefoot">
        <strong>shop_db</strong> on localhost<br />
        <span className={`live ${online ? '' : 'off'}`} />
        {online ? 'Live, refreshes every 5 seconds' : 'API not reachable'}<br />
        {updated && <>Updated {updated.toLocaleTimeString('en-GB')}<br /></>}
        <button className="linkbtn" type="button" onClick={onReplay}>Replay animation</button>
      </div>
    </aside>
  )
}
