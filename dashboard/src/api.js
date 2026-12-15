const TOKEN_KEY = 'playsentry_token'

export const getToken = () => sessionStorage.getItem(TOKEN_KEY)
export const setToken = (token) => sessionStorage.setItem(TOKEN_KEY, token)
export const clearToken = () => sessionStorage.removeItem(TOKEN_KEY)

async function request(path, options = {}) {
  const token = getToken()
  const res = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  })

  if (res.status === 401 && token) {
    clearToken()
    window.dispatchEvent(new Event('auth-expired'))
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${res.status})`)
  }
  return res.json()
}

export const login = (username, password) =>
  request('/v1/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) })

export const getMe = () => request('/v1/auth/me')

export const getAlerts = ({ status, severity } = {}) => {
  const params = new URLSearchParams()
  if (status) params.set('status', status)
  if (severity) params.set('severity', severity)
  return request(`/v1/alerts?${params}`)
}

export const updateAlert = (id, status) =>
  request(`/v1/alerts/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) })

export const getEventsOverTime = (hours = 24) => request(`/v1/stats/events-over-time?hours=${hours}`)

export const getTopIps = (hours = 24) => request(`/v1/stats/top-ips?hours=${hours}`)