import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { ErrorBox, Field, Spinner, useAction } from '../components/ui'
import { useApp } from '../context'

export default function Auth({ mode }) {
  const isReg = mode === 'register'
  const { login } = useApp()
  const nav = useNavigate()
  const [f, setF] = useState({ full_name: '', email: '', password: '' })
  const { loading, error, run } = useAction()
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  const submit = (e) => {
    e.preventDefault()
    run(async () => {
      const data = await api.post(isReg ? '/auth/register' : '/auth/login', isReg ? f : { email: f.email, password: f.password })
      await login(data)
      nav('/app')
    })
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <form onSubmit={submit} className="card w-full max-w-sm space-y-4">
        <Link to="/" className="flex items-center gap-2 text-lg font-bold"><span className="rounded-lg bg-brand-600 px-2 py-0.5 text-white">AI</span> CareerAI</Link>
        <h1 className="h1">{isReg ? 'Create your account' : 'Welcome back'}</h1>
        {isReg && <Field label="Full name"><input className="input" value={f.full_name} onChange={set('full_name')} autoComplete="name" /></Field>}
        <Field label="Email"><input className="input" type="email" required value={f.email} onChange={set('email')} autoComplete="email" /></Field>
        <Field label="Password"><input className="input" type="password" required minLength={isReg ? 8 : 1} maxLength={72} value={f.password} onChange={set('password')} autoComplete={isReg ? 'new-password' : 'current-password'} /></Field>
        {isReg && <p className="text-xs text-slate-500">At least 8 characters.</p>}
        <ErrorBox error={error} />
        <button className="btn w-full" disabled={loading}>{loading ? <Spinner /> : isReg ? 'Sign up' : 'Log in'}</button>
        <p className="text-center text-sm text-slate-500">
          {isReg ? <>Already have an account? <Link className="text-brand-600" to="/login">Log in</Link></> : <>New here? <Link className="text-brand-600" to="/register">Create an account</Link></>}
        </p>
      </form>
    </div>
  )
}
