import { useRef, useState } from 'react'
import { api } from '../api'
import { Chips, Empty, ErrorBox, List, PageHeader, ScoreRing, Spinner, useAction } from '../components/ui'
import { useApp } from '../context'

export default function ResumeAnalyzer() {
  const { resumes, resume, resumeId, setResumeId, refreshResumes } = useApp()
  const { loading, error, run } = useAction()
  const [quality, setQuality] = useState(null)
  const [warnings, setWarnings] = useState([])
  const [drag, setDrag] = useState(false)
  const input = useRef()

  const upload = (file) => file && run(async () => {
    const r = await api.upload('/resumes', file)
    setQuality(r.quality)
    setWarnings(r.warnings || [])
    await refreshResumes()
    setResumeId(r.id)
  })

  const select = (id) => run(async () => {
    setResumeId(id)
    setQuality((await api.get(`/resumes/${id}`)).quality)
  })

  const remove = (id) => confirm('Delete this resume and its analyses?') && run(async () => {
    await api.del(`/resumes/${id}`)
    setQuality(null)
    await refreshResumes()
  })

  const q = quality
  const p = resume?.profile

  return (
    <>
      <PageHeader title="Resume Analyzer" subtitle="Upload a PDF or DOCX resume. We extract your profile and assess its strengths and weaknesses." />
      <div
        onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files[0]) }}
        className={`card cursor-pointer border-2 border-dashed text-center transition ${drag ? 'border-brand-500 bg-brand-50 dark:bg-brand-600/10' : ''}`}
        onClick={() => input.current.click()} role="button" tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && input.current.click()}>
        <input ref={input} type="file" hidden accept=".pdf,.docx" onChange={(e) => { upload(e.target.files[0]); e.target.value = '' }} />
        {loading ? <Spinner label="Parsing and analysing your resume…" /> : (<><div className="text-3xl">📤</div><div className="mt-1 font-medium">Drop your resume here or click to browse</div><div className="text-xs text-slate-500">PDF or DOCX, up to 5 MB, text-based (no scans)</div></>)}
      </div>
      <div className="mt-4"><ErrorBox error={error} /></div>
      {warnings.map((w, i) => <div key={i} className="mt-3 text-xs text-amber-600">⚠ {w.warning}</div>)}

      {resumes.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-2">
          {resumes.map((r) => (
            <span key={r.id} className={`chip cursor-pointer !px-3 !py-1 ${r.id === resumeId ? '!bg-brand-600 !text-white' : ''}`} onClick={() => select(r.id)}>
              {r.filename} <button className="ml-2 opacity-70 hover:opacity-100" aria-label={`Delete ${r.filename}`} onClick={(e) => { e.stopPropagation(); remove(r.id) }}>✕</button>
            </span>
          ))}
        </div>
      )}

      {!resume ? <div className="mt-6"><Empty title="No resume yet" hint="Upload one above to see your parsed profile." /></div> : (
        <div className="mt-6 grid gap-4 lg:grid-cols-3">
          <div className="card lg:col-span-2 space-y-4">
            <h2 className="font-semibold">Candidate profile <span className="chip ml-2">{p.extraction_method}</span></h2>
            <div className="grid gap-3 text-sm sm:grid-cols-2">
              <div><div className="label">Name</div>{p.name || '—'}</div>
              <div><div className="label">Email</div>{p.email || '—'}</div>
              <div><div className="label">Phone</div>{p.phone || '—'}</div>
              <div><div className="label">Links</div>{p.links?.length ? p.links.join(', ') : '—'}</div>
            </div>
            {p.summary && <div><div className="label">Summary</div><p className="text-sm">{typeof p.summary === 'string' ? p.summary : ''}</p></div>}
            <div><div className="label">Technical skills ({p.skills?.length})</div><Chips items={p.skills} /></div>
            <div><div className="label">Soft skills</div><Chips items={p.soft_skills} /></div>
            <Section title="Education" items={p.education} render={(e) => e.text || [e.degree, e.institution, e.years].flat().filter(Boolean).join(' · ')} />
            <Section title="Experience" items={p.experience} render={(e) => e.text || [e.title, e.company, e.dates].filter(Boolean).join(' · ') + (e.bullets?.length ? ' — ' + e.bullets.join('; ') : '')} />
            <Section title="Projects" items={p.projects} render={(e) => e.text || [e.name, e.tech].filter(Boolean).join(' · ') + (e.bullets?.length ? ' — ' + e.bullets.join('; ') : '')} />
            <Section title="Certifications" items={p.certifications} render={(e) => (typeof e === 'string' ? e : JSON.stringify(e))} />
          </div>
          <div className="space-y-4">
            {q ? (
              <>
                <div className="card flex flex-col items-center"><ScoreRing value={q.quality_score} label="quality" size={130} /><div className="mt-2 text-xs text-slate-500">Share of quality checks passed</div></div>
                <div className="card"><h3 className="mb-2 font-semibold text-green-700 dark:text-green-400">Strengths</h3><List items={q.strengths} icon="✓" /></div>
                <div className="card"><h3 className="mb-2 font-semibold text-red-700 dark:text-red-400">Weaknesses</h3><List items={q.weaknesses} icon="!" /></div>
                {q.ai_insights && <div className="card"><h3 className="mb-2 font-semibold">AI suggestions</h3><List items={q.ai_insights.top_improvements} icon="→" /></div>}
              </>
            ) : <div className="card text-sm text-slate-500">Select a resume chip above to load its quality analysis.</div>}
          </div>
        </div>
      )}
    </>
  )
}

function Section({ title, items, render }) {
  if (!items?.length) return null
  return (
    <div><div className="label">{title}</div>
      <ul className="list-disc space-y-1 pl-5 text-sm">{items.map((it, i) => <li key={i}>{render(it)}</li>)}</ul></div>
  )
}
