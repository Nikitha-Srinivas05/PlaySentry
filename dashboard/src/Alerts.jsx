import { useCallback, useEffect, useState } from 'react'
import { getAlerts, updateAlert } from './api'

const STATUSES = ['open', 'acknowledged', 'resolved']
const SEVERITIES = ['low', 'medium', 'high', 'critical']

export default function Alerts() {
  const [alerts, setAlerts] = useState([])
  const [status, setStatus] = useState('')
  const [severity, setSeverity] = useState('')
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    try {
      setAlerts(await getAlerts({ status, severity }))
      setError('')
    } catch (err) {
      setError(err.message)
    }
  }, [status, severity])

  useEffect(() => {
    load()
    const timer = setInterval(load, 10000)
    return () => clearInterval(timer)
  }, [load])

  async function changeStatus(id, newStatus) {
    try {
      const updated = await updateAlert(id, newStatus)
      setAlerts((current) => current.map((a) => (a.id === id ? updated : a)))
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="card">
      <div className="toolbar">
        <h2>Alerts</h2>
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select value={severity} onChange={(e) => setSeverity(e.target.value)}>
          <option value="">All severities</option>
          {SEVERITIES.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>

      {error && <p className="error">{error}</p>}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Severity</th>
              <th>Rule</th>
              <th>Source IP</th>
              <th>Description</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {alerts.map((a) => (
              <tr key={a.id}>
                <td>{new Date(a.created_at).toLocaleString()}</td>
                <td><span className={`badge ${a.severity}`}>{a.severity}</span></td>
                <td>{a.rule_name}</td>
                <td>{a.src_ip ?? '-'}</td>
                <td>{a.description}</td>
                <td>
                  <select value={a.status} onChange={(e) => changeStatus(a.id, e.target.value)}>
                    {STATUSES.map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                </td>
              </tr>
            ))}
            {alerts.length === 0 && (
              <tr>
                <td colSpan="6" className="muted">No alerts found</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}