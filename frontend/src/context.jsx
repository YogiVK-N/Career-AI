import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'

const Ctx = createContext(null)
export const useApp = () => useContext(Ctx)

export function AppProvider({ children }) {
  const [user, setUser] = useState(null)
  const [booting, setBooting] = useState(!!getToken())
  const [resumes, setResumes] = useState([])
  const [resumeId, setResumeIdState] = useState(() => Number(localStorage.getItem('resumeId')) || null)
  const [health, setHealth] = useState(null)
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'))

  const toggleDark = () => {
    const next = !dark
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('theme', next ? 'dark' : 'light')
    setDark(next)
  }

  const refreshResumes = useCallback(async () => {
    const list = await api.get('/resumes')
    setResumes(list)
    setResumeIdState((cur) => {
      const id = list.find((r) => r.id === cur) ? cur : list[0]?.id ?? null
      if (id) localStorage.setItem('resumeId', id)
      return id
    })
    return list
  }, [])

  const setResumeId = (id) => {
    localStorage.setItem('resumeId', id)
    setResumeIdState(id)
  }

  const login = async (data) => {
    setToken(data.access_token)
    setUser(data.user)
    await refreshResumes().catch(() => {})
  }
  const logout = () => {
    setToken(null)
    setUser(null)
    setResumes([])
  }

  useEffect(() => {
    api.get('/health').then(setHealth).catch(() => setHealth({ status: 'down' }))
    if (getToken()) {
      api.get('/auth/me').then((u) => { setUser(u); return refreshResumes() }).catch(() => setToken(null)).finally(() => setBooting(false))
    }
    const onExpire = () => setUser(null)
    window.addEventListener('auth-expired', onExpire)
    return () => window.removeEventListener('auth-expired', onExpire)
  }, [refreshResumes])

  const resume = resumes.find((r) => r.id === resumeId) || null
  return (
    <Ctx.Provider value={{ user, setUser, booting, login, logout, resumes, resume, resumeId, setResumeId, refreshResumes, health, dark, toggleDark }}>
      {children}
    </Ctx.Provider>
  )
}
