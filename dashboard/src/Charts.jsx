import { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { getEventsOverTime, getTopIps } from './api'

export default function Charts() {
  const [series, setSeries] = useState([])
  const [topIps, setTopIps] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    async function load() {
      try {
        const [events, ips] = await Promise.all([getEventsOverTime(24), getTopIps(24)])
        setSeries(
          events.map((bucket) => ({
            count: bucket.count,
            label: new Date(bucket.hour).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          })),
        )
        setTopIps(ips)
        setError('')
      } catch (err) {
        setError(err.message)
      }
    }
    load()
    const timer = setInterval(load, 10000)
    return () => clearInterval(timer)
  }, [])

  return (
    <>
      {error && <p className="error">{error}</p>}
      <div className="charts">
        <div className="card">
          <h2>Events per hour (last 24h)</h2>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={series}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="label" interval="preserveStartEnd" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Line type="monotone" dataKey="count" name="Events" stroke="#2563eb" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h2>Top source IPs by alerts (24h)</h2>
          <div className="chart">
            {topIps.length === 0 ? (
              <p className="muted">No alerts yet</p>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topIps} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" allowDecimals={false} />
                  <YAxis type="category" dataKey="src_ip" width={110} />
                  <Tooltip />
                  <Bar dataKey="alerts" name="Alerts" fill="#dc2626" />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>
    </>
  )
}