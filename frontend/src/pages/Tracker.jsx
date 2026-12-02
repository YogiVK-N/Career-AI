import { useEffect, useState } from 'react'
import { api } from '../api'
import { Empty, ErrorBox, Field, Loading, PageHeader, useAction } from '../components/ui'

const STATUSES = ['saved', 'applied', 'interview', 'offer', 'rejected', 'withdrawn']
const COLOR = { saved: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300', applied: 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300', interview: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300', offer: 'bg-green-100 text-green-800 dark:bg-green-950 dark:text-green-300', rejected: 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300', withdrawn: 'bg-slate-200 text-slate-600 dark:bg-slate-800' }
const BLANK = { company: '', role: '', status: 'applied', job_url: '', notes: '', applied_date: '', interview_date: '', follow_up_date: '' }

export default function Tracker() {
  const [items, setItems] = useState(null)
  const [stats, setStats] = useState(null)
  const [rem, setRem] = useState([])
  const [form, setForm] = useState(null) // null = closed; object = add/edit
  const [filter, setFilter] = useState('all')
  const { loading, error, run } = useAction()

  const load = async () => { const [i, s, r] = await Promise.all([api.get('/tracker'), api.get('/tracker/stats'), api.get('/tracker/reminders')]); setItems(i); setStats(s); setRem(r) }
  useEffect(() => { run(load) }, []) // eslint-disable-line

  const clean = (f) => Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v === '' && k.endsWith('_date') ? null : v]).filter(([k]) => k !== 'id'))
  const save = (e) => { e.preventDefault(); run(async () => { form.id ? await api.patch(`/tracker/${form.id}`, clean(form)) : await api.post('/tracker', clean(form)); setForm(null); await load() }) }
  const setStatus = (a, status) => run(async () => { await api.patch(`/tracker/${a.id}`, { status }); await load() })
  const remove = (a) => confirm(`Delete ${a.company} — ${a.role}?`) && run(async () => { await api.del(`/tracker/${a.id}`); await load() })
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  if (!items) return error ? <ErrorBox error={error} /> : <Loading />
  const shown = filter === 'all' ? items : items.filter((i) => i.status === filter)

  return (
    <>
      <PageHeader title="Job Application Tracker" subtitle="Track applications, interview dates and follow-ups. Reminders are shown in-app; nothing is emailed or submitted for you.">
        <button className="btn" onClick={() => setForm({ ...BLANK })}>+ Add application</button>
      </PageHeader>
      <ErrorBox error={error} />
      {stats && (
        <div className="mb-4 grid gap-3 sm:grid-cols-4">
          <div className="card"><div className="label">Total</div><div className="text-2xl font-bold">{stats.total}</div></div>
          <div className="card"><div className="label">Applied</div><div className="text-2xl font-bold">{stats.applied}</div></div>
          <div className="card"><div className="label">Interview rate</div><div className="text-2xl font-bold">{stats.interview_rate_pct}%</div></div>
          <div className="card"><div className="label">Offer rate</div><div className="text-2xl font-bold">{stats.offer_rate_pct}%</div></div>
        </div>
      )}
      {rem.length > 0 && (
        <div className="card mb-4 border-amber-300 bg-amber-50 dark:border-amber-700 dark:bg-amber-950/40"><h3 className="mb-2 font-semibold">🔔 Reminders</h3>
          <ul className="space-y-1 text-sm">{rem.map((r, i) => <li key={i}>{r.type === 'interview' ? 'Interview' : 'Follow up'} with <b>{r.company}</b> ({r.role}) — <span className={r.overdue ? 'font-semibold text-red-600' : ''}>{r.date}{r.overdue ? ' (overdue)' : ''}</span></li>)}</ul></div>
      )}
      <div className="mb-3 flex flex-wrap gap-1">{['all', ...STATUSES].map((s) => <button key={s} onClick={() => setFilter(s)} className={`rounded-full px-3 py-1 text-xs font-medium capitalize ${filter === s ? 'bg-brand-600 text-white' : 'bg-slate-100 dark:bg-slate-800'}`}>{s}{s !== 'all' && stats ? ` (${stats.by_status[s]})` : ''}</button>)}</div>

      {shown.length === 0 ? <Empty title="No applications here" hint="Add one manually or save a job from Job Recommendations." /> : (
        <div className="space-y-2">{shown.map((a) => (
          <div key={a.id} className="card flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0"><div className="font-semibold">{a.role} <span className="font-normal text-slate-500">at {a.company}</span></div>
              <div className="text-xs text-slate-500">{[a.applied_date && `Applied ${a.applied_date}`, a.interview_date && `Interview ${a.interview_date}`, a.follow_up_date && `Follow-up ${a.follow_up_date}`].filter(Boolean).join(' · ') || 'No dates set'}</div>
              {a.notes && <div className="mt-1 text-sm text-slate-600 dark:text-slate-400">{a.notes}</div>}
              {a.job_url && <a className="text-xs text-brand-600" href={a.job_url} target="_blank" rel="noopener noreferrer">Job link ↗</a>}</div>
            <div className="flex items-center gap-2">
              <select aria-label="Status" className={`rounded-full border-0 px-3 py-1 text-xs font-medium capitalize ${COLOR[a.status]}`} value={a.status} onChange={(e) => setStatus(a, e.target.value)}>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select>
              <button className="btn-ghost !px-2 !py-1 text-xs" onClick={() => setForm({ ...BLANK, ...Object.fromEntries(Object.entries(a).map(([k, v]) => [k, v ?? ''])) })}>Edit</button>
              <button className="btn-danger" onClick={() => remove(a)}>Delete</button>
            </div>
          </div>
        ))}</div>
      )}

      {form && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" onClick={() => setForm(null)}>
          <form onSubmit={save} onClick={(e) => e.stopPropagation()} className="card max-h-[90vh] w-full max-w-lg space-y-3 overflow-y-auto">
            <h2 className="text-lg font-semibold">{form.id ? 'Edit' : 'Add'} application</h2>
            <div className="grid gap-3 sm:grid-cols-2"><Field label="Company"><input required className="input" value={form.company} onChange={set('company')} /></Field><Field label="Role"><input required className="input" value={form.role} onChange={set('role')} /></Field></div>
            <div className="grid gap-3 sm:grid-cols-2"><Field label="Status"><select className="input" value={form.status} onChange={set('status')}>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select></Field><Field label="Job link"><input className="input" value={form.job_url} onChange={set('job_url')} /></Field></div>
            <div className="grid gap-3 sm:grid-cols-3"><Field label="Applied"><input type="date" className="input" value={form.applied_date} onChange={set('applied_date')} /></Field><Field label="Interview"><input type="date" className="input" value={form.interview_date} onChange={set('interview_date')} /></Field><Field label="Follow-up"><input type="date" className="input" value={form.follow_up_date} onChange={set('follow_up_date')} /></Field></div>
            <Field label="Notes"><textarea className="input" rows={3} value={form.notes} onChange={set('notes')} /></Field>
            <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setForm(null)}>Cancel</button><button className="btn" disabled={loading}>Save</button></div>
          </form>
        </div>
      )}
    </>
  )
}
