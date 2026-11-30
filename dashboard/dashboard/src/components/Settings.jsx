import { useState, useEffect } from 'react'

const FIELDS = [
  ['slow_ms', 'Slow query threshold', 'ms', 'A query averaging more than this counts as slow.'],
  ['min_improvement_pct', 'Minimum improvement to keep an index', '%', 'The query must get at least this much faster.'],
  ['min_gain_ms', 'Minimum time saved', 'ms', 'Ignores tiny gains that are only timing noise.'],
  ['max_insert_overhead_pct', 'Maximum insert slowdown', '%', 'Drop the index if inserts into the table would slow down by more than this.'],
]

const ACCENT_COLORS = [
  { name: 'teal', value: '#12907B' },
  { name: 'blue', value: '#3C4796' },
  { name: 'purple', value: '#7B5EA7' },
  { name: 'orange', value: '#C98A1B' },
  { name: 'coral', value: '#E2574C' },
]

export default function Settings({ settings, onSave, handleThemeChange, handleAccentChange, theme, accentColor }) {
  const [form, setForm] = useState(settings)
  const [message, setMessage] = useState(null)

  const set = (key, value) => { setForm({ ...form, [key]: value }); setMessage(null) }

  async function save(e) {
    e.preventDefault()
    const res = await onSave(form)
    setMessage(res.ok
      ? { ok: true, text: 'Saved. The next tuning cycle will use these values.' }
      : { ok: false, text: (res.json && res.json.error) || 'Could not save.' })
  }

  return (
    <form className="form" onSubmit={save}>
      <div className="modes" role="radiogroup" aria-label="Tuning mode">
        <label className={`mode ${form.mode === 'auto' ? 'on' : ''}`}>
          <input type="radio" name="mode" checked={form.mode === 'auto'} onChange={() => set('mode', 'auto')} />
          <span><b>Automatic</b><br /><span className="small">The tuner tests and keeps indexes by itself. Best for the demo.</span></span>
        </label>
        <label className={`mode ${form.mode === 'approval' ? 'on' : ''}`}>
          <input type="radio" name="mode" checked={form.mode === 'approval'} onChange={() => set('mode', 'approval')} />
          <span><b>Ask me first</b><br /><span className="small">Every recommendation waits for your Approve or Reject. Only approved indexes are built and tested.</span></span>
        </label>
      </div>

      <div className="modes" role="radiogroup" aria-label="Theme">
        <label className={`mode ${theme === 'light' ? 'on' : ''}`}>
          <input type="radio" name="theme" checked={theme === 'light'} onChange={() => handleThemeChange('light')} />
          <span><b>Light</b><br /><span className="small">Use light theme</span></span>
        </label>
        <label className={`mode ${theme === 'dark' ? 'on' : ''}`}>
          <input type="radio" name="theme" checked={theme === 'dark'} onChange={() => handleThemeChange('dark')} />
          <span><b>Dark</b><br /><span className="small">Use dark theme</span></span>
        </label>
        <label className={`mode ${theme === 'system' ? 'on' : ''}`}>
          <input type="radio" name="theme" checked={theme === 'system'} onChange={() => handleThemeChange('system')} />
          <span><b>System</b><br /><span className="small">Follow your computer's theme setting</span></span>
        </label>
      </div>

      <div className="modes" role="radiogroup" aria-label="Accent color">
        <label className="mode"><b>Accent color</b><span className="small block">Pick a color that will be used for highlights, buttons, and the sidebar.</span></label>
        <div className="accent-colors" style={{ display: 'flex', gap: '10px', marginTop: '8px' }}>
          {ACCENT_COLORS.map(color => (
            <button
              key={color.name}
              type="button"
              className={`accent-swatch ${accentColor === color.value ? 'active' : ''}`}
              style={{ backgroundColor: color.value }}
              aria-pressed={accentColor === color.value ? 'true' : 'false'}
              aria-label={`Select ${color.name} accent color`}
              onClick={() => handleAccentChange(color.value)}
            />
          ))}
        </div>
      </div>

      {FIELDS.map(([key, label, unit, help]) => (
        <div className="field" key={key}>
          <div><label htmlFor={key}><b>{label}</b></label><span className="small block">{help}</span></div>
          <div className="inputwrap">
            <input id={key} type="number" step="any" value={form[key]}
                   onChange={(e) => set(key, e.target.value)} required />
            <span className="small">{unit}</span>
          </div>
        </div>
      ))}

      <div className="actions" style={{ marginTop: 18, alignItems: 'center' }}>
        <button className="btn primary" type="submit">Save settings</button>
        {message && <span className={message.ok ? 'okmsg' : 'errmsg'} role="status">{message.text}</span>}
      </div>
    </form>
  )
}