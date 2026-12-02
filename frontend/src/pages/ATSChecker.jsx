import { useState } from 'react'
import { api } from '../api'
import { Bar, Chips, ErrorBox, JDInput, List, NeedResume, PageHeader, ResumePicker, ScoreRing, Spinner, useAction } from '../components/ui'
import { useApp } from '../context'

const LABELS = { keyword_match: 'Keyword match', semantic_similarity: 'Semantic similarity', sections: 'Sections', formatting: 'Formatting & content' }

export default function ATSChecker() {
  const { resumeId } = useApp()
  const [jd, setJd] = useState('')
  const [res, setRes] = useState(null)
  const { loading, error, run } = useAction()
  const check = () => run(async () => setRes(await api.post('/ats/check', { resume_id: resumeId, jd_text: jd })))

  return (
    <>
      <PageHeader title="ATS Resume Checker" subtitle="Estimate how well your resume matches a job description, and see exactly how the score is calculated."><ResumePicker /></PageHeader>
      <NeedResume>
        <div className="card space-y-3">
          <JDInput value={jd} onChange={setJd} />
          <button className="btn" disabled={loading || jd.trim().length < 30} onClick={check}>{loading ? <Spinner label="Analysing…" /> : 'Check ATS score'}</button>
          <ErrorBox error={error} />
        </div>
        {res && (
          <div className="mt-6 grid gap-4 lg:grid-cols-3">
            <div className="card flex flex-col items-center gap-2">
              <ScoreRing value={res.score} size={150} label="ATS score" />
              <div className="font-semibold">{res.verdict}</div>
              <p className="text-xs text-slate-500">Estimated score. Real ATS systems use proprietary rules.</p>
            </div>
            <div className="card lg:col-span-2 space-y-3">
              <h2 className="font-semibold">How the score is calculated</h2>
              {Object.entries(res.breakdown).map(([k, v]) => (
                <div key={k}>
                  <div className="mb-1 flex justify-between text-sm"><span>{LABELS[k]}</span><span className="font-medium">{v.points} / {v.max}</span></div>
                  <Bar value={v.points} max={v.max} />
                  {v.checks && <div className="mt-1 flex flex-wrap gap-x-4 text-xs text-slate-500">{Object.entries(v.checks).map(([c, ok]) => <span key={c}>{ok ? '✅' : '❌'} {c}</span>)}</div>}
                  {v.method && <div className="mt-1 text-xs text-slate-500">Method: {v.method} (cosine {v.raw_cosine})</div>}
                </div>
              ))}
              <p className="text-xs text-slate-500">{res.explanation}</p>
            </div>
            <div className="card"><h3 className="mb-2 font-semibold text-green-700 dark:text-green-400">Matched skills</h3><Chips items={res.matched_skills} tone="good" /></div>
            <div className="card"><h3 className="mb-2 font-semibold text-red-700 dark:text-red-400">Missing skills</h3><Chips items={res.missing_skills} tone="bad" /></div>
            <div className="card"><h3 className="mb-2 font-semibold text-amber-700 dark:text-amber-400">Missing keywords</h3><Chips items={res.missing_keywords} tone="warn" /></div>
            <div className="card lg:col-span-3"><h3 className="mb-2 font-semibold">Suggested improvements</h3><List items={res.suggestions} icon="→" />
              {res.ai_suggestions?.length > 0 && <><h3 className="mb-2 mt-4 font-semibold">AI suggestions</h3><List items={res.ai_suggestions} icon="✨" /></>}
              <p className="mt-3 text-xs text-slate-500">Only add skills you genuinely have. Missing skills you lack are learning targets, not things to claim.</p></div>
          </div>
        )}
      </NeedResume>
    </>
  )
}
