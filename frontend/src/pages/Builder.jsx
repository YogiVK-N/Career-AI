import { useState } from 'react'
import { api } from '../api'
import { ErrorBox, Field, JDInput, List, NeedResume, PageHeader, ResumePicker, Spinner, useAction } from '../components/ui'
import { useApp } from '../context'

const toLines = (a) => (a || []).join('\n')
const fromLines = (s) => s.split('\n').map((x) => x.trim()).filter(Boolean)

export default function Builder() {
  const { resumeId, user } = useApp()
  const [jd, setJd] = useState('')
  const [role, setRole] = useState(user.target_role || '')
  const [r, setR] = useState(null)
  const gen = useAction()
  const pdf = useAction()
  const imp = useAction()
  const [improved, setImproved] = useState(null)

  const generate = () => gen.run(async () => setR(await api.post('/builder/generate', { resume_id: resumeId, jd_text: jd, target_role: role })))
  const download = () => pdf.run(() => api.pdf('/builder/pdf', 'resume.pdf', { resume: r }))
  const set = (k, v) => setR({ ...r, [k]: v })
  const setItem = (key, i, patch) => set(key, r[key].map((x, j) => (j === i ? { ...x, ...patch } : x)))
  const improveBullets = (key, i) => imp.run(async () => {
    const out = await api.post('/builder/improve', { kind: 'bullets', text: toLines(r[key][i].bullets), role })
    setImproved({ key, i, items: out.improved })
  })
  const skillsText = r && typeof r.skills === 'object' && !Array.isArray(r.skills) ? Object.entries(r.skills).map(([g, v]) => `${g}: ${v.join(', ')}`).join('\n') : (r?.skills || []).join(', ')

  return (
    <>
      <PageHeader title="AI Resume Builder" subtitle="Generate an ATS-friendly resume from your uploaded one (optionally tailored to a job), edit everything, then export a PDF."><ResumePicker /></PageHeader>
      <NeedResume>
        <div className="card space-y-3">
          <Field label="Target role"><input className="input" value={role} onChange={(e) => setRole(e.target.value)} /></Field>
          <JDInput value={jd} onChange={setJd} rows={5} />
          <p className="text-xs text-slate-500">Optional: paste a job description to tailor wording. The AI only rewrites facts already in your resume — review before using.</p>
          <button className="btn" onClick={generate} disabled={gen.loading}>{gen.loading ? <Spinner label="Generating…" /> : r ? 'Regenerate' : 'Generate resume'}</button>
          <ErrorBox error={gen.error} />
        </div>

        {r && (
          <div className="card mt-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="font-semibold">Edit your resume</h2><button className="btn" onClick={download} disabled={pdf.loading}>{pdf.loading ? <Spinner /> : '⬇ Download PDF'}</button></div>
            <ErrorBox error={pdf.error || imp.error} />
            <div className="grid gap-3 sm:grid-cols-2">
              {['name', 'email', 'phone', 'location'].map((k) => <Field key={k} label={k}><input className="input" value={r[k] || ''} onChange={(e) => set(k, e.target.value)} /></Field>)}
            </div>
            <Field label="Links (one per line)"><textarea className="input" rows={2} value={toLines(r.links)} onChange={(e) => set('links', fromLines(e.target.value))} /></Field>
            <Field label="Professional summary"><textarea className="input" rows={3} value={r.summary || ''} onChange={(e) => set('summary', e.target.value)} /></Field>
            <Field label="Skills (Group: a, b, c — one group per line)"><textarea className="input" rows={4} value={skillsText} onChange={(e) => set('skills', Object.fromEntries(fromLines(e.target.value).map((l) => { const [g, ...rest] = l.split(':'); return rest.length ? [g.trim(), rest.join(':').split(',').map((s) => s.trim()).filter(Boolean)] : ['Skills', l.split(',').map((s) => s.trim()).filter(Boolean)] })))} /></Field>
            {['experience', 'projects'].map((key) => (
              <div key={key}><div className="label">{key}</div>
                {(r[key] || []).map((e, i) => (
                  <div key={i} className="mb-3 space-y-2 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                    <div className="grid gap-2 sm:grid-cols-3">
                      {(key === 'experience' ? ['title', 'company', 'dates'] : ['name', 'tech']).map((f) => <input key={f} className="input" placeholder={f} value={e[f] || ''} onChange={(ev) => setItem(key, i, { [f]: ev.target.value })} />)}
                    </div>
                    <textarea className="input" rows={4} value={toLines(e.bullets)} onChange={(ev) => setItem(key, i, { bullets: fromLines(ev.target.value) })} />
                    <button className="btn-ghost" disabled={imp.loading} onClick={() => improveBullets(key, i)}>{imp.loading ? <Spinner /> : '✨ Improve bullets with AI'}</button>
                    {improved?.key === key && improved.i === i && (
                      <div className="rounded-lg bg-brand-50 p-3 dark:bg-brand-600/10"><List items={improved.items} icon="→" />
                        <div className="mt-2 flex gap-2"><button className="btn" onClick={() => { setItem(key, i, { bullets: improved.items }); setImproved(null) }}>Use these</button><button className="btn-ghost" onClick={() => setImproved(null)}>Dismiss</button></div></div>
                    )}
                  </div>
                ))}
              </div>
            ))}
            <div><div className="label">Education</div>{(r.education || []).map((e, i) => (
              <div key={i} className="mb-2 grid gap-2 sm:grid-cols-3">{['degree', 'institution', 'dates'].map((f) => <input key={f} className="input" placeholder={f} value={e[f] || ''} onChange={(ev) => setItem('education', i, { [f]: ev.target.value })} />)}</div>
            ))}</div>
            <Field label="Certifications (one per line)"><textarea className="input" rows={3} value={toLines(r.certifications)} onChange={(e) => set('certifications', fromLines(e.target.value))} /></Field>
          </div>
        )}
      </NeedResume>
    </>
  )
}
