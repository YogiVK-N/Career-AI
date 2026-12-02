import { useEffect, useState } from 'react'
import { api } from '../api'
import { Empty, ErrorBox, List, Loading, NeedResume, PageHeader, ResumePicker, Spinner, useAction } from '../components/ui'
import { useApp } from '../context'

export default function Reports() {
  const { resumeId } = useApp()
  const [list, setList] = useState(null)
  const [cur, setCur] = useState(null)
  const gen = useAction()
  const dl = useAction()
  const [error, setError] = useState(null)

  const load = () => api.get('/reports').then(setList).catch(setError)
  useEffect(() => { load() }, [])

  const generate = () => gen.run(async () => { const r = await api.post('/reports/generate', undefined, { resume_id: resumeId }); setCur(r); load() })
  const open = (id) => api.get(`/reports/${id}`).then(setCur).catch(setError)
  const remove = async (id) => { if (!confirm('Delete this report?')) return; await api.del(`/reports/${id}`); if (cur?.id === id) setCur(null); load() }

  if (!list) return error ? <ErrorBox error={error} /> : <Loading />
  return (
    <>
      <PageHeader title="Career Reports" subtitle="A snapshot of everything you've run so far — resume, ATS, skills, jobs, roadmap, interviews and GitHub — as a downloadable PDF."><ResumePicker /></PageHeader>
      <NeedResume>
        <div className="card flex flex-wrap items-center justify-between gap-3">
          <div className="text-sm text-slate-500">Run the other tools first for a richer report; sections without data are listed as missing.</div>
          <button className="btn" onClick={generate} disabled={gen.loading}>{gen.loading ? <Spinner label="Generating…" /> : 'Generate new report'}</button>
        </div>
        <div className="mt-3 space-y-2"><ErrorBox error={gen.error || error} /><ErrorBox error={dl.error} /></div>
        <div className="mt-6 grid gap-4 lg:grid-cols-3">
          <div className="space-y-2">
            <h2 className="font-semibold">Saved reports</h2>
            {list.length === 0 ? <Empty title="No reports yet" /> : list.map((r) => (
              <div key={r.id} className={`card flex items-center justify-between !p-3 text-sm ${cur?.id === r.id ? 'ring-2 ring-brand-500' : ''}`}>
                <button className="text-left" onClick={() => open(r.id)}><div className="font-medium">{r.title}</div><div className="text-xs text-slate-500">ATS {r.summary['ATS score (latest)']} · Quality {r.summary['Resume quality']}</div></button>
                <button className="btn-danger" onClick={() => remove(r.id)}>✕</button>
              </div>
            ))}
          </div>
          <div className="lg:col-span-2">
            {!cur ? <Empty title="Select or generate a report" /> : (
              <div className="card space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="font-semibold">{cur.title}</h2>
                  <button className="btn" disabled={dl.loading} onClick={() => dl.run(() => api.pdf(`/reports/${cur.id}/pdf`, `career-report-${cur.id}.pdf`))}>{dl.loading ? <Spinner /> : '⬇ Download PDF'}</button></div>
                <div className="grid gap-2 sm:grid-cols-2">{Object.entries(cur.summary).map(([k, v]) => <div key={k} className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800"><div className="label !mb-0">{k}</div><div className="text-lg font-bold">{v}</div></div>)}</div>
                <div><h3 className="mb-2 font-semibold">Personalised improvement plan</h3><List items={cur.improvement_plan} icon="→" /></div>
                {cur.skill_gap && <div><h3 className="mb-1 font-semibold">Skill gap — {cur.skill_gap.target}</h3><div className="text-sm">Match {cur.skill_gap.match_percentage}% · Missing: {cur.skill_gap.missing_skills.slice(0, 8).map((m) => m.skill).join(', ') || 'none'}</div></div>}
                {cur.jobs && <div><h3 className="mb-1 font-semibold">Top job matches (demo data)</h3><List items={cur.jobs.slice(0, 5).map((j) => `${j.title} — ${j.company} (${j.match_score}%)`)} /></div>}
                {cur.missing_sections.length > 0 && <p className="text-xs text-amber-600">Not included yet (no data): {cur.missing_sections.join(', ')}</p>}
              </div>
            )}
          </div>
        </div>
      </NeedResume>
    </>
  )
}
