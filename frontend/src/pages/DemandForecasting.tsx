import { useEffect, useMemo, useState } from 'react'
import {
  TrendingUp,
  Activity,
  Target,
  AlertCircle,
  CalendarDays,
} from 'lucide-react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'
import {
  MapContainer,
  GeoJSON,
  useMap,
} from 'react-leaflet'
import L from 'leaflet'
import type { FeatureCollection } from 'geojson'
import api from '../services/api'

interface ForecastSummary {
  total_districts: number
  total_predicted_demand: number
  total_actual_demand: number
  total_historical_average: number
  mean_absolute_error: number
}

interface DistrictForecast {
  district_id: number
  borough: string
  region_type: string
  predicted_district_demand: number
  actual_district_demand: number
  historical_average: number
}

interface BoroughForecast {
  borough: string
  predicted_demand: number
  actual_demand: number
  historical_average: number
}

interface AvailableHours {
  total_hours: number
  available_hours: string[]
}

const tooltipStyle = {
  backgroundColor: '#1e293b',
  border: '1px solid #334155',
  borderRadius: '8px',
  color: '#ffffff',
}

function formatBorough(borough: string) {
  if (borough === 'RICHMOND / STATEN ISLAND') {
    return 'Staten Island'
  }

  return borough.charAt(0) +
    borough.slice(1).toLowerCase()
}

function getDemandColor(value: number) {
  if (value >= 10) return '#991b1b'
  if (value >= 7) return '#ef4444'
  if (value >= 4) return '#f97316'
  if (value >= 2) return '#facc15'
  return '#fef3c7'
}

function FitBounds({
  data,
}: {
  data: FeatureCollection
}) {
  const map = useMap()

  useEffect(() => {
    const bounds = L.geoJSON(data).getBounds()

    if (bounds.isValid()) {
      map.fitBounds(bounds, {
        padding: [20, 20],
      })
    }
  }, [data, map])

  return null
}

export default function DemandForecasting() {
  const [availableHours, setAvailableHours] =
    useState<string[]>([])

  const [geojson, setGeojson] =
    useState<FeatureCollection | null>(null)

  const [date, setDate] = useState('2018-07-02')
  const [hour, setHour] = useState('14:00:00')

  const [summary, setSummary] =
    useState<ForecastSummary | null>(null)

  const [districts, setDistricts] =
    useState<DistrictForecast[]>([])

  const [boroughs, setBoroughs] =
    useState<BoroughForecast[]>([])

  const [loadedTimestamp, setLoadedTimestamp] =
    useState('')

  const [mapView, setMapView] = useState<
    'predicted_district_demand' |
    'actual_district_demand' |
    'historical_average'
  >('predicted_district_demand')

  const [loading, setLoading] = useState(true)
  const [forecastLoading, setForecastLoading] =
    useState(false)

  const [error, setError] = useState('')

  const [selectedDistrict, setSelectedDistrict] =
    useState<DistrictForecast | null>(null)

  useEffect(() => {
    async function initialize() {
      try {
        const [hoursResponse, geographyResponse] =
          await Promise.all([
            api.get<AvailableHours>(
              '/forecasts/available-hours'
            ),
            api.get<FeatureCollection>(
              '/geography/districts/geojson'
            ),
          ])

        setAvailableHours(
          hoursResponse.data.available_hours
        )

        setGeojson(geographyResponse.data)
      } catch {
        setError('Unable to initialize forecasting page.')
      } finally {
        setLoading(false)
      }
    }

    initialize()
  }, [])

  const availableDates = useMemo(
    () => [...new Set(
      availableHours.map(value => value.slice(0, 10))
    )],
    [availableHours]
  )

  const hoursForDate = useMemo(
    () => availableHours
      .filter(value => value.startsWith(date))
      .map(value => value.slice(11, 19)),
    [availableHours, date]
  )

  async function loadForecast(timestamp: string) {
    setForecastLoading(true)
    setError('')
    setSelectedDistrict(null)

    try {
      const [
        summaryResponse,
        districtResponse,
        boroughResponse,
      ] = await Promise.all([
        api.get<ForecastSummary>(
          '/forecasts/summary',
          { params: { timestamp } }
        ),

        api.get<{ districts: DistrictForecast[] }>(
          '/forecasts/districts',
          { params: { timestamp } }
        ),

        api.get<{ boroughs: BoroughForecast[] }>(
          '/forecasts/boroughs',
          { params: { timestamp } }
        ),
      ])

      setSummary(summaryResponse.data)
      setDistricts(districtResponse.data.districts)

      setBoroughs(
        boroughResponse.data.boroughs.map(row => ({
          ...row,
          borough: formatBorough(row.borough),
        }))
      )

      setLoadedTimestamp(timestamp)
    } catch {
      setError('Unable to load the selected forecast.')
    } finally {
      setForecastLoading(false)
    }
  }

  const districtLookup = useMemo(
    () => new Map(
      districts.map(row => [row.district_id, row])
    ),
    [districts]
  )

  const rankedDistricts = useMemo(
    () => [...districts].sort(
      (a, b) =>
        b.predicted_district_demand -
        a.predicted_district_demand
    ),
    [districts]
  )

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <p className="animate-pulse text-blue-400">
          Loading forecasting data...
        </p>
      </div>
    )
  }

  const metrics = summary ? [
    {
      label: 'Predicted Incidents',
      value: summary.total_predicted_demand.toFixed(2),
      icon: TrendingUp,
      color: 'text-blue-400',
    },
    {
      label: 'Actual Mapped Incidents',
      value: summary.total_actual_demand.toFixed(0),
      icon: Activity,
      color: 'text-emerald-400',
    },
    {
      label: 'Historical Baseline',
      value: summary.total_historical_average.toFixed(2),
      icon: CalendarDays,
      color: 'text-violet-400',
    },
    {
      label: 'District Mean Absolute Error',
      value: summary.mean_absolute_error.toFixed(2),
      icon: Target,
      color: 'text-amber-400',
    },
  ] : []

  return (
    <div className="space-y-8">

      <div>
        <h1 className="text-3xl font-bold text-white">
          Demand Forecasting
        </h1>

        <p className="mt-2 text-slate-400">
          Explore historical one-hour-ahead emergency
          demand predictions using XGBoost.
        </p>
      </div>

      {/* Forecast controls */}

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

        <h2 className="text-lg font-semibold text-white">
          Forecast Configuration
        </h2>

        <p className="mt-1 text-sm text-slate-400">
          Select one of {availableHours.length.toLocaleString()}
          {' '}available historical forecast hours.
        </p>

        <div className="mt-6 flex flex-wrap items-end gap-5">

          <div className="flex-1 min-w-48">

            <label className="mb-2 block text-sm text-slate-400">
              Forecast Date
            </label>

            <select
              value={date}
              disabled={forecastLoading}
              onChange={event => {
                const nextDate = event.target.value

                setDate(nextDate)

                const firstHour = availableHours.find(
                  value => value.startsWith(nextDate)
                )

                if (firstHour) {
                  setHour(firstHour.slice(11, 19))
                }
              }}
              className="w-full rounded-lg border border-slate-700 bg-slate-800 p-3 text-white"
            >
              {availableDates.map(value => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>

          </div>

          <div className="flex-1 min-w-40">

            <label className="mb-2 block text-sm text-slate-400">
              Forecast Hour (NYC local time)
            </label>

            <select
              value={hour}
              disabled={forecastLoading}
              onChange={event => setHour(event.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-800 p-3 text-white"
            >
              {hoursForDate.map(value => (
                <option key={value} value={value}>
                  {value.slice(0, 5)}
                </option>
              ))}
            </select>

          </div>

          <button
            disabled={
              forecastLoading ||
              !hoursForDate.includes(hour)
            }
            onClick={() =>
              loadForecast(`${date}T${hour}`)
            }
            className="rounded-lg bg-blue-600 px-6 py-3 font-medium text-white hover:bg-blue-500 disabled:opacity-50"
          >
            {forecastLoading
              ? 'Loading...'
              : 'Load Forecast'}
          </button>

        </div>

      </section>

      {error && (
        <div className="flex items-center gap-3 rounded-xl border border-red-900 bg-red-950/30 p-5 text-red-400">
          <AlertCircle size={22} />
          {error}
        </div>
      )}

      {!summary && !forecastLoading && !error && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-10 text-center text-slate-400">
          Select a date and hour, then click Load Forecast.
        </div>
      )}

      {summary && (
        <>

          <p className="text-sm text-slate-400">
            Displayed forecast: {
              loadedTimestamp.replace('T', ' ')
            } — NYC local time
          </p>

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

                </div>
              )
            })}

          </div>

          {/* Forecast comparison chart */}

          <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

            <h2 className="text-lg font-semibold text-white">
              Borough Forecast Comparison
            </h2>

            <p className="mb-6 mt-1 text-sm text-slate-400">
              XGBoost predictions, mapped actual demand,
              and historical average baseline.
            </p>

            <div className="h-80">

              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={boroughs}>

                  <CartesianGrid
                    stroke="#1e293b"
                    strokeDasharray="3 3"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="borough"
                    stroke="#94a3b8"
                    fontSize={12}
                  />

                  <YAxis
                    stroke="#64748b"
                    fontSize={12}
                  />

                  <Tooltip
                    contentStyle={tooltipStyle}
                    cursor={{ fill: '#1e293b' }}
                  />

                  <Legend />

                  <Bar
                    dataKey="predicted_demand"
                    name="Predicted"
                    fill="#3b82f6"
                    radius={[4, 4, 0, 0]}
                  />

                  <Bar
                    dataKey="actual_demand"
                    name="Actual"
                    fill="#10b981"
                    radius={[4, 4, 0, 0]}
                  />

                  <Bar
                    dataKey="historical_average"
                    name="Historical Average"
                    fill="#8b5cf6"
                    radius={[4, 4, 0, 0]}
                  />

                </BarChart>
              </ResponsiveContainer>

            </div>

          </section>

          {/* Forecast heatmap */}

          {geojson && (
            <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

              <div className="flex flex-wrap items-center justify-between gap-4">

                <div>
                  <h2 className="text-lg font-semibold text-white">
                    District Demand Heatmap
                  </h2>

                  <p className="mt-1 text-sm text-slate-400">
                    Expected or observed incidents by district.
                  </p>
                </div>

                <select
                  value={mapView}
                  onChange={event =>
                    setMapView(
                      event.target.value as typeof mapView
                    )
                  }
                  className="rounded-lg border border-slate-700 bg-slate-800 p-3 text-sm text-white"
                >
                  <option value="predicted_district_demand">
                    Predicted Demand
                  </option>

                  <option value="actual_district_demand">
                    Actual Demand
                  </option>

                  <option value="historical_average">
                    Historical Average
                  </option>
                </select>

              </div>

              <div className="relative isolate mt-6 h-[600px] overflow-hidden rounded-xl">

                <MapContainer
                  center={[40.7128, -74.006]}
                  zoom={10}
                  scrollWheelZoom={true}
                  style={{
                    height: '100%',
                    width: '100%',
                    background: '#dbeafe',
                  }}
                >

                  <FitBounds data={geojson} />

                  <GeoJSON
                    key={`${loadedTimestamp}-${mapView}`}
                    data={geojson}
                    style={feature => {
                      const district = districtLookup.get(
                        Number(
                          feature?.properties?.district_id
                        )
                      )

                      return {
                        fillColor: district
                          ? getDemandColor(district[mapView])
                          : '#94a3b8',
                        color: '#475569',
                        weight: 1,
                        fillOpacity: 0.8,
                      }
                    }}
                    onEachFeature={(feature, layer) => {
                      const district = districtLookup.get(
                        Number(
                          feature.properties?.district_id
                        )
                      )

                      if (!district) return

                      const popup =
                        document.createElement('div')

                      popup.textContent =
                        `District ${district.district_id} | ` +
                        `Predicted: ${district.predicted_district_demand.toFixed(2)} | ` +
                        `Actual: ${district.actual_district_demand} | ` +
                        `Baseline: ${district.historical_average.toFixed(2)}`

                      layer.bindPopup(popup)

                      layer.on('click', () => {
                        setSelectedDistrict(district)
                      })
                    }}
                  />

                </MapContainer>

              </div>

              <div className="mt-5 flex flex-wrap gap-5">

                {[
                  ['0–<2', '#fef3c7'],
                  ['2–<4', '#facc15'],
                  ['4–<7', '#f97316'],
                  ['7–<10', '#ef4444'],
                  ['10+', '#991b1b'],
                ].map(([label, color]) => (
                  <div
                    key={label}
                    className="flex items-center gap-2 text-sm text-slate-400"
                  >
                    <span
                      className="h-4 w-4 rounded-sm"
                      style={{ backgroundColor: color }}
                    />

                    {label} incidents
                  </div>
                ))}

              </div>

              {selectedDistrict && (
                <div className="mt-6 rounded-lg bg-slate-800 p-5">

                  <h3 className="font-semibold text-white">
                    District {selectedDistrict.district_id}
                    {' — '}
                    {formatBorough(selectedDistrict.borough)}
                  </h3>

                  <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">

                    <div>
                      <p className="text-sm text-slate-400">
                        Predicted
                      </p>
                      <p className="text-xl font-bold text-blue-400">
                        {selectedDistrict.predicted_district_demand.toFixed(2)}
                      </p>
                    </div>

                    <div>
                      <p className="text-sm text-slate-400">
                        Actual
                      </p>
                      <p className="text-xl font-bold text-emerald-400">
                        {selectedDistrict.actual_district_demand}
                      </p>
                    </div>

                    <div>
                      <p className="text-sm text-slate-400">
                        Historical Average
                      </p>
                      <p className="text-xl font-bold text-violet-400">
                        {selectedDistrict.historical_average.toFixed(2)}
                      </p>
                    </div>

                  </div>

                </div>
              )}

            </section>
          )}

          {/* District rankings */}

          <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

            <h2 className="text-lg font-semibold text-white">
              Highest Predicted Demand Districts
            </h2>

            <p className="mb-6 mt-1 text-sm text-slate-400">
              Top 15 districts ranked by predicted incident volume.
            </p>

            <div className="overflow-x-auto">

              <table className="w-full text-left text-sm">

                <thead className="border-b border-slate-700 text-slate-400">
                  <tr>
                    <th className="p-3">Rank</th>
                    <th className="p-3">District</th>
                    <th className="p-3">Borough</th>
                    <th className="p-3">Predicted</th>
                    <th className="p-3">Actual</th>
                    <th className="p-3">Baseline</th>
                    <th className="p-3">Absolute Error</th>
                  </tr>
                </thead>

                <tbody>

                  {rankedDistricts.slice(0, 15).map(
                    (district, index) => (
                      <tr
                        key={district.district_id}
                        className="border-b border-slate-800 hover:bg-slate-800/50"
                      >

                        <td className="p-3 text-slate-400">
                          {index + 1}
                        </td>

                        <td className="p-3 font-medium text-white">
                          {district.district_id}
                        </td>

                        <td className="p-3 text-slate-300">
                          {formatBorough(district.borough)}
                        </td>

                        <td className="p-3 text-blue-400">
                          {district.predicted_district_demand.toFixed(2)}
                        </td>

                        <td className="p-3 text-emerald-400">
                          {district.actual_district_demand}
                        </td>

                        <td className="p-3 text-violet-400">
                          {district.historical_average.toFixed(2)}
                        </td>

                        <td className="p-3 text-amber-400">
                          {Math.abs(
                            district.predicted_district_demand -
                            district.actual_district_demand
                          ).toFixed(2)}
                        </td>

                      </tr>
                    )
                  )}

                </tbody>

              </table>

            </div>

          </section>

        </>
      )}

      {/* Model performance */}

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

        <h2 className="text-lg font-semibold text-white">
          XGBoost Model Performance
        </h2>

        <p className="mt-1 text-sm text-slate-400">
          Offline borough-level evaluation on held-out
          historical data from July–December 2018.
        </p>

        <div className="mt-6 grid grid-cols-2 gap-4 xl:grid-cols-4">

          {[
            ['Mean Absolute Error', '4.96'],
            ['Root Mean Squared Error', '6.58'],
            ['R² Score', '0.8888'],
            ['MAE Improvement', '5.84%'],
          ].map(([label, value]) => (
            <div
              key={label}
              className="rounded-lg bg-slate-800/60 p-5"
            >

              <p className="text-sm text-slate-400">
                {label}
              </p>

              <p className="mt-3 text-2xl font-bold text-blue-400">
                {value}
              </p>

            </div>
          ))}

        </div>

        <p className="mt-5 text-xs leading-relaxed text-slate-500">
          Improvement is measured against the historical
          average baseline using borough-level MAE.
          District forecasts distribute borough predictions
          using historical district demand proportions.
          District-level performance differs from borough-level
          performance.
        </p>

      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">

        <h2 className="font-semibold text-white">
          Forecasting Methodology and Limitations
        </h2>

        <p className="mt-2 text-sm leading-relaxed text-slate-400">
          Predictions are precomputed historical one-hour-ahead
          forecasts, not live predictions. The model uses
          historical lag features, rolling statistics and
          cyclical time features. Daylight saving transition
          periods and affected feature windows were excluded.
          Actual district counts exclude incidents with missing
          or inconsistent district identifiers, while predicted
          borough demand is distributed across mapped districts.
          This difference can introduce an upward bias when
          comparing district predictions with mapped actual counts.
          Results are intended for historical planning research only.
        </p>

      </section>

    </div>
  )
}