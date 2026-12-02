import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useApp } from '../context'

const NAV = [
  ['/app', 'Dashboard', '🏠', true],
  ['/app/resume', 'Resume Analyzer', '📄'],
  ['/app/ats', 'ATS Checker', '🎯'],
  ['/app/jobs', 'Job Recommendations', '💼'],
  ['/app/skills', 'Skill Gap', '🧩'],
  ['/app/roadmap', 'Career Roadmap', '🗺️'],
  ['/app/interview', 'Mock Interview', '🎤'],
  ['/app/builder', 'Resume Builder', '🛠️'],
  ['/app/github', 'GitHub Analyzer', '🐙'],
  ['/app/cover-letter', 'Cover Letter', '✉️'],
  ['/app/tracker', 'Job Tracker', '📌'],
  ['/app/chat', 'Career Chatbot', '🤖'],
  ['/app/reports', 'Career Reports', '📊'],
  ['/app/profile', 'Profile & Settings', '⚙️'],
]

export default function Layout() {
  const { user, logout, dark, toggleDark, health } = useApp()
  const [open, setOpen] = useState(false)
  const nav = useNavigate()

  const links = (
    <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-2">
      {NAV.map(([to, label, icon, end]) => (
        <NavLink key={to} to={to} end={end} onClick={() => setOpen(false)}
          className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${isActive ? 'bg-brand-50 text-brand-700 dark:bg-brand-600/20 dark:text-brand-100' : 'text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800'}`}>
          <span aria-hidden>{icon}</span>{label}
        </NavLink>
      ))}
    </nav>
  )

  return (
    <div className="flex min-h-screen">
      <aside className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform dark:border-slate-800 dark:bg-slate-900 lg:static lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="flex items-center gap-2 px-5 py-4 text-lg font-bold"><span className="rounded-lg bg-brand-600 px-2 py-0.5 text-white">AI</span> CareerAI</div>
        {links}
        <div className="border-t border-slate-200 p-3 text-xs text-slate-500 dark:border-slate-800">
          <div className="truncate font-medium text-slate-700 dark:text-slate-300">{user?.full_name || user?.email}</div>
          <div className="mt-1 flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-full ${health?.llm_configured ? 'bg-green-500' : 'bg-amber-500'}`} />
            {health?.status !== 'ok' ? 'Backend offline' : health.llm_configured ? 'AI enabled' : 'AI key not set'}
          </div>
        </div>
      </aside>
      {open && <div className="fixed inset-0 z-30 bg-black/40 lg:hidden" onClick={() => setOpen(false)} />}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white/80 px-4 py-3 backdrop-blur dark:border-slate-800 dark:bg-slate-900/80">
          <button className="btn-ghost lg:hidden" aria-label="Open menu" onClick={() => setOpen(true)}>☰</button>
          <div className="hidden text-sm text-slate-500 lg:block">AI Career Automation Platform</div>
          <div className="flex items-center gap-2">
            <button className="btn-ghost" onClick={toggleDark} aria-label="Toggle theme">{dark ? '☀️ Light' : '🌙 Dark'}</button>
            <button className="btn-ghost" onClick={() => { logout(); nav('/') }}>Log out</button>
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6"><Outlet /></main>
      </div>
    </div>
  )
}
