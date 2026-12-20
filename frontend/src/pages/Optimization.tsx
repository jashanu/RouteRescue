import { useEffect, useMemo, useState } from 'react'
import StrategyComparison from '../components/StrategyComparison'
import {
  Ambulance,
  Target,
  Clock,
  MapPin,
  AlertCircle,
  Play,
} from 'lucide-react'
import {
  MapContainer,
  GeoJSON,
  CircleMarker,
  Popup,
  useMap,
} from 'react-leaflet'
import L from 'leaflet'
import type { FeatureCollection } from 'geojson'
import api from '../services/api'

interface SelectedLocation {
  district_id: number
  borough: string
  latitude: number
  longitude: number
  ambulances: number
  local_demand: number
}

interface RegionCoverage {
  district_id: number
  borough: string
  region_type: string
  latitude: number
  longitude: number
  estimated_demand: number
  actual_demand: number
  covered: boolean
  selected_location: boolean
  nearest_ambulance_district: number
  estimated_travel_minutes: number
}

interface OptimizationResult {
  timestamp: string
  algorithm: string
  demand_source: string
  fleet_size: number
  threshold_minutes: number
  solver_status: string
  optimality_gap_percentage: number | null
  execution_time_seconds: number
  total_regions: number
  candidate_locations: number
  metrics: {
    predicted_coverage_percentage: number
    actual_coverage_percentage: number | null
  }
  selected_locations: SelectedLocation[]
  region_coverage: RegionCoverage[]
}

interface AvailableHours {
  total_hours: number
  available_hours: string[]
}

function formatBorough(borough: string) {
  if (borough === 'RICHMOND / STATEN ISLAND') {
    return 'Staten Island'
  }

  return borough.charAt(0) +
    borough.slice(1).toLowerCase()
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

const inputClass =
  'w-full rounded-lg border border-slate-700 bg-slate-800 p-3 text-sm text-white'

export default function Optimization() {
  const [availableHours, setAvailableHours] =
    useState<string[]>([])

  const [geojson, setGeojson] =
    useState<FeatureCollection | null>(null)

  const [date, setDate] = useState('2018-07-02')
  const [hour, setHour] = useState('14:00:00')

  const [fleetSize, setFleetSize] = useState(10)
  const [threshold, setThreshold] = useState(15)

  const [demandSource, setDemandSource] =
    useState<'xgboost' | 'historical'>('xgboost')

  const [algorithm, setAlgorithm] =
    useState<'ortools' | 'greedy'>('ortools')

  const [result, setResult] =
    useState<OptimizationResult | null>(null)

  const [selectedRegion, setSelectedRegion] =
    useState<RegionCoverage | null>(null)

  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')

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
        setError('Unable to initialize optimization page.')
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

  const coverageLookup = useMemo(
    () => new Map(
      (result?.region_coverage || []).map(
        region => [region.district_id, region]
      )
    ),
    [result]
  )

  async function runOptimization() {
    setRunning(true)
    setError('')
    setResult(null)
    setSelectedRegion(null)

    try {
      const response =
        await api.post<OptimizationResult>(
          '/optimization/run',
          {
            timestamp: `${date}T${hour}`,
            fleet_size: fleetSize,
            threshold_minutes: threshold,
            demand_source: demandSource,
            algorithm,
          },
          {
            timeout: 60000,
          }
        )

      setResult(response.data)
    } catch {
      setError(
        'Optimization failed. Check the backend terminal and try again.'
      )
    } finally {
      setRunning(false)
    }
  }

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <p className="animate-pulse text-blue-400">
          Loading optimization platform...
        </p>
      </div>
    )
  }

  const coveredRegions =
    result?.region_coverage.filter(
      region => region.covered
    ).length || 0

  const totalDemand =
    result?.region_coverage.reduce(
      (sum, region) => sum + region.estimated_demand,
      0
    ) || 0

  const coveredDemand =
    result?.region_coverage
      .filter(region => region.covered)
      .reduce(
        (sum, region) => sum + region.estimated_demand,
        0
      ) || 0

  const weightedTravelTime =
    result && totalDemand > 0
      ? result.region_coverage.reduce(
          (sum, region) =>
            sum +
            region.estimated_demand *
            region.estimated_travel_minutes,
          0
        ) / totalDemand
      : 0

  const metrics = result ? [
    {
      label: 'Predicted Demand Coverage',
      value:
        `${result.metrics.predicted_coverage_percentage.toFixed(2)}%`,
      icon: Target,
      color: 'text-emerald-400',
    },
    {
      label: 'Actual Demand Coverage',
      value:
        result.metrics.actual_coverage_percentage == null
          ? 'N/A'
          : `${result.metrics.actual_coverage_percentage.toFixed(2)}%`,
      icon: Target,
      color: 'text-blue-400',
    },
    {
      label: 'Geographic Regions Covered',
      value: `${coveredRegions} / ${result.total_regions}`,
      icon: MapPin,
      color: 'text-violet-400',
    },
    {
      label: 'Weighted Estimated Travel Time',
      value: `${weightedTravelTime.toFixed(2)} min`,
      icon: Clock,
      color: 'text-amber-400',
    },
  ] : []

  return (
    <div className="space-y-8">

      {/* Page heading */}

      <div>
        <h1 className="text-3xl font-bold text-white">
          Ambulance Optimization
        </h1>

        <p className="mt-2 text-slate-400">
          Simulate ambulance allocation to maximize
          geographic emergency demand coverage.
        </p>
      </div>

      {/* Configuration */}

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

        <h2 className="text-lg font-semibold text-white">
          Scenario Configuration
        </h2>

        <p className="mt-1 text-sm text-slate-400">
          Configure the historical demand and simulated
          resource allocation parameters.
        </p>

        <fieldset
          disabled={running}
          className="mt-6 space-y-6"
        >

          <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-4">

            <div>
              <label className="mb-2 block text-sm text-slate-400">
                Scenario Date
              </label>

              <select
                value={date}
                className={inputClass}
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
              >
                {availableDates.map(value => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-2 block text-sm text-slate-400">
                Scenario Hour (NYC local time)
              </label>

              <select
                value={hour}
                onChange={event =>
                  setHour(event.target.value)
                }
                className={inputClass}
              >
                {hoursForDate.map(value => (
                  <option key={value} value={value}>
                    {value.slice(0, 5)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-2 block text-sm text-slate-400">
                Demand Source
              </label>

              <select
                value={demandSource}
                onChange={event =>
                  setDemandSource(
                    event.target.value as typeof demandSource
                  )
                }
                className={inputClass}
              >
                <option value="xgboost">
                  XGBoost Forecast
                </option>

                <option value="historical">
                  Historical Average
                </option>
              </select>
            </div>

            <div>
              <label className="mb-2 block text-sm text-slate-400">
                Optimization Algorithm
              </label>

              <select
                value={algorithm}
                onChange={event =>
                  setAlgorithm(
                    event.target.value as typeof algorithm
                  )
                }
                className={inputClass}
              >
                <option value="ortools">
                  OR-Tools (CP-SAT)
                </option>

                <option value="greedy">
                  Greedy Heuristic
                </option>
              </select>
            </div>

          </div>

          {/* Scenario sliders */}

          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">

            <div className="rounded-lg bg-slate-800/60 p-5">

              <div className="flex justify-between">
                <label className="text-sm text-slate-300">
                  Available Ambulances
                </label>

                <span className="font-bold text-blue-400">
                  {fleetSize}
                </span>
              </div>

              <input
                type="range"
                min={1}
                max={59}
                step={1}
                value={fleetSize}
                onChange={event =>
                  setFleetSize(Number(event.target.value))
                }
                className="mt-5 w-full accent-blue-500"
              />

              <div className="mt-2 flex justify-between text-xs text-slate-500">
                <span>1 ambulance</span>
                <span>59 ambulances</span>
              </div>

            </div>

            <div className="rounded-lg bg-slate-800/60 p-5">

              <div className="flex justify-between">
                <label className="text-sm text-slate-300">
                  Estimated Travel-Time Threshold
                </label>

                <span className="font-bold text-emerald-400">
                  {threshold} min
                </span>
              </div>

              <input
                type="range"
                min={3}
                max={60}
                step={1}
                value={threshold}
                onChange={event =>
                  setThreshold(Number(event.target.value))
                }
                className="mt-5 w-full accent-emerald-500"
              />

              <div className="mt-2 flex justify-between text-xs text-slate-500">
                <span>3 minutes</span>
                <span>60 minutes</span>
              </div>

            </div>

          </div>

          <button
            onClick={runOptimization}
            disabled={
              running ||
              !hoursForDate.includes(hour) ||
              !geojson
            }
            className="flex items-center gap-2 rounded-lg bg-blue-600 px-6 py-3 font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
          >
            <Play size={18} />

            {running
              ? 'Optimizing...'
              : 'Run Optimization'}
          </button>

        </fieldset>

      </section>

      {error && (
        <div className="flex items-center gap-3 rounded-xl border border-red-900 bg-red-950/30 p-5 text-red-400">
          <AlertCircle size={22} />
          {error}
        </div>
      )}

      {running && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-12 text-center">

          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-slate-700 border-t-blue-500" />

          <h2 className="mt-5 font-semibold text-white">
            Running Allocation Optimization
          </h2>

          <p className="mt-2 text-sm text-slate-400">
            Evaluating candidate locations and
            simulated demand coverage...
          </p>

        </div>
      )}

      {!result && !running && !error && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-12 text-center">

          <Ambulance
            size={42}
            className="mx-auto text-blue-400"
          />

          <h2 className="mt-4 text-lg font-semibold text-white">
            Ready to Optimize
          </h2>

          <p className="mt-2 text-sm text-slate-400">
            Configure your scenario and run the
            optimization engine.
          </p>

        </div>
      )}

      {result && (
        <>

          {/* Scenario results */}

          <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">

            <div className="flex flex-wrap items-center justify-between gap-4">

              <div>
                <h2 className="font-semibold text-white">
                  Optimization Results
                </h2>

                <p className="mt-2 text-sm text-slate-400">
                  {result.timestamp.replace('T', ' ')}
                  {' | '}
                  {result.fleet_size} ambulances
                  {' | '}
                  {result.threshold_minutes} minute threshold
                  {' | '}
                  {result.demand_source === 'xgboost'
                    ? 'XGBoost'
                    : 'Historical Average'}
                  {' | '}
                  {result.algorithm === 'ortools'
                    ? 'OR-Tools'
                    : 'Greedy'}
                </p>
              </div>

              <span className="rounded-lg bg-slate-800 px-4 py-2 text-sm font-semibold text-emerald-400">
                {result.solver_status}
              </span>

            </div>

            <p className="mt-3 text-xs text-slate-500">
              Execution time:
              {' '}
              {result.execution_time_seconds.toFixed(3)} seconds

              {result.optimality_gap_percentage != null &&
                ` | Optimality gap: ${
                  result.optimality_gap_percentage.toFixed(2)
                }%`}
            </p>

          </section>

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

          {/* Demand coverage */}

          <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

            <h2 className="text-lg font-semibold text-white">
              Demand Coverage Breakdown
            </h2>

            <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-3">

              {[
                ['Total Estimated Demand', totalDemand, 'text-blue-400'],
                ['Covered Demand', coveredDemand, 'text-emerald-400'],
                ['Uncovered Demand', totalDemand - coveredDemand, 'text-red-400'],
              ].map(([label, value, color]) => (
                <div
                  key={label}
                  className="rounded-lg bg-slate-800/60 p-5"
                >
                  <p className="text-sm text-slate-400">
                    {label}
                  </p>

                  <p className={`mt-3 text-2xl font-bold ${color}`}>
                    {Number(value).toFixed(2)}
                  </p>
                </div>
              ))}

            </div>

            <div className="mt-6 flex h-5 overflow-hidden rounded-full bg-red-500">

              <div
                className="bg-emerald-500"
                style={{
                  width: `${
                    result.metrics.predicted_coverage_percentage
                  }%`,
                }}
              />

            </div>

            <div className="mt-3 flex justify-between text-sm">

              <span className="text-emerald-400">
                Covered:
                {' '}
                {result.metrics.predicted_coverage_percentage.toFixed(2)}%
              </span>

              <span className="text-red-400">
                Uncovered:
                {' '}
                {(100 - result.metrics.predicted_coverage_percentage).toFixed(2)}%
              </span>

            </div>

          </section>

          {/* Interactive optimization map */}

          {geojson && (
            <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

              <h2 className="text-lg font-semibold text-white">
                Ambulance Allocation and Coverage Map
              </h2>

              <p className="mt-1 text-sm text-slate-400">
                Green regions are covered within the
                selected estimated travel-time threshold.
              </p>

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
                    data={geojson}
                    style={feature => {
                      const region = coverageLookup.get(
                        Number(
                          feature?.properties?.district_id
                        )
                      )

                      return {
                        fillColor: region
                          ? region.covered
                            ? '#10b981'
                            : '#ef4444'
                          : '#94a3b8',
                        color: '#475569',
                        weight: 1,
                        fillOpacity: 0.65,
                      }
                    }}
                    onEachFeature={(feature, layer) => {
                      const region = coverageLookup.get(
                        Number(
                          feature.properties?.district_id
                        )
                      )

                      if (!region) return

                      const popup =
                        document.createElement('div')

                      popup.textContent =
                        `District ${region.district_id} | ` +
                        `${region.covered ? 'Covered' : 'Uncovered'} | ` +
                        `Estimated travel: ${region.estimated_travel_minutes.toFixed(2)} min`

                      layer.bindPopup(popup)

                      layer.on('click', () => {
                        setSelectedRegion(region)
                      })
                    }}
                  />

                  {result.selected_locations.map(location => (
                    <CircleMarker
                      key={location.district_id}
                      center={[
                        location.latitude,
                        location.longitude,
                      ]}
                      radius={8}
                      pathOptions={{
                        color: '#ffffff',
                        weight: 3,
                        fillColor: '#2563eb',
                        fillOpacity: 1,
                      }}
                    >

                      <Popup>
                        <strong>
                          Simulated Ambulance Location
                        </strong>

                        <div>
                          District {location.district_id}
                        </div>

                        <div>
                          {formatBorough(location.borough)}
                        </div>

                        <div>
                          Ambulances: {location.ambulances}
                        </div>

                        <div>
                          Local estimated demand:
                          {' '}
                          {location.local_demand.toFixed(2)}
                        </div>
                      </Popup>

                    </CircleMarker>
                  ))}

                </MapContainer>

              </div>

              {/* Map legend */}

              <div className="mt-5 flex flex-wrap gap-6">

                {[
                  ['Covered Region', '#10b981'],
                  ['Uncovered Region', '#ef4444'],
                  ['Selected Ambulance Location', '#2563eb'],
                ].map(([label, color]) => (
                  <div
                    key={label}
                    className="flex items-center gap-2 text-sm text-slate-400"
                  >

                    <span
                      className="h-4 w-4 rounded-sm"
                      style={{ backgroundColor: color }}
                    />

                    {label}

                  </div>
                ))}

              </div>

              {selectedRegion && (
                <div className="mt-6 rounded-lg bg-slate-800 p-5">

                  <h3 className="font-semibold text-white">
                    District {selectedRegion.district_id}
                    {' — '}
                    {formatBorough(selectedRegion.borough)}
                  </h3>

                  <div className="mt-4 grid grid-cols-2 gap-5 xl:grid-cols-4">

                    {[
                      [
                        'Coverage Status',
                        selectedRegion.covered
                          ? 'Covered'
                          : 'Uncovered',
                      ],
                      [
                        'Estimated Demand',
                        selectedRegion.estimated_demand.toFixed(2),
                      ],
                      [
                        'Nearest Ambulance District',
                        selectedRegion.nearest_ambulance_district,
                      ],
                      [
                        'Estimated Travel Time',
                        `${selectedRegion.estimated_travel_minutes.toFixed(2)} min`,
                      ],
                    ].map(([label, value]) => (
                      <div key={label}>
                        <p className="text-sm text-slate-400">
                          {label}
                        </p>

                        <p className="mt-2 text-xl font-bold text-white">
                          {value}
                        </p>
                      </div>
                    ))}

                  </div>

                </div>
              )}

            </section>
          )}

          {/* Selected ambulance locations */}

          <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

            <h2 className="text-lg font-semibold text-white">
              Selected Ambulance Locations
            </h2>

            <p className="mb-6 mt-1 text-sm text-slate-400">
              Representative district locations selected
              by the optimization engine.
            </p>

            <div className="overflow-x-auto">

              <table className="w-full text-left text-sm">

                <thead className="border-b border-slate-700 text-slate-400">
                  <tr>
                    <th className="p-3">District</th>
                    <th className="p-3">Borough</th>
                    <th className="p-3">Ambulances</th>
                    <th className="p-3">Local Demand</th>
                    <th className="p-3">Latitude</th>
                    <th className="p-3">Longitude</th>
                  </tr>
                </thead>

                <tbody>

                  {result.selected_locations.map(location => (
                    <tr
                      key={location.district_id}
                      className="border-b border-slate-800 hover:bg-slate-800/50"
                    >

                      <td className="p-3 font-medium text-white">
                        {location.district_id}
                      </td>

                      <td className="p-3 text-slate-300">
                        {formatBorough(location.borough)}
                      </td>

                      <td className="p-3 text-blue-400">
                        {location.ambulances}
                      </td>

                      <td className="p-3 text-slate-300">
                        {location.local_demand.toFixed(2)}
                      </td>

                      <td className="p-3 text-slate-400">
                        {location.latitude.toFixed(5)}
                      </td>

                      <td className="p-3 text-slate-400">
                        {location.longitude.toFixed(5)}
                      </td>

                    </tr>
                  ))}

                </tbody>

              </table>

            </div>

          </section>

        </>
      )}
          {result && (
        <StrategyComparison
          key={JSON.stringify([
            result.timestamp,
            result.fleet_size,
            result.threshold_minutes,
            result.demand_source,
            result.algorithm,
          ])}
          scenario={{
            timestamp: result.timestamp,
            fleet_size: result.fleet_size,
            threshold_minutes: result.threshold_minutes,
            demand_source: result.demand_source,
            algorithm: result.algorithm,
          }}
        />
      )}
      {/* Methodology */}

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

        <h2 className="font-semibold text-white">
          Optimization Methodology
        </h2>

        <p className="mt-3 text-sm leading-relaxed text-slate-400">
          RouteRescue implements the Maximum Coverage
          Location Problem (MCLP). The objective is to
          maximize estimated emergency demand coverage
          while respecting the available fleet size and
          estimated travel-time threshold.
        </p>

        <p className="mt-3 text-sm leading-relaxed text-slate-400">
          OR-Tools uses constraint programming to search
          for high-quality allocations. A FEASIBLE result
          is not necessarily proven optimal. The greedy
          heuristic selects locations based on incremental
          demand coverage.
        </p>

        <p className="mt-3 text-sm leading-relaxed text-slate-400">
          Travel times are simulated using geographic
          distances, a 1.4 distance adjustment factor,
          an assumed speed of 30 km/h and a fixed
          three-minute overhead. These assumptions are
          not calibrated against actual road conditions.
          Candidate locations are representative district
          points, not real ambulance stations.
        </p>

        <p className="mt-3 text-sm leading-relaxed text-amber-400">
          Historical planning simulation only. Coverage
          does not account for ambulance availability,
          concurrent incidents, traffic or operational
          dispatch constraints. It is not a guarantee
          of emergency response performance.
        </p>

      </section>

    </div>
  )
}