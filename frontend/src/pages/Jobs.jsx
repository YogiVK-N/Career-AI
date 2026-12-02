import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import { Bar, Chips, Empty, ErrorBox, Loading, NeedResume, PageHeader, ResumePicker, useAction } from '../components/ui'
import { useApp } from '../context'

/**
 * Builds a LinkedIn job-search link (opens LinkedIn's own results page; nothing is scraped).
 *   f_TPR=r604800  -> posted in the past week (604800 s)
 *   f_E            -> experience: 1 Internship, 2 Entry level, 3 Associate, 4 Mid-Senior
 *   f_JT           -> job type: I Internship, F Full-time
 *   f_WT=2         -> remote
 *   sortBy=DD      -> most recent first
 */
export function linkedinJobsUrl({ keywords, location = '', experience = '', jobType = '' }) {
  const p = new URLSearchParams()
  p.set('keywords', keywords || '')
  const isRemote = /remote|anywhere|worldwide/i.test(location)
  if (location && !isRemote) p.set('location', location)
  if (isRemote) p.set('f_WT', '2')
  p.set('f_TPR', 'r604800') // past week
  p.set('sortBy', 'DD') // most recent
  const levels = { internship: '1', fresher: '2', junior: '2,3', mid: '4' }
  if (jobType === 'internship') p.set('f_E', '1')
  else if (levels[experience]) p.set('f_E', levels[experience])
  if (jobType === 'internship') p.set('f_JT', 'I')
  else if (jobType === 'full-time') p.set('f_JT', 'F')
  return `https://www.linkedin.com/jobs/search/?${p.toString()}`
}

export default function Jobs() {
  const { resumeId, user } = useApp()
  const nav = useNavigate()
  const [f, setF] = useState({ location: user.location || '', experience: user.experience_level || '', role: '', min_salary_lpa: '', job_type: '', live: false })
  const [data, setData] = useState(null)
  const { loading, error, run } = useAction()
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  const search = () => run(async () => setData(await api.get('/jobs/recommend', { resume_id: resumeId, ...f, live: f.live ? 'true' : '' })))
  useEffect(() => { if (resumeId) search() }, [resumeId]) // eslint-disable-line

  const track = (j) => run(async () => {
    await api.post('/tracker', { company: j.company, role: j.title, status: 'saved', job_url: j.apply_url || '' })
    nav('/app/tracker')
  })

  // LinkedIn role used for the top "this week" link: typed keyword > profile target role
  const liRole = f.role.trim() || user.target_role || ''

  return (
    <>
      <PageHeader title="Job & Internship Recommendations" subtitle="Ranked by the share of required skills you already have."><ResumePicker /></PageHeader>
      <NeedResume>
        {/* LinkedIn: jobs posted this week for a role */}
        <div className="card mb-4 flex flex-wrap items-center justify-between gap-3 border-sky-300 bg-sky-50 dark:border-sky-800 dark:bg-sky-950/40">
          <div className="min-w-0 text-sm">
            <div className="font-semibold">🔗 See real openings on LinkedIn — posted this week</div>
            <div className="text-slate-600 dark:text-slate-400">
              {liRole ? <>Role: <b>{liRole}</b>{f.location && <> · Location: <b>{f.location}</b></>}</> : 'Type a role keyword below (or set a target role in Profile) to enable this link.'}
            </div>
          </div>
          {liRole ? (
            <a className="btn !bg-[#0a66c2] hover:!bg-[#084e96]" target="_blank" rel="noopener noreferrer"
              href={linkedinJobsUrl({ keywords: liRole, location: f.location, experience: f.experience, jobType: f.job_type })}>
              Open on LinkedIn ↗
            </a>
          ) : <button className="btn" disabled>Open on LinkedIn ↗</button>}
        </div>

        <div className="card grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <input className="input" placeholder="Location" value={f.location} onChange={set('location')} />
          <input className="input" placeholder="Role keyword" value={f.role} onChange={set('role')} />
          <select className="input" value={f.experience} onChange={set('experience')}><option value="">Any level</option><option value="fresher">Fresher</option><option value="junior">Junior</option><option value="mid">Mid</option></select>
          <select className="input" value={f.job_type} onChange={set('job_type')}><option value="">Any type</option><option value="internship">Internship</option><option value="full-time">Full-time</option></select>
          <input className="input" type="number" min="0" placeholder="Min salary (LPA)" value={f.min_salary_lpa} onChange={set('min_salary_lpa')} />
          <button className="btn" onClick={search} disabled={loading}>Search</button>
          <label className="flex items-center gap-2 text-sm sm:col-span-2"><input type="checkbox" checked={f.live} onChange={set('live')} /> Include live remote jobs (Remotive)</label>
        </div>

        <div className="mt-4 space-y-3">
          <ErrorBox error={error} />
          {loading && !data ? <Loading label="Matching jobs…" /> : data && (
            <>
              <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-200">{data.disclaimer} {f.live && <>Live source: {data.live_status}.</>}</div>
              {data.jobs.length === 0 ? <Empty title="No jobs match these filters" hint="Try removing a filter, or use the LinkedIn link above." /> : data.jobs.map((j) => (
                <div key={j.id} className="card">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2"><h3 className="font-semibold">{j.title}</h3><span className={`chip ${j.source === 'demo' ? '!bg-amber-100 !text-amber-800' : '!bg-green-100 !text-green-800'}`}>{j.source === 'demo' ? 'DEMO' : 'LIVE'}</span></div>
                      <div className="text-sm text-slate-500">{j.company} · {j.location} · {j.type}{j.experience ? ` · ${j.experience}` : ''}{j.salary_min_lpa ? ` · ₹${j.salary_min_lpa}-${j.salary_max_lpa} LPA` : j.salary_text ? ` · ${j.salary_text}` : ''}</div>
                    </div>
                    <div className="w-32 text-right"><div className="text-2xl font-bold">{j.match_score}%</div><Bar value={j.match_score} color={j.match_score >= 70 ? 'bg-green-500' : j.match_score >= 40 ? 'bg-amber-500' : 'bg-red-500'} /></div>
                  </div>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2"><div><div className="label">You have</div><Chips items={j.matched_skills} tone="good" /></div><div><div className="label">Missing</div><Chips items={j.missing_skills} tone="bad" /></div></div>
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    {j.apply_url && <a className="btn" href={j.apply_url} target="_blank" rel="noopener noreferrer">View & apply ↗</a>}
                    <a className="btn !bg-[#0a66c2] hover:!bg-[#084e96]" target="_blank" rel="noopener noreferrer"
                      href={linkedinJobsUrl({ keywords: j.title, location: j.location, experience: j.experience, jobType: j.type })}>
                      Find "{j.title}" on LinkedIn (this week) ↗
                    </a>
                    <button className="btn-ghost" onClick={() => track(j)}>Save to tracker</button>
                    {!j.apply_url && <span className="text-xs text-slate-500">{j.note}</span>}
                  </div>
                </div>
              ))}
            </>
          )}
        </div>
      </NeedResume>
    </>
  )
}