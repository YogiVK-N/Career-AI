import { useState } from 'react'
import { api } from '../api'
import { ErrorBox, Field, JDInput, NeedResume, PageHeader, ResumePicker, Spinner, useAction } from '../components/ui'
import { useApp } from '../context'

export default function CoverLetter() {
  const { resumeId, resume } = useApp()
  const [f, setF] = useState({ company: '', role: '', tone: 'professional' })
  const [jd, setJd] = useState('')
  const [text, setText] = useState('')
  const gen = useAction()
  const pdf = useAction()
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const generate = () => gen.run(async () => setText((await api.post('/cover-letter/generate', { resume_id: resumeId, jd_text: jd, ...f })).text))
  const download = () => pdf.run(() => api.pdf('/cover-letter/pdf', 'cover-letter.pdf', { text, name: resume?.profile?.name || '' }))

  return (
    <>
      <PageHeader title="Cover Letter Generator" subtitle="Draft a personalised cover letter from your resume and the job description. Edit freely, then export as PDF."><ResumePicker /></PageHeader>
      <NeedResume>
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="card space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <Field label="Company"><input className="input" value={f.company} onChange={set('company')} /></Field>
              <Field label="Role"><input className="input" value={f.role} onChange={set('role')} /></Field>
              <Field label="Tone"><select className="input" value={f.tone} onChange={set('tone')}><option value="professional">Professional</option><option value="enthusiastic">Enthusiastic</option><option value="concise">Concise</option></select></Field>
            </div>
            <JDInput value={jd} onChange={setJd} rows={10} />
            <button className="btn" onClick={generate} disabled={gen.loading || jd.trim().length < 30}>{gen.loading ? <Spinner label="Writing…" /> : text ? 'Regenerate' : 'Generate cover letter'}</button>
            <ErrorBox error={gen.error} />
          </div>
          <div className="card space-y-3">
            <div className="flex items-center justify-between"><h2 className="font-semibold">Your cover letter</h2><button className="btn" onClick={download} disabled={text.trim().length < 20 || pdf.loading}>{pdf.loading ? <Spinner /> : '⬇ Download PDF'}</button></div>
            <textarea className="input min-h-[420px]" value={text} onChange={(e) => setText(e.target.value)} placeholder="Your generated letter appears here and is fully editable." />
            <p className="text-xs text-slate-500">AI drafts can contain mistakes — check every claim before sending. Nothing is sent automatically.</p>
            <ErrorBox error={pdf.error} />
          </div>
        </div>
      </NeedResume>
    </>
  )
}
