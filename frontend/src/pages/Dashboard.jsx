import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { ErrorBox, Loading, PageHeader, ScoreRing } from '../components/ui'
import { useApp } from '../context'

export default function Dashboard() {
  const { user, resume } = useApp()
  const [d, setD] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    Promise.all([
      api.get('/tracker/stats'),
      api.get('/tracker/reminders'),
      api.get('/ats/history'),
      api.get('/roadmap'),
      api.get('/interview'),
      api.get('/github/latest'),
    ]).then(([stats, reminders, ats, roadmaps, interviews, gh]) => setD({ stats, reminders, ats, roadmaps, interviews, gh })).catch(setError)
  }, [])

  if (error) return <ErrorBox error={error} />
  if (!d) return <Loading label="Loading dashboard…" />
  const q = resume?.profile
  const lastAts = d.ats[0]
  const done = d.interviews.filter((i) => i.finished)
  const avgInt = done.length ? Math.round(done.reduce((a, b) => a + b.score, 0) / done.length) : null
  const chart = Object.entries(d.stats.by_status).map(([status, count]) => ({ status, count }))

  return (
    <>
      <PageHeader title={`Hello, ${user.full_name?.split(' ')[0] || 'there'} 👋`} subtitle="Your career progress at a glance." />
      {!resume && (
        <div className="card mb-6 flex flex-wrap items-center justify-between gap-3 border-brand-500/40 bg-brand-50 dark:bg-brand-600/10">
          <div><b>Start here:</b> upload your resume to unlock ATS checks, job matches, skill gaps and more.</div>
          <Link to="/app/resume" className="btn">Upload resume</Link>
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat title="Skills detected" value={q?.skills?.length ?? '—'} to="/app/resume" />
        <Stat title="Latest ATS score" value={lastAts ? Math.round(lastAts.score) : '—'} to="/app/ats" ring={lastAts?.score} />
        <Stat title="Mock interview avg" value={avgInt ?? '—'} to="/app/interview" ring={avgInt} />
        <Stat title="GitHub portfolio" value={d.gh?.portfolio_score ?? '—'} to="/app/github" ring={d.gh?.portfolio_score} />
      </div>
      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <div className="card lg:col-span-2">
          <div className="mb-3 flex items-center justify-between"><h2 className="font-semibold">Applications ({d.stats.total})</h2><Link to="/app/tracker" className="text-sm text-brand-600">Open tracker →</Link></div>
          {d.stats.total === 0 ? <div className="py-10 text-center text-sm text-slate-500">No applications tracked yet.</div> : (
            <div className="h-56"><ResponsiveContainer><BarChart data={chart}><CartesianGrid strokeDasharray="3 3" opacity={0.3} /><XAxis dataKey="status" fontSize={12} /><YAxis allowDecimals={false} fontSize={12} /><Tooltip /><Bar dataKey="count" fill="#6366f1" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div>
          )}
        </div>
        <div className="card">
          <h2 className="mb-3 font-semibold">Reminders (7 days)</h2>
          {d.reminders.length === 0 ? <div className="py-6 text-sm text-slate-500">Nothing due. 🎉</div> : (
            <ul className="space-y-2 text-sm">{d.reminders.map((r, i) => (
              <li key={i} className="flex justify-between gap-2"><span>{r.type === 'interview' ? '🎤' : '🔔'} {r.company} — {r.role}</span><span className={r.overdue ? 'font-medium text-red-600' : 'text-slate-500'}>{r.date}</span></li>
            ))}</ul>
          )}
        </div>
      </div>
      <div className="card mt-6">
        <h2 className="mb-3 font-semibold">Active roadmaps</h2>
        {d.roadmaps.length === 0 ? <div className="text-sm text-slate-500">No roadmap yet. <Link to="/app/roadmap" className="text-brand-600">Generate one →</Link></div> : (
          <div className="space-y-3">{d.roadmaps.slice(0, 3).map((r) => (
            <Link key={r.id} to="/app/roadmap" className="block"><div className="flex justify-between text-sm"><span>{r.target} · {r.days} days</span><span>{r.progress_pct}%</span></div><div className="mt-1 h-2 rounded-full bg-slate-200 dark:bg-slate-800"><div className="h-2 rounded-full bg-brand-600" style={{ width: `${r.progress_pct}%` }} /></div></Link>
          ))}</div>
        )}
      </div>
    </>
  )
}

function Stat({ title, value, to, ring }) {
  return (
    <Link to={to} className="card flex items-center justify-between transition hover:shadow-md">
      <div><div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</div><div className="mt-1 text-3xl font-bold">{value}</div></div>
      {ring != null && <ScoreRing value={ring} size={64} />}
    </Link>
  )
}
