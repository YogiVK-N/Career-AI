import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { ErrorBox, PageHeader, Spinner, useAction } from '../components/ui'
import { useApp } from '../context'

const STARTERS = ['What should I learn first for a backend role?', 'How do I prepare for a technical interview in 2 weeks?', 'Review my skills — what projects should I build?', 'Python vs Java for my first job?']

export default function Chatbot() {
  const { resumeId, resume } = useApp()
  const [msgs, setMsgs] = useState([])
  const [input, setInput] = useState('')
  const { loading, error, run } = useAction()
  const end = useRef()
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [msgs, loading])

  const send = (text) => {
    const t = (text ?? input).trim()
    if (!t || loading) return
    const next = [...msgs, { role: 'user', content: t }]
    setMsgs(next); setInput('')
    run(async () => {
      const r = await api.post('/chat', { messages: next, resume_id: resumeId })
      setMsgs([...next, { role: 'assistant', content: r.reply }])
    })
  }

  return (
    <>
      <PageHeader title="AI Career Chatbot" subtitle={resume ? 'Personalised with your resume profile.' : 'Upload a resume for personalised answers.'}>
        {msgs.length > 0 && <button className="btn-ghost" onClick={() => setMsgs([])}>Clear chat</button>}
      </PageHeader>
      <div className="card flex h-[65vh] flex-col">
        <div className="flex-1 space-y-3 overflow-y-auto pr-1">
          {msgs.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center gap-3 text-center"><div className="text-4xl">🤖</div><div className="text-sm text-slate-500">Ask about careers, languages, interviews, skills or roadmaps.</div>
              <div className="flex flex-wrap justify-center gap-2">{STARTERS.map((s) => <button key={s} className="chip hover:bg-brand-50" onClick={() => send(s)}>{s}</button>)}</div></div>
          )}
          {msgs.map((m, i) => (
            <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : ''}`}><div className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-sm ${m.role === 'user' ? 'bg-brand-600 text-white' : 'bg-slate-100 dark:bg-slate-800'}`}>{m.content}</div></div>
          ))}
          {loading && <div className="flex"><div className="rounded-2xl bg-slate-100 px-4 py-2.5 dark:bg-slate-800"><Spinner label="Thinking…" /></div></div>}
          <div ref={end} />
        </div>
        <div className="mt-3"><ErrorBox error={error} /></div>
        <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); send() }}>
          <input className="input" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask a career question…" maxLength={4000} />
          <button className="btn" disabled={loading || !input.trim()}>Send</button>
        </form>
      </div>
    </>
  )
}
