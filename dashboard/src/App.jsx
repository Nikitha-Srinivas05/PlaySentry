import { useEffect, useState } from 'react'
import { clearToken, getMe, getToken } from './api'
import Alerts from './Alerts'
import Charts from './Charts'
import Login from './Login'

export default function App() {
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(Boolean(getToken()))

  useEffect(() => {
    if (getToken()) {
      getMe()
        .then(setUser)
        .catch(() => clearToken())
        .finally(() => setChecking(false))
    }
    const onExpired = () => setUser(null)
    window.addEventListener('auth-expired', onExpired)
    return () => window.removeEventListener('auth-expired', onExpired)
  }, [])

  function logout() {
    clearToken()
    setUser(null)
  }

  if (checking) return <p className="muted center">Loading...</p>
  if (!user) return <Login onLogin={setUser} />

  return (
    <div className="page">
      <header>
        <h1>PlaySentry</h1>
        <div>
          <span className="muted">
            {user.username} ({user.role})
          </span>
          <button onClick={logout}>Log out</button>
        </div>
      </header>
      <Charts />
      <Alerts />
    </div>
  )
}