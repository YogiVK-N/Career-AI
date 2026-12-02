import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { Empty, ErrorBox, Field, List, PageHeader, ScoreRing, Spinner, useAction } from '../components/ui'
import { useApp } from '../context'

const SR = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null

export default function Interview() {
  const { user, resumeId, health } = useApp()
  const [history, setHistory] = useState([])
  const [form, setForm] = useState({ role: user.target_role || '', kind: 'mixed', count: 5 })
  const [session, setSession] = useState(null)
  const [idx, setIdx] = useState(0)
  const [answer, setAnswer] = useState('')
  const [feedback, setFeedback] = useState(null)
  const [voice, setVoice] = useState(false)
  const [listening, setListening] = useState(false)
  const rec = useRef(null)
  const start = useAction()
  const submit = useAction()
  const finish = useAction()

  const loadHistory = () => api.get('/interview').then(setHistory).catch(() => {})
  useEffect(() => { loadHistory() }, [])

  const speak = (text) => { if (voice && 'speechSynthesis' in window) { window.speechSynthesis.cancel(); window.speechSynthesis.speak(new SpeechSynthesisUtterance(text)) } }
  useEffect(() => { if (session && !session.finished) speak(session.questions[idx]?.question) }, [idx, session?.id, voice]) // eslint-disable-line
  useEffect(() => () => { window.speechSynthesis?.cancel(); rec.current?.stop() }, [])

  const begin = () => start.run(async () => {
    const s = await api.post('/interview/start', { ...form, count: Number(form.count), resume_id: resumeId })
    setSession(s); setIdx(0); setAnswer(''); setFeedback(null)
  })

  const send = () => submit.run(async () => {
    const r = await api.post(`/interview/${session.id}/answer`, { index: session.questions[idx].index, answer })
    setSession(r.session); setFeedback(r.evaluation)
  })

  const next = () => { setFeedback(null); setAnswer(''); setIdx(idx + 1) }
  const end = () => finish.run(async () => { setSession(await api.post(`/interview/${session.id}/finish`)); loadHistory() })

  const toggleMic = () => {
    if (listening) { rec.current?.stop(); return }
    const r = new SR()
    r.lang = 'en-US'; r.interimResults = false; r.continuous = true
    r.onresult = (e) => setAnswer((a) => (a ? a + ' ' : '') + Array.from(e.results).slice(e.resultIndex).map((x) => x[0].transcript).join(' ').trim())
    r.onend = () => setListening(false)
    r.onerror = () => setListening(false)
    rec.current = r; r.start(); setListening(true)
  }

  const open = async (id) => { const s = await api.get(`/interview/${id}`); setSession(s); setIdx(0); setFeedback(null) }

  // ----- setup screen
  if (!session) return (
    <>
      <PageHeader title="AI Mock Interview" subtitle="Role-specific technical and HR questions. Each answer is evaluated by AI with feedback; your score is the average." />
      {!health?.llm_configured && <div className="mb-4"><ErrorBox error={Object.assign(new Error('Set ANTHROPIC_API_KEY in backend/.env to enable interview generation and evaluation.'), { status: 503 })} /></div>}
      <div className="card grid items-end gap-3 sm:grid-cols-4">
        <Field label="Role"><input className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} placeholder="e.g. Python Backend Developer" /></Field>
        <Field label="Type"><select className="input" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}><option value="mixed">Technical + HR</option><option value="technical">Technical</option><option value="hr">HR</option></select></Field>
        <Field label="Questions"><input className="input" type="number" min={1} max={15} value={form.count} onChange={(e) => setForm({ ...form, count: e.target.value })} /></Field>
        <button className="btn" onClick={begin} disabled={start.loading || form.role.trim().length < 2}>{start.loading ? <Spinner /> : 'Start interview'}</button>
      </div>
      <div className="mt-3"><ErrorBox error={start.error} /></div>
      <h2 className="mb-3 mt-8 font-semibold">Past sessions</h2>
      {history.length === 0 ? <Empty title="No interviews yet" hint="Your finished sessions and scores will appear here." /> : (
        <div className="space-y-2">{history.map((h) => (
          <button key={h.id} onClick={() => open(h.id)} className="card flex w-full items-center justify-between text-left text-sm hover:shadow-md"><span>{h.role} · {h.kind} · {h.answered}/{h.total} answered</span><span className="font-semibold">{h.finished ? `${h.score}/100` : 'in progress'}</span></button>
        ))}</div>
      )}
    </>
  )

  // ----- results
  if (session.finished) return (
    <>
      <PageHeader title="Interview results" subtitle={`${session.role} · ${session.kind}`}><button className="btn-ghost" onClick={() => setSession(null)}>← Back</button></PageHeader>
      <div className="card mb-4 flex items-center gap-6"><ScoreRing value={session.score} size={130} label="score" /><div className="text-sm text-slate-500">Score = average answer score (0–10) × 10. Unanswered questions count as 0.<br />{session.answered} of {session.total} answered.</div></div>
      <div className="space-y-3">{session.questions.map((q) => {
        const a = session.answers.find((x) => x.index === q.index)
        return (
          <div key={q.index} className="card text-sm">
            <div className="flex justify-between gap-3"><b>{q.index + 1}. {q.question}</b><span className="shrink-0 font-semibold">{a ? `${a.score}/10` : 'skipped'}</span></div>
            {a && <><p className="mt-2 text-slate-500">Your answer: {a.answer}</p><p className="mt-2">{a.feedback}</p>
              <div className="mt-2 grid gap-3 sm:grid-cols-2"><div><div className="label">Strengths</div><List items={a.strengths} icon="✓" /></div><div><div className="label">Improve</div><List items={a.improvements} icon="→" /></div></div>
              {a.model_answer_outline && <p className="mt-2 text-xs text-slate-500"><b>Model answer outline:</b> {a.model_answer_outline}</p>}</>}
          </div>
        )
      })}</div>
    </>
  )

  // ----- in progress
  const q = session.questions[idx]
  const last = idx === session.questions.length - 1
  return (
    <>
      <PageHeader title={`Interview: ${session.role}`} subtitle={`Question ${idx + 1} of ${session.questions.length}`}>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={voice} onChange={(e) => setVoice(e.target.checked)} /> Read questions aloud</label>
      </PageHeader>
      <div className="mb-2 h-2 rounded-full bg-slate-200 dark:bg-slate-800"><div className="h-2 rounded-full bg-brand-600" style={{ width: `${(100 * idx) / session.questions.length}%` }} /></div>
      <div className="card mt-4 space-y-3">
        <div className="flex items-center gap-2"><span className="chip">{q.type}</span><span className="chip">{q.topic}</span></div>
        <h2 className="text-lg font-semibold">{q.question}</h2>
        <textarea className="input" rows={7} disabled={!!feedback} value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Type your answer, or use the microphone…" />
        <div className="flex flex-wrap gap-2">
          {SR ? <button className="btn-ghost" disabled={!!feedback} onClick={toggleMic}>{listening ? '⏹ Stop recording' : '🎙 Answer by voice'}</button> : <span className="text-xs text-slate-500">Voice input needs Chrome/Edge (Web Speech API).</span>}
          {!feedback && <button className="btn" disabled={submit.loading || !answer.trim()} onClick={send}>{submit.loading ? <Spinner label="Evaluating…" /> : 'Submit answer'}</button>}
          {!feedback && !last && <button className="btn-ghost" onClick={next}>Skip</button>}
        </div>
        <ErrorBox error={submit.error || finish.error} />
      </div>
      {feedback && (
        <div className="card mt-4 space-y-3 text-sm">
          <div className="flex items-center justify-between"><h3 className="font-semibold">Feedback</h3><span className="text-xl font-bold">{feedback.score}/10</span></div>
          <p>{feedback.feedback}</p>
          <div className="grid gap-3 sm:grid-cols-2"><div><div className="label">Strengths</div><List items={feedback.strengths} icon="✓" /></div><div><div className="label">Improve</div><List items={feedback.improvements} icon="→" /></div></div>
          {feedback.model_answer_outline && <p className="text-xs text-slate-500"><b>Model answer outline:</b> {feedback.model_answer_outline}</p>}
          <div className="flex gap-2">{!last && <button className="btn" onClick={next}>Next question →</button>}<button className={last ? 'btn' : 'btn-ghost'} onClick={end} disabled={finish.loading}>{finish.loading ? <Spinner /> : 'Finish & see results'}</button></div>
        </div>
      )}
      {!feedback && last && <div className="mt-4"><button className="btn-ghost" onClick={end} disabled={finish.loading || session.answered === 0}>Finish & see results</button></div>}
    </>
  )
}
