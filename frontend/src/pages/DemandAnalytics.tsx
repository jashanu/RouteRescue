import { useEffect, useState } from 'react'
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts'
import {
  Clock,
  CalendarDays,
  TrendingUp,
  Activity,
  AlertCircle,
} from 'lucide-react'
import api from '../services/api'

interface DemandRecord {
  total_incidents: number
  hour?: number
  weekday?: number
  month?: number
}

interface ChartRecord {
  label: string
  incidents: number
  percentage: number
}

const weekdays = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
]

const months = [
  'Jan', 'Feb', 'Mar', 'Apr',
  'May', 'Jun', 'Jul', 'Aug',
  'Sep', 'Oct', 'Nov', 'Dec',
]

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
    maximumFractionDigits: 1,
  }).format(value)
}

function formatHour(hour: number) {
  return `${hour % 12 || 12} ${hour < 12 ? 'AM' : 'PM'}`
}

function prepareData(
  records: DemandRecord[],
  key: 'hour' | 'weekday' | 'month'
): ChartRecord[] {
  const total = records.reduce(
    (sum, row) => sum + row.total_incidents,
    0
  )

  return [...records]
    .sort((a, b) => Number(a[key]) - Number(b[key]))
    .map(row => {
      const value = Number(row[key])

      let label = ''

      if (key === 'hour') {
        label = formatHour(value)
      } else if (key === 'weekday') {
        label = weekdays[value - 1]
      } else {
        label = months[value - 1]
      }

      return {
        label,
        incidents: row.total_incidents,
        percentage: total > 0
          ? (row.total_incidents / total) * 100
          : 0,
      }
    })
}

export default function DemandAnalytics() {
  const [hourly, setHourly] = useState<ChartRecord[]>([])
  const [weekly, setWeekly] = useState<ChartRecord[]>([])
  const [monthly, setMonthly] = useState<ChartRecord[]>([])

  const [view, setView] = useState<'incidents' | 'percentage'>(
    'incidents'
  )

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    async function loadData() {
      try {
        const [hourResponse, weekResponse, monthResponse] =
          await Promise.all([
            api.get<DemandRecord[]>('/demand/hourly'),
            api.get<DemandRecord[]>('/demand/weekday'),
            api.get<DemandRecord[]>('/demand/monthly'),
          ])

        setHourly(prepareData(hourResponse.data, 'hour'))
        setWeekly(prepareData(weekResponse.data, 'weekday'))
        setMonthly(prepareData(monthResponse.data, 'month'))
      } catch {
        setError('Unable to load historical demand data.')
      } finally {
        setLoading(false)
      }
    }

    loadData()
  }, [])

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <p className="animate-pulse text-blue-400">
          Loading demand analytics...
        </p>
      </div>
    )
  }

  if (
    error ||
    !hourly.length ||
    !weekly.length ||
    !monthly.length
  ) {
    return (
      <div className="flex items-center gap-3 rounded-xl border border-red-900 bg-red-950/30 p-6 text-red-400">
        <AlertCircle size={24} />
        {error || 'No demand data available.'}
      </div>
    )
  }

  const peakHour = hourly.reduce((a, b) =>
    a.incidents > b.incidents ? a : b
  )

  const peakDay = weekly.reduce((a, b) =>
    a.incidents > b.incidents ? a : b
  )

  const peakMonth = monthly.reduce((a, b) =>
    a.incidents > b.incidents ? a : b
  )

  const totalIncidents = hourly.reduce(
    (sum, row) => sum + row.incidents,
    0
  )

  const weekendIncidents = weekly
    .filter(row =>
      ['Saturday', 'Sunday'].includes(row.label)
    )
    .reduce((sum, row) => sum + row.incidents, 0)

  const weekendPercentage =
    (weekendIncidents / totalIncidents) * 100

  const metrics = [
    {
      label: 'Busiest Hour',
      value: peakHour.label,
      detail: `${formatNumber(peakHour.incidents)} incidents`,
      icon: Clock,
      color: 'text-blue-400',
    },
    {
      label: 'Busiest Weekday',
      value: peakDay.label,
      detail: `${formatNumber(peakDay.incidents)} incidents`,
      icon: CalendarDays,
      color: 'text-emerald-400',
    },
    {
      label: 'Busiest Month',
      value: peakMonth.label,
      detail: `${formatNumber(peakMonth.incidents)} incidents`,
      icon: TrendingUp,
      color: 'text-violet-400',
    },
    {
      label: 'Weekend Demand Share',
      value: `${weekendPercentage.toFixed(2)}%`,
      detail: `${formatNumber(weekendIncidents)} incidents`,
      icon: Activity,
      color: 'text-amber-400',
    },
  ]

  function formatAxis(value: number) {
    return view === 'percentage'
      ? `${value.toFixed(1)}%`
      : formatCompact(value)
  }

  const seriesName =
    view === 'percentage'
      ? 'Share of incidents (%)'
      : 'EMS Incidents'

  return (
    <div className="space-y-8">

      {/* Page heading and chart controls */}

      <div className="flex flex-wrap items-center justify-between gap-4">

        <div>
          <h1 className="text-3xl font-bold text-white">
            Demand Analytics
          </h1>

          <p className="mt-2 text-slate-400">
            Explore temporal patterns in historical NYC
            emergency medical service demand.
          </p>
        </div>

        <div className="flex rounded-lg border border-slate-800 bg-slate-900 p-1">

          <button
            onClick={() => setView('incidents')}
            className={`rounded-md px-4 py-2 text-sm ${
              view === 'incidents'
                ? 'bg-blue-600 text-white'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            Total Incidents
          </button>

          <button
            onClick={() => setView('percentage')}
            className={`rounded-md px-4 py-2 text-sm ${
              view === 'percentage'
                ? 'bg-blue-600 text-white'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            Percentage
          </button>

        </div>
      </div>

      {/* KPI cards */}

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">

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

                <Icon
                  size={22}
                  className={metric.color}
                />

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

      {/* Hourly demand */}

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

        <h2 className="text-lg font-semibold text-white">
          Hourly Demand Distribution
        </h2>

        <p className="mb-6 mt-1 text-sm text-slate-400">
          Emergency incident volume across all 24 hours
        </p>

        <div className="h-80">

          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={hourly}>

              <CartesianGrid
                stroke="#1e293b"
                strokeDasharray="3 3"
                vertical={false}
              />

              <XAxis
                dataKey="label"
                stroke="#94a3b8"
                fontSize={11}
                interval={1}
              />

              <YAxis
                stroke="#64748b"
                fontSize={12}
                tickFormatter={formatAxis}
              />

              <Tooltip
                contentStyle={tooltipStyle}
                cursor={{ fill: '#1e293b' }}
              />

              <Bar
                dataKey={view}
                name={seriesName}
                radius={[4, 4, 0, 0]}
              >
                {hourly.map(row => (
                  <Cell
                    key={row.label}
                    fill={
                      row.label === peakHour.label
                        ? '#f59e0b'
                        : '#3b82f6'
                    }
                  />
                ))}
              </Bar>

            </BarChart>
          </ResponsiveContainer>

        </div>

        <p className="mt-4 text-xs text-slate-500">
          The highlighted bar represents the hour with
          the highest historical incident volume.
        </p>

      </section>

      {/* Weekly and monthly patterns */}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">

        <section className="min-w-0 rounded-xl border border-slate-800 bg-slate-900 p-6">

          <h2 className="text-lg font-semibold text-white">
            Demand by Day of Week
          </h2>

          <p className="mb-6 mt-1 text-sm text-slate-400">
            Weekday and weekend incident distributions
          </p>

          <div className="h-80">

            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weekly}>

                <CartesianGrid
                  stroke="#1e293b"
                  strokeDasharray="3 3"
                  vertical={false}
                />

                <XAxis
                  dataKey="label"
                  tickFormatter={value => value.slice(0, 3)}
                  stroke="#94a3b8"
                  fontSize={12}
                />

                <YAxis
                  stroke="#64748b"
                  fontSize={12}
                  tickFormatter={formatAxis}
                />

                <Tooltip
                  contentStyle={tooltipStyle}
                  cursor={{ fill: '#1e293b' }}
                />

                <Bar
                  dataKey={view}
                  name={seriesName}
                  radius={[5, 5, 0, 0]}
                >
                  {weekly.map(row => (
                    <Cell
                      key={row.label}
                      fill={
                        ['Saturday', 'Sunday'].includes(
                          row.label
                        )
                          ? '#8b5cf6'
                          : '#10b981'
                      }
                    />
                  ))}
                </Bar>

              </BarChart>
            </ResponsiveContainer>

          </div>

          <div className="mt-4 flex justify-center gap-6 text-xs text-slate-400">

            <span className="flex items-center gap-2">
              <span className="h-3 w-3 rounded bg-emerald-500" />
              Weekdays
            </span>

            <span className="flex items-center gap-2">
              <span className="h-3 w-3 rounded bg-violet-500" />
              Weekends
            </span>

          </div>

        </section>

        <section className="min-w-0 rounded-xl border border-slate-800 bg-slate-900 p-6">

          <h2 className="text-lg font-semibold text-white">
            Monthly Demand Trends
          </h2>

          <p className="mb-6 mt-1 text-sm text-slate-400">
            Combined monthly incident totals, 2016–2018
          </p>

          <div className="h-80">

            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={monthly}>

                <CartesianGrid
                  stroke="#1e293b"
                  strokeDasharray="3 3"
                  vertical={false}
                />

                <XAxis
                  dataKey="label"
                  stroke="#94a3b8"
                  fontSize={11}
                />

                <YAxis
                  stroke="#64748b"
                  fontSize={12}
                  tickFormatter={formatAxis}
                />

                <Tooltip contentStyle={tooltipStyle} />

                <Line
                  type="monotone"
                  dataKey={view}
                  name={seriesName}
                  stroke="#a78bfa"
                  strokeWidth={3}
                  dot={{ r: 4, fill: '#a78bfa' }}
                  activeDot={{ r: 7 }}
                />

              </LineChart>
            </ResponsiveContainer>

          </div>
        </section>

      </div>

      {/* Detailed hourly table */}

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

        <h2 className="text-lg font-semibold text-white">
          Hourly Demand Breakdown
        </h2>

        <p className="mb-6 mt-1 text-sm text-slate-400">
          Detailed historical incident counts and demand shares
        </p>

        <div className="overflow-x-auto">

          <table className="w-full text-left text-sm">

            <thead className="border-b border-slate-700 text-slate-400">
              <tr>
                <th className="p-3">Hour</th>
                <th className="p-3">Total Incidents</th>
                <th className="p-3">Demand Share</th>
                <th className="p-3">Relative Volume</th>
              </tr>
            </thead>

            <tbody>

              {hourly.map(row => (
                <tr
                  key={row.label}
                  className="border-b border-slate-800 hover:bg-slate-800/50"
                >

                  <td className="p-3 text-slate-200">
                    {row.label}
                  </td>

                  <td className="p-3 text-slate-300">
                    {formatNumber(row.incidents)}
                  </td>

                  <td className="p-3 text-slate-300">
                    {row.percentage.toFixed(2)}%
                  </td>

                  <td className="w-1/3 p-3">

                    <div className="h-2 overflow-hidden rounded-full bg-slate-800">

                      <div
                        className={`h-full rounded-full ${
                          row.label === peakHour.label
                            ? 'bg-amber-400'
                            : 'bg-blue-500'
                        }`}
                        style={{
                          width: `${
                            (row.incidents /
                              peakHour.incidents) * 100
                          }%`,
                        }}
                      />

                    </div>

                  </td>

                </tr>
              ))}

            </tbody>

          </table>

        </div>

      </section>

      <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">

        <h2 className="font-semibold text-white">
          Interpretation Notes
        </h2>

        <p className="mt-2 text-sm leading-relaxed text-slate-400">
          These charts represent aggregate historical incident
          counts rather than normalized daily averages.
          Months have different numbers of days, and weekday
          frequencies may differ across the observation period.
          The analysis excludes 23 incidents with unknown
          boroughs and should not be interpreted as current
          emergency demand.
        </p>

      </div>

    </div>
  )
}