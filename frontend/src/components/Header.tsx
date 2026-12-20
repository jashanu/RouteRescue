import { useEffect, useState } from 'react'
import { MapPin, CalendarDays } from 'lucide-react'
import api from '../services/api'

export default function Header() {
  const [status, setStatus] = useState<
    'connecting' | 'online' | 'offline'
  >('connecting')

  useEffect(() => {
    api.get('/health')
      .then(response => {
        setStatus(
          response.data.status === 'healthy'
            ? 'online'
            : 'offline'
        )
      })
      .catch(() => setStatus('offline'))
  }, [])

  return (
    <header className="h-20 border-b border-slate-800 bg-slate-900/70 px-8 flex items-center justify-between">

      <div>
        <h2 className="text-lg font-semibold text-white">
          Emergency Response Intelligence
        </h2>

        <p className="text-sm text-slate-400">
          Data-driven resource planning
        </p>
      </div>

      <div className="flex items-center gap-6">

        <div className="flex items-center gap-2 text-sm text-slate-400">
          <MapPin size={16} />
          New York City
        </div>

        <div className="flex items-center gap-2 text-sm text-slate-400">
          <CalendarDays size={16} />
          2016–2018
        </div>

        <div className="flex items-center gap-2">

          <span
            className={`h-2.5 w-2.5 rounded-full ${
              status === 'online'
                ? 'bg-emerald-400'
                : status === 'offline'
                  ? 'bg-red-400'
                  : 'bg-amber-400'
            }`}
          />

          <span className="text-sm text-slate-300">
            {status === 'online'
              ? 'API Connected'
              : status === 'offline'
                ? 'API Offline'
                : 'Connecting'}
          </span>

        </div>
      </div>
    </header>
  )
}