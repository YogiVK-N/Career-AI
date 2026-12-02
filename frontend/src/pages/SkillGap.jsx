import { useEffect, useState } from 'react'
import { api } from '../api'
import { Bar, Chips, ErrorBox, Field, NeedResume, PageHeader, ResumePicker, Spinner, Tabs, useAction } from '../components/ui'
import { useApp } from '../context'

const PRIO = { High: 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300', Medium: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300', Low: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300' }

export default function SkillGap() {
  const { resumeId, user } = useApp()
  const [mode, setMode] = useState('role')
  const [roles, setRoles] = useState([])
  const [role, setRole] = useState(user.target_role || '')
  const [jd, setJd] = useState('')
  const [res, setRes] = useState(null)
  const { loading, error, run } = useAction()

  useEffect(() => { api.get('/skills/roles').then(setRoles).catch(() => {}) }, [])
  const analyse = () => run(async () => setRes(await api.post('/skills/gap', { resume_id: resumeId, target_role: role, jd_text: mode === 'jd' ? jd : '' })))

  return (
    <>
      <PageHeader title="Skill Gap Analyzer" subtitle="Compare your skills with a target role or a specific job description, prioritised by importance."><ResumePicker /></PageHeader>
      <NeedResume>
        <div className="card space-y-3">
          <Tabs value={mode} onChange={setMode} tabs={[{ value: 'role', label: 'Target role' }, { value: 'jd', label: 'Job description' }]} />
          <Field label={mode === 'jd' ? 'Role name (optional)' : 'Target role'}>
            <input className="input" list="roles" value={role} onChange={(e) => setRole(e.target.value)} placeholder="e.g. Backend Developer" />
            <datalist id="roles">{roles.map((r) => <option key={r.role} value={r.role} />)}</datalist>
          </Field>
          {mode === 'jd' && <Field label="Job description"><textarea className="input" rows={7} value={jd} onChange={(e) => setJd(e.target.value)} placeholder="Paste the job description…" /></Field>}
          <button className="btn" disabled={loading || (mode === 'role' ? !role.trim() : jd.trim().length < 30)} onClick={analyse}>{loading ? <Spinner label="Analysing…" /> : 'Analyse skill gap'}</button>
          <ErrorBox error={error} />
        </div>
        {res && (
          <div className="mt-6 space-y-4">
            <div className="card">
              <div className="flex items-center justify-between"><h2 className="font-semibold">Match for {res.target}</h2><span className="text-2xl font-bold">{res.match_percentage}%</span></div>
              <Bar value={res.match_percentage} color={res.match_percentage >= 70 ? 'bg-green-500' : 'bg-amber-500'} />
              <p className="mt-2 text-xs text-slate-500">Based on: {res.sources.join(' + ')}</p>
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <div className="card"><h3 className="mb-2 font-semibold text-green-700 dark:text-green-400">Skills you have ({res.existing_skills.length})</h3><Chips items={res.existing_skills} tone="good" /></div>
              <div className="card"><h3 className="mb-2 font-semibold">Soft skills to show</h3><Chips items={res.missing_soft_skills} tone="warn" /><p className="mt-2 text-xs text-slate-500">Soft skills are detected by keywords; add real examples to your resume.</p></div>
            </div>
            <div className="card">
              <h3 className="mb-3 font-semibold">Missing skills & how to learn them</h3>
              {res.missing_skills.length === 0 ? <div className="text-sm text-green-600">You cover every required skill. 🎉</div> : (
                <div className="divide-y divide-slate-200 dark:divide-slate-800">
                  {res.missing_skills.map((m) => (
                    <div key={m.skill} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                      <div className="flex items-center gap-2"><span className={`chip ${PRIO[m.priority]}`}>{m.priority}</span><b>{m.skill}</b><span className="text-slate-500">{m.category}</span></div>
                      <div className="flex gap-3">{m.resources.map((r) => <a key={r.url} className="text-brand-600 hover:underline" href={r.url} target="_blank" rel="noopener noreferrer">{r.title} ↗</a>)}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </NeedResume>
    </>
  )
}
