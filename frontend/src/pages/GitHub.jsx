import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { Empty, ErrorBox, List, PageHeader, ScoreRing, Spinner, useAction } from '../components/ui'
import { useApp } from '../context'

export default function GitHub() {
  const { user } = useApp()
  const [name, setName] = useState(user.github_username || '')
  const [d, setD] = useState(null)
  const { loading, error, run } = useAction()
  useEffect(() => { api.get('/github/latest').then((x) => { if (x) { setD(x); setName(x.username) } }).catch(() => {}) }, [])
  const analyse = () => run(async () => setD(await api.post('/github/analyze', { username: name.trim() })))

  const langs = d ? Object.entries(d.languages).map(([language, repos]) => ({ language, repos })) : []
  return (
    <>
      <PageHeader title="GitHub Profile Analyzer" subtitle="Enter a public GitHub username to review repositories, languages, README quality and activity." />
      <form className="card flex gap-3" onSubmit={(e) => { e.preventDefault(); analyse() }}>
        <input className="input" placeholder="GitHub username" value={name} onChange={(e) => setName(e.target.value)} />
        <button className="btn shrink-0" disabled={loading || !name.trim()}>{loading ? <Spinner label="Analysing…" /> : 'Analyse'}</button>
      </form>
      <div className="mt-3"><ErrorBox error={error} /></div>
      {!d ? <div className="mt-6"><Empty title="No analysis yet" hint="Public data only — no GitHub login required." /></div> : (
        <div className="mt-6 grid gap-4 lg:grid-cols-3">
          <div className="card flex flex-col items-center gap-2"><ScoreRing value={d.portfolio_score} size={140} label="portfolio" />
            <a className="font-semibold text-brand-600" href={d.profile_url} target="_blank" rel="noopener noreferrer">@{d.username} ↗</a>
            <div className="text-center text-sm text-slate-500">{d.bio}</div>
            <div className="grid w-full grid-cols-3 gap-2 pt-2 text-center text-sm"><div><b>{d.original_repos}</b><div className="text-xs text-slate-500">repos</div></div><div><b>{d.total_stars}</b><div className="text-xs text-slate-500">stars</div></div><div><b>{d.recently_active_repos}</b><div className="text-xs text-slate-500">active 90d</div></div></div>
          </div>
          <div className="card lg:col-span-2"><h3 className="mb-2 font-semibold">Languages (by repo count)</h3>
            {langs.length ? <div className="h-48"><ResponsiveContainer><BarChart data={langs}><CartesianGrid strokeDasharray="3 3" opacity={0.3} /><XAxis dataKey="language" fontSize={12} /><YAxis allowDecimals={false} fontSize={12} /><Tooltip /><Bar dataKey="repos" fill="#6366f1" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div> : <div className="text-sm text-slate-500">No language data.</div>}
          </div>
          <div className="card lg:col-span-2"><h3 className="mb-2 font-semibold">README review (latest {d.readme_review.length} repos)</h3>
            <div className="space-y-1 text-sm">{d.readme_review.map((r) => <div key={r.repo} className="flex justify-between"><span>{r.repo}</span><span className={r.quality === 'good' ? 'text-green-600' : r.quality === 'short' ? 'text-amber-600' : 'text-red-600'}>{r.quality}{r.readme_bytes ? ` (${r.readme_bytes} B)` : ''}</span></div>)}</div>
            <p className="mt-2 text-xs text-slate-500">{d.note}</p></div>
          <div className="card"><h3 className="mb-2 font-semibold">Portfolio suggestions</h3><List items={d.suggestions} icon="→" /></div>
          <div className="card lg:col-span-3"><h3 className="mb-2 font-semibold">Top repositories</h3>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{d.top_repos.map((r) => (
              <a key={r.name} href={r.url} target="_blank" rel="noopener noreferrer" className="rounded-lg border border-slate-200 p-3 text-sm hover:border-brand-500 dark:border-slate-800"><b>{r.name}</b><div className="text-xs text-slate-500">{r.language || '—'} · ★ {r.stars} · pushed {r.last_push_days_ago}d ago</div><div className="mt-1 text-slate-600 dark:text-slate-400">{r.description || <i>no description</i>}</div></a>
            ))}</div></div>
        </div>
      )}
    </>
  )
}
