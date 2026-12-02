import { useState } from 'react'
import { api } from '../api'
import { ErrorBox, Field, PageHeader, Spinner, useAction } from '../components/ui'
import { useApp } from '../context'

export default function Profile() {
  const { user, setUser, health, dark, toggleDark } = useApp()
  const [f, setF] = useState({ full_name: user.full_name || '', target_role: user.target_role || '', location: user.location || '', experience_level: user.experience_level || 'fresher', github_username: user.github_username || '' })
  const [pw, setPw] = useState({ current_password: '', new_password: '' })
  const [msg, setMsg] = useState('')
  const save = useAction()
  const pass = useAction()
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  return (
    <>
      <PageHeader title="Profile & Settings" subtitle={user.email} />
      <div className="grid gap-4 lg:grid-cols-2">
        <form className="card space-y-3" onSubmit={(e) => { e.preventDefault(); save.run(async () => { setUser(await api.patch('/auth/me', f)); setMsg('Profile saved ✓') }) }}>
          <h2 className="font-semibold">Profile</h2>
          <Field label="Full name"><input className="input" value={f.full_name} onChange={set('full_name')} /></Field>
          <Field label="Target role"><input className="input" value={f.target_role} onChange={set('target_role')} placeholder="e.g. Backend Developer" /></Field>
          <Field label="Preferred location"><input className="input" value={f.location} onChange={set('location')} /></Field>
          <Field label="Experience level"><select className="input" value={f.experience_level} onChange={set('experience_level')}>{['fresher', 'junior', 'mid', 'senior'].map((x) => <option key={x}>{x}</option>)}</select></Field>
          <Field label="GitHub username"><input className="input" value={f.github_username} onChange={set('github_username')} /></Field>
          <ErrorBox error={save.error} />
          {msg && <div className="text-sm text-green-600">{msg}</div>}
          <button className="btn" disabled={save.loading}>{save.loading ? <Spinner /> : 'Save profile'}</button>
        </form>
        <div className="space-y-4">
          <form className="card space-y-3" onSubmit={(e) => { e.preventDefault(); pass.run(async () => { await api.post('/auth/change-password', pw); setPw({ current_password: '', new_password: '' }); setMsg('Password changed ✓') }) }}>
            <h2 className="font-semibold">Change password</h2>
            <Field label="Current password"><input className="input" type="password" required value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} autoComplete="current-password" /></Field>
            <Field label="New password (min 8)"><input className="input" type="password" required minLength={8} maxLength={72} value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} autoComplete="new-password" /></Field>
            <ErrorBox error={pass.error} />
            <button className="btn" disabled={pass.loading}>Update password</button>
          </form>
          <div className="card space-y-2 text-sm">
            <h2 className="font-semibold">Appearance & system</h2>
            <button className="btn-ghost" onClick={toggleDark}>{dark ? '☀️ Switch to light' : '🌙 Switch to dark'}</button>
            <div>Backend: <b>{health?.status === 'ok' ? 'online' : 'offline'}</b></div>
            <div>AI features: <b>{health?.llm_configured ? `enabled (${health.llm_model})` : 'disabled — set ANTHROPIC_API_KEY on the server'}</b></div>
            <div>GitHub token: <b>{health?.github_token_configured ? 'configured' : 'not set (60 requests/hour limit)'}</b></div>
          </div>
        </div>
      </div>
    </>
  )
}
