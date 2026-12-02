import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useApp } from '../context'

export function Spinner({ label }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-slate-500">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-brand-600" />
      {label}
    </span>
  )
}

export function Loading({ label = 'Working…' }) {
  return <div className="card flex items-center justify-center py-12"><Spinner label={label} /></div>
}

export function ErrorBox({ error }) {
  if (!error) return null
  const msg = error.message || String(error)
  const llm = error.status === 503
  return (
    <div role="alert" className={`rounded-xl border p-3 text-sm ${llm ? 'border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-200' : 'border-red-300 bg-red-50 text-red-800 dark:border-red-800 dark:bg-red-950 dark:text-red-200'}`}>
      {llm && <b>AI not configured. </b>}{msg}
    </div>
  )
}

export function Empty({ title, hint, action }) {
  return (
    <div className="card flex flex-col items-center gap-2 py-12 text-center">
      <div className="text-4xl">🗂️</div>
      <div className="font-semibold">{title}</div>
      {hint && <div className="max-w-md text-sm text-slate-500">{hint}</div>}
      {action}
    </div>
  )
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="h1">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-sm text-slate-500">{subtitle}</p>}
      </div>
      {children}
    </div>
  )
}

export function Field({ label, children }) {
  return <label className="block"><span className="label">{label}</span>{children}</label>
}

export function ScoreRing({ value, max = 100, size = 120, label }) {
  const pct = Math.max(0, Math.min(1, value / max))
  const r = size / 2 - 8
  const c = 2 * Math.PI * r
  const color = pct >= 0.75 ? '#16a34a' : pct >= 0.55 ? '#d97706' : '#dc2626'
  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} stroke="currentColor" className="text-slate-200 dark:text-slate-800" strokeWidth="8" fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth="8" fill="none" strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - pct)} style={{ transition: 'stroke-dashoffset .6s' }} />
      </svg>
      <div className="absolute text-center">
        <div className="text-2xl font-bold">{Math.round(value)}</div>
        {label && <div className="text-[10px] uppercase tracking-wide text-slate-500">{label}</div>}
      </div>
    </div>
  )
}

export function Bar({ value, max = 100, color = 'bg-brand-600' }) {
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
      <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.min(100, (100 * value) / max)}%` }} />
    </div>
  )
}

export function Chips({ items, tone }) {
  const t = { good: 'bg-green-100 text-green-800 dark:bg-green-950 dark:text-green-300', bad: 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300', warn: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300' }[tone] || ''
  if (!items?.length) return <span className="text-sm text-slate-400">None</span>
  return <div className="flex flex-wrap gap-1.5">{items.map((s) => <span key={s} className={`chip ${t}`}>{s}</span>)}</div>
}

export function List({ items, icon = '•' }) {
  if (!items?.length) return <div className="text-sm text-slate-400">None</div>
  return <ul className="space-y-1.5 text-sm">{items.map((s, i) => <li key={i} className="flex gap-2"><span className="text-brand-600">{icon}</span><span>{s}</span></li>)}</ul>
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="mb-4 flex gap-1 rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
      {tabs.map((t) => (
        <button key={t.value} onClick={() => onChange(t.value)} className={`flex-1 rounded-lg px-3 py-1.5 text-sm font-medium transition ${value === t.value ? 'bg-white shadow dark:bg-slate-900' : 'text-slate-500'}`}>{t.label}</button>
      ))}
    </div>
  )
}

/** Banner shown when the page needs an uploaded resume. */
export function NeedResume({ children }) {
  const { resume } = useApp()
  if (resume) return children
  return <Empty title="Upload a resume first" hint="This feature analyses your resume. Upload a PDF or DOCX to get started." action={<Link to="/app/resume" className="btn mt-2">Upload resume</Link>} />
}

export function ResumePicker() {
  const { resumes, resumeId, setResumeId } = useApp()
  if (resumes.length < 2) return resumes[0] ? <span className="chip">Resume: {resumes[0].filename}</span> : null
  return (
    <select aria-label="Active resume" className="input !w-auto" value={resumeId || ''} onChange={(e) => setResumeId(Number(e.target.value))}>
      {resumes.map((r) => <option key={r.id} value={r.id}>{r.filename}</option>)}
    </select>
  )
}

/** Run an async action with loading + error state. */
export function useAction() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const run = async (fn) => {
    setLoading(true)
    setError(null)
    try { return await fn() } catch (e) { setError(e); return undefined } finally { setLoading(false) }
  }
  return { loading, error, run, setError }
}

/** Job description input: paste text or choose a saved one. */
export function JDInput({ value, onChange, rows = 8 }) {
  return (
    <Field label="Job description">
      <textarea className="input" rows={rows} value={value} onChange={(e) => onChange(e.target.value)} placeholder="Paste the full job description here…" />
    </Field>
  )
}
