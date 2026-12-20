import { useEffect, useState } from 'react'
import {
  Activity,
  MapPin,
  Clock,
  TrendingUp,
  AlertCircle,
} from 'lucide-react'

import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts'

import api from '../services/api'

interface Summary {
  total_incidents: number
  districts: number
}

interface BoroughDemand {
  borough: string
  total_incidents: number
}

interface HourlyDemand {
  hour: number
  total_incidents: number
}

interface YearlyDemand {
  year: number
  total_incidents: number
}

interface ForecastRange {
  available_hours: number
}

const tooltipStyle = {
  backgroundColor: '#1e293b',
  border: '1px solid #334155',
  borderRadius: '8px',
  color: '#ffffff',
}

function formatNumber(value: number) {
  return value.toLocaleString()
}

function formatCompact(value: number) {
  return new Intl.NumberFormat('en', {
    notation: 'compact',
    maximumFractionDigits: 2,
  }).format(value)
}

function formatHour(hour: number) {
  const period = hour < 12 ? 'AM' : 'PM'
  return `${hour % 12 || 12} ${period}`
}

export default function Overview() {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [boroughs, setBoroughs] = useState<BoroughDemand[]>([])
  const [hourly, setHourly] = useState<HourlyDemand[]>([])
  const [yearly, setYearly] = useState<YearlyDemand[]>([])
  const [forecastHours, setForecastHours] = useState(0)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    async function loadDashboard() {
      try {
        const [
          summaryResponse,
          boroughResponse,
          hourlyResponse,
          yearlyResponse,
          forecastResponse,
        ] = await Promise.all([
          api.get<Summary>('/demand/summary'),
          api.get<BoroughDemand[]>('/demand/boroughs'),
          api.get<HourlyDemand[]>('/demand/hourly'),
          api.get<YearlyDemand[]>('/demand/yearly'),
          api.get<ForecastRange>('/forecasts/range'),
        ])

        setSummary(summaryResponse.data)

        setBoroughs(
          boroughResponse.data
            .filter(row => row.borough !== 'UNKNOWN')
            .map(row => ({
              ...row,
              borough:
                row.borough === 'RICHMOND / STATEN ISLAND'
                  ? 'Staten Island'
                  : row.borough.charAt(0) +
                    row.borough.slice(1).toLowerCase(),
            }))
        )

        setHourly(
          [...hourlyResponse.data].sort(
            (a, b) => a.hour - b.hour
          )
        )

        setYearly(
          [...yearlyResponse.data].sort(
            (a, b) => a.year - b.year
          )
        )

        setForecastHours(
          forecastResponse.data.available_hours
        )
      } catch {
        setError('Unable to load dashboard data.')
      } finally {
        setLoading(false)
      }
    }

    loadDashboard()
  }, [])

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <div className="text-blue-400 animate-pulse">
          Loading dashboard data...
        </div>
      </div>
    )
  }

  if (error || !summary) {
    return (
      <div className="flex items-center gap-3 rounded-xl border border-red-900 bg-red-950/30 p-6 text-red-400">
        <AlertCircle size={24} />
        {error || 'Dashboard data unavailable.'}
      </div>
    )
  }

  const peakHour = hourly.reduce(
    (highest, current) =>
      current.total_incidents > highest.total_incidents
        ? current
        : highest,
    hourly[0]
  )

  const lowestHour = hourly.reduce(
    (lowest, current) =>
      current.total_incidents < lowest.total_incidents
        ? current
        : lowest,
    hourly[0]
  )

  const firstYear = yearly[0]
  const lastYear = yearly[yearly.length - 1]

  const growth =
    ((lastYear.total_incidents -
      firstYear.total_incidents) /
      firstYear.total_incidents) *
    100

  const metrics = [
    {
      label: 'Total EMS Incidents',
      value: formatCompact(summary.total_incidents),
      detail: `${formatNumber(summary.total_incidents)} records`,
      icon: Activity,
      color: 'text-blue-400',
      background: 'bg-blue-500/10',
    },
    {
      label: 'Geographic Regions',
      value: summary.districts.toString(),
      detail: 'Across 5 NYC boroughs',
      icon: MapPin,
      color: 'text-emerald-400',
      background: 'bg-emerald-500/10',
    },
    {
      label: 'Forecast Hours',
      value: formatNumber(forecastHours),
      detail: 'Held-out historical evaluation',
      icon: Clock,
      color: 'text-violet-400',
      background: 'bg-violet-500/10',
    },
    {
      label: 'Incident Growth',
      value: `${growth.toFixed(2)}%`,
      detail: `${firstYear.year} to ${lastYear.year}`,
      icon: TrendingUp,
      color: 'text-amber-400',
      background: 'bg-amber-500/10',
    },
  ]

  return (
    <div className="space-y-8">

      {/* Page heading */}

      <div>
        <h1 className="text-3xl font-bold text-white">
          Overview
        </h1>

        <p className="mt-2 text-slate-400">
          Monitor historical emergency demand and
          resource planning metrics.
        </p>
      </div>

      {/* KPI cards */}

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">

        {metrics.map(metric => {
          const Icon = metric.icon

          return (
            <div
              key={metric.label}
              className="rounded-xl border border-slate-800 bg-slate-900 p-5"
            >
              <div className="flex items-center justify-between">
                <p className="text-sm text-slate-400">
                  {metric.label}
                </p>

                <div className={`rounded-lg p-2.5 ${metric.background}`}>
                  <Icon
                    size={22}
                    className={metric.color}
                  />
                </div>
              </div>

              <h2 className="mt-4 text-3xl font-bold text-white">
                {metric.value}
              </h2>

              <p className="mt-2 text-xs text-slate-500">
                {metric.detail}
              </p>
            </div>
          )
        })}

      </div>

      {/* Hourly demand chart */}

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

        <h2 className="text-lg font-semibold text-white">
          Historical Hourly Demand
        </h2>

        <p className="mt-1 mb-6 text-sm text-slate-400">
          Total EMS incidents by hour of day, 2016–2018
        </p>

        <div className="h-80">

          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={hourly}>

              <defs>
                <linearGradient
                  id="demandGradient"
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="1"
                >
                  <stop
                    offset="5%"
                    stopColor="#3b82f6"
                    stopOpacity={0.4}
                  />

                  <stop
                    offset="95%"
                    stopColor="#3b82f6"
                    stopOpacity={0}
                  />
                </linearGradient>
              </defs>

              <CartesianGrid
                stroke="#1e293b"
                strokeDasharray="3 3"
                vertical={false}
              />

              <XAxis
                dataKey="hour"
                tickFormatter={formatHour}
                stroke="#64748b"
                fontSize={12}
                interval={2}
              />

              <YAxis
                tickFormatter={formatCompact}
                stroke="#64748b"
                fontSize={12}
              />

              <Tooltip
                contentStyle={tooltipStyle}
                labelFormatter={value =>
                  formatHour(Number(value))
                }
              />

              <Area
                type="monotone"
                dataKey="total_incidents"
                name="EMS Incidents"
                stroke="#60a5fa"
                strokeWidth={3}
                fill="url(#demandGradient)"
              />

            </AreaChart>
          </ResponsiveContainer>

        </div>
      </section>

      {/* Borough and annual charts */}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">

        <section className="min-w-0 rounded-xl border border-slate-800 bg-slate-900 p-6">

          <h2 className="text-lg font-semibold text-white">
            Demand by Borough
          </h2>

          <p className="mt-1 mb-6 text-sm text-slate-400">
            Geographic distribution of EMS incidents
          </p>

          <div className="h-80">

            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={boroughs}
                layout="vertical"
              >

                <CartesianGrid
                  stroke="#1e293b"
                  strokeDasharray="3 3"
                  horizontal={false}
                />

                <XAxis
                  type="number"
                  tickFormatter={formatCompact}
                  stroke="#64748b"
                  fontSize={12}
                />

                <YAxis
                  type="category"
                  dataKey="borough"
                  width={95}
                  stroke="#94a3b8"
                  fontSize={12}
                />

                <Tooltip
                  contentStyle={tooltipStyle}
                  cursor={{ fill: '#1e293b' }}
                />

                <Bar
                  dataKey="total_incidents"
                  name="EMS Incidents"
                  fill="#3b82f6"
                  radius={[0, 5, 5, 0]}
                  barSize={26}
                />

              </BarChart>
            </ResponsiveContainer>

          </div>
        </section>

        <section className="min-w-0 rounded-xl border border-slate-800 bg-slate-900 p-6">

          <h2 className="text-lg font-semibold text-white">
            Annual Incident Trends
          </h2>

          <p className="mt-1 mb-6 text-sm text-slate-400">
            Historical emergency demand growth
          </p>

          <div className="h-80">

            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={yearly}>

                <CartesianGrid
                  stroke="#1e293b"
                  strokeDasharray="3 3"
                  vertical={false}
                />

                <XAxis
                  dataKey="year"
                  stroke="#94a3b8"
                  fontSize={12}
                />

                <YAxis
                  tickFormatter={formatCompact}
                  stroke="#64748b"
                  fontSize={12}
                />

                <Tooltip
                  contentStyle={tooltipStyle}
                  cursor={{ fill: '#1e293b' }}
                />

                <Bar
                  dataKey="total_incidents"
                  name="EMS Incidents"
                  fill="#10b981"
                  radius={[6, 6, 0, 0]}
                  maxBarSize={70}
                />

              </BarChart>
            </ResponsiveContainer>

          </div>
        </section>

      </div>

      {/* Key insights */}

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

        <h2 className="text-lg font-semibold text-white">
          Key Demand Insights
        </h2>

        <div className="mt-5 grid grid-cols-1 md:grid-cols-3 gap-4">

          <div className="rounded-lg bg-slate-800/60 p-5">
            <p className="text-sm text-slate-400">
              Peak Demand Hour
            </p>

            <p className="mt-2 text-2xl font-bold text-blue-400">
              {formatHour(peakHour.hour)}
            </p>

            <p className="mt-2 text-sm text-slate-400">
              {formatNumber(peakHour.total_incidents)} incidents
            </p>
          </div>

          <div className="rounded-lg bg-slate-800/60 p-5">
            <p className="text-sm text-slate-400">
              Lowest Demand Hour
            </p>

            <p className="mt-2 text-2xl font-bold text-emerald-400">
              {formatHour(lowestHour.hour)}
            </p>

            <p className="mt-2 text-sm text-slate-400">
              {formatNumber(lowestHour.total_incidents)} incidents
            </p>
          </div>

          <div className="rounded-lg bg-slate-800/60 p-5">
            <p className="text-sm text-slate-400">
              Peak-to-Low Demand Ratio
            </p>

            <p className="mt-2 text-2xl font-bold text-amber-400">
              {(peakHour.total_incidents /
                lowestHour.total_incidents).toFixed(2)}x
            </p>

            <p className="mt-2 text-sm text-slate-400">
              Variation in hourly demand
            </p>
          </div>

        </div>
      </section>

      <p className="text-xs leading-relaxed text-slate-500">
        Source: FDNY EMS Incident Dispatch Data, NYC Open Data.
        Historical records from 2016–2018. Geographic and temporal
        charts exclude 23 incidents with unknown boroughs.
        This platform is intended for historical research and
        resource planning simulation, not live emergency dispatch.
      </p>

    </div>
  )
}