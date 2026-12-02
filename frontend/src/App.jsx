import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { Spinner } from './components/ui'
import { useApp } from './context'
import Landing from './pages/Landing'
import Auth from './pages/Auth'
import Dashboard from './pages/Dashboard'
import ResumeAnalyzer from './pages/ResumeAnalyzer'
import ATSChecker from './pages/ATSChecker'
import Jobs from './pages/Jobs'
import SkillGap from './pages/SkillGap'
import Roadmap from './pages/Roadmap'
import Interview from './pages/Interview'
import Builder from './pages/Builder'
import GitHub from './pages/GitHub'
import CoverLetter from './pages/CoverLetter'
import Tracker from './pages/Tracker'
import Chatbot from './pages/Chatbot'
import Reports from './pages/Reports'
import Profile from './pages/Profile'

function Protected({ children }) {
  const { user, booting } = useApp()
  if (booting) return <div className="flex min-h-screen items-center justify-center"><Spinner label="Loading…" /></div>
  return user ? children : <Navigate to="/login" replace />
}

export default function App() {
  const { user } = useApp()
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={user ? <Navigate to="/app" replace /> : <Auth mode="login" />} />
      <Route path="/register" element={user ? <Navigate to="/app" replace /> : <Auth mode="register" />} />
      <Route path="/app" element={<Protected><Layout /></Protected>}>
        <Route index element={<Dashboard />} />
        <Route path="resume" element={<ResumeAnalyzer />} />
        <Route path="ats" element={<ATSChecker />} />
        <Route path="jobs" element={<Jobs />} />
        <Route path="skills" element={<SkillGap />} />
        <Route path="roadmap" element={<Roadmap />} />
        <Route path="interview" element={<Interview />} />
        <Route path="builder" element={<Builder />} />
        <Route path="github" element={<GitHub />} />
        <Route path="cover-letter" element={<CoverLetter />} />
        <Route path="tracker" element={<Tracker />} />
        <Route path="chat" element={<Chatbot />} />
        <Route path="reports" element={<Reports />} />
        <Route path="profile" element={<Profile />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
