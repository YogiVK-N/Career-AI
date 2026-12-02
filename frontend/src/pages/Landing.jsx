import { Link } from 'react-router-dom'
import { useApp } from '../context'

const FEATURES = [
  ['📄', 'Resume Analyzer', 'Upload a PDF or DOCX and get a structured profile with strengths and weaknesses.'],
  ['🎯', 'ATS Checker', 'An explainable ATS score against any job description, with missing keywords.'],
  ['🧩', 'Skill Gap & Roadmap', 'Prioritised gaps with learning resources and a 30/60/90-day plan.'],
  ['🎤', 'AI Mock Interview', 'Role-specific questions, answer evaluation, feedback and a score — with optional voice.'],
  ['🛠️', 'Resume & Cover Letter', 'Tailored, ATS-friendly drafts you can edit and export as PDF.'],
  ['🐙', 'GitHub Analyzer', 'Review repos, READMEs and activity, with portfolio improvement tips.'],
  ['📌', 'Job Tracker', 'Track applications, interviews and follow-up reminders.'],
  ['🤖', 'Career Chatbot', 'Ask career questions answered with your own profile as context.'],
]

export default function Landing() {
  const { user, dark, toggleDark } = useApp()
  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-5">
        <div className="flex items-center gap-2 text-lg font-bold"><span className="rounded-lg bg-brand-600 px-2 py-0.5 text-white">AI</span> CareerAI</div>
        <div className="flex items-center gap-2">
          <button className="btn-ghost" onClick={toggleDark} aria-label="Toggle theme">{dark ? '☀️' : '🌙'}</button>
          {user ? <Link to="/app" className="btn">Open dashboard</Link> : <><Link to="/login" className="btn-ghost">Log in</Link><Link to="/register" className="btn">Get started</Link></>}
        </div>
      </header>
      <section className="mx-auto max-w-4xl px-4 py-16 text-center">
        <span className="chip mb-4">Built with FastAPI · React · LangGraph</span>
        <h1 className="text-4xl font-extrabold tracking-tight sm:text-6xl">Your AI-powered <span className="text-brand-600">career copilot</span></h1>
        <p className="mx-auto mt-5 max-w-2xl text-lg text-slate-500">Analyse your resume, close skill gaps, practise interviews and track applications — in one platform made for students, freshers and job seekers.</p>
        <div className="mt-8 flex justify-center gap-3"><Link to="/register" className="btn !px-6 !py-3">Create free account</Link><Link to="/login" className="btn-ghost !px-6 !py-3">Log in</Link></div>
      </section>
      <section className="mx-auto grid max-w-6xl gap-4 px-4 pb-20 sm:grid-cols-2 lg:grid-cols-4">
        {FEATURES.map(([i, t, d]) => (
          <div key={t} className="card transition hover:-translate-y-0.5 hover:shadow-md"><div className="text-3xl">{i}</div><div className="mt-2 font-semibold">{t}</div><p className="mt-1 text-sm text-slate-500">{d}</p></div>
        ))}
      </section>
      <footer className="border-t border-slate-200 py-6 text-center text-xs text-slate-500 dark:border-slate-800">Scores are estimates, not guarantees. Demo job listings are labelled as such.</footer>
    </div>
  )
}
