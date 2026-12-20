import { useEffect, useMemo, useState } from 'react'
import {
  MapContainer,
  GeoJSON,
  CircleMarker,
  Popup,
  useMap,
} from 'react-leaflet'
import {
  MapPin,
  Map,
  Layers,
  Ambulance,
  AlertCircle,
} from 'lucide-react'
import L from 'leaflet'
import type { FeatureCollection } from 'geojson'
import api from '../services/api'

interface District {
  district_id: number
  district_borough: string
  region_type: string
  latitude: number
  longitude: number
  area_sq_km: number
}

interface Location {
  district_id: number
  district_borough: string
  region_type: string
  latitude: number
  longitude: number
}

const boroughColors: Record<string, string> = {
  MANHATTAN: '#3b82f6',
  BRONX: '#10b981',
  BROOKLYN: '#8b5cf6',
  QUEENS: '#f59e0b',
  'RICHMOND / STATEN ISLAND': '#ec4899',
}

function formatBorough(borough: string) {
  if (borough === 'RICHMOND / STATEN ISLAND') {
    return 'Staten Island'
  }

  return (
    borough.charAt(0) +
    borough.slice(1).toLowerCase()
  )
}

function FitBounds({
  data,
}: {
  data: FeatureCollection
}) {
  const map = useMap()

  useEffect(() => {
    const layer = L.geoJSON(data)
    const bounds = layer.getBounds()

    if (bounds.isValid()) {
      map.fitBounds(bounds, {
        padding: [20, 20],
      })
    }
  }, [data, map])

  return null
}

export default function GeographicAnalysis() {
  const [districts, setDistricts] = useState<District[]>([])
  const [locations, setLocations] = useState<Location[]>([])
  const [geojson, setGeojson] =
    useState<FeatureCollection | null>(null)

  const [selectedBorough, setSelectedBorough] =
    useState('ALL')

  const [showLocations, setShowLocations] =
    useState(true)

  const [selectedDistrict, setSelectedDistrict] =
    useState<District | null>(null)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    async function loadGeography() {
      try {
        const [
          districtResponse,
          geojsonResponse,
          locationResponse,
        ] = await Promise.all([
          api.get<District[]>('/geography/districts'),
          api.get<FeatureCollection>(
            '/geography/districts/geojson'
          ),
          api.get<Location[]>('/geography/locations'),
        ])

        setDistricts(districtResponse.data)
        setGeojson(geojsonResponse.data)
        setLocations(locationResponse.data)
      } catch {
        setError('Unable to load geographic data.')
      } finally {
        setLoading(false)
      }
    }

    loadGeography()
  }, [])

  const filteredDistricts = useMemo(() => {
    return districts.filter(
      district =>
        selectedBorough === 'ALL' ||
        district.district_borough === selectedBorough
    )
  }, [districts, selectedBorough])

  const filteredLocations = useMemo(() => {
    return locations.filter(
      location =>
        selectedBorough === 'ALL' ||
        location.district_borough === selectedBorough
    )
  }, [locations, selectedBorough])

  const filteredGeojson = useMemo<FeatureCollection | null>(
    () => {
      if (!geojson) return null

      return {
        ...geojson,
        features: geojson.features.filter(
          feature =>
            selectedBorough === 'ALL' ||
            feature.properties?.district_borough ===
              selectedBorough
        ),
      }
    },
    [geojson, selectedBorough]
  )

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <p className="animate-pulse text-blue-400">
          Loading geographic boundaries...
        </p>
      </div>
    )
  }

  if (error || !filteredGeojson) {
    return (
      <div className="flex items-center gap-3 rounded-xl border border-red-900 bg-red-950/30 p-6 text-red-400">
        <AlertCircle size={24} />
        {error || 'Geographic data unavailable.'}
      </div>
    )
  }

  const communityDistricts = filteredDistricts.filter(
    district =>
      district.region_type === 'Community District'
  ).length

  const jointInterestAreas =
    filteredDistricts.length - communityDistricts

  const totalArea = filteredDistricts.reduce(
    (sum, district) => sum + district.area_sq_km,
    0
  )

  const metrics = [
    {
      label: 'Geographic Regions',
      value: filteredDistricts.length,
      icon: Map,
      color: 'text-blue-400',
    },
    {
      label: 'Community Districts',
      value: communityDistricts,
      icon: Layers,
      color: 'text-emerald-400',
    },
    {
      label: 'Joint Interest Areas',
      value: jointInterestAreas,
      icon: MapPin,
      color: 'text-violet-400',
    },
    {
      label: 'Candidate Locations',
      value: filteredLocations.length,
      icon: Ambulance,
      color: 'text-amber-400',
    },
  ]

  return (
    <div className="space-y-8">

      {/* Page heading */}

      <div>
        <h1 className="text-3xl font-bold text-white">
          Geographic Analysis
        </h1>

        <p className="mt-2 text-slate-400">
          Explore NYC geographic regions and candidate
          ambulance allocation locations.
        </p>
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
            </div>
          )
        })}

      </div>

      {/* Map controls */}

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

        <div className="flex flex-wrap items-center justify-between gap-4">

          <div>
            <h2 className="text-lg font-semibold text-white">
              NYC Geographic Coverage
            </h2>

            <p className="mt-1 text-sm text-slate-400">
              Select a borough or click a district to
              explore its geographic information.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4">

            <select
              value={selectedBorough}
              onChange={event => {
                setSelectedBorough(event.target.value)
                setSelectedDistrict(null)
              }}
              className="rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-sm text-white"
            >
              <option value="ALL">
                All Boroughs
              </option>

              {Object.keys(boroughColors).map(borough => (
                <option
                  key={borough}
                  value={borough}
                >
                  {formatBorough(borough)}
                </option>
              ))}
            </select>

            <label className="flex items-center gap-2 text-sm text-slate-300">

              <input
                type="checkbox"
                checked={showLocations}
                onChange={event =>
                  setShowLocations(event.target.checked)
                }
                className="h-4 w-4 accent-blue-500"
              />

              Candidate Locations

            </label>

          </div>

        </div>

        {/* Interactive map */}

        <div className="relative isolate mt-6 h-[600px] overflow-hidden rounded-xl border border-slate-700">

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

            <FitBounds data={filteredGeojson} />

            <GeoJSON
              key={selectedBorough}
              data={filteredGeojson}
              style={feature => ({
                fillColor:
                  boroughColors[
                    feature?.properties?.district_borough
                  ] || '#64748b',
                color: '#334155',
                weight: 1,
                fillOpacity: 0.55,
              })}
              onEachFeature={(feature, layer) => {
                const properties = feature.properties

                if (!properties) return

                const district = districts.find(
                  item =>
                    item.district_id ===
                    Number(properties.district_id)
                )

                if (!district) return

                const popup = document.createElement('div')

                const heading =
                  document.createElement('strong')

                heading.textContent =
                  `District ${district.district_id}`

                popup.appendChild(heading)

                const details = [
                  formatBorough(district.district_borough),
                  district.region_type,
                  `Area: ${district.area_sq_km.toFixed(2)} km²`,
                ]

                details.forEach(detail => {
                  const paragraph =
                    document.createElement('div')

                  paragraph.textContent = detail
                  popup.appendChild(paragraph)
                })

                layer.bindPopup(popup)

                layer.on({
                  click: () => {
                    setSelectedDistrict(district)
                  },
                  mouseover: () => {
                    if (layer instanceof L.Path) {
                      layer.setStyle({
                        weight: 3,
                        fillOpacity: 0.8,
                      })
                    }
                  },
                  mouseout: () => {
                    if (layer instanceof L.Path) {
                      layer.setStyle({
                        weight: 1,
                        fillOpacity: 0.55,
                      })
                    }
                  },
                })
              }}
            />

            {showLocations &&
              filteredLocations.map(location => (
                <CircleMarker
                  key={location.district_id}
                  center={[
                    location.latitude,
                    location.longitude,
                  ]}
                  radius={5}
                  pathOptions={{
                    color: '#ffffff',
                    weight: 2,
                    fillColor: '#0f172a',
                    fillOpacity: 1,
                  }}
                  eventHandlers={{
                    click: () => {
                      setSelectedDistrict(
                        districts.find(
                          district =>
                            district.district_id ===
                            location.district_id
                        ) || null
                      )
                    },
                  }}
                >
                  <Popup>
                    <strong>
                      Candidate Location
                    </strong>

                    <div>
                      District {location.district_id}
                    </div>

                    <div>
                      {formatBorough(
                        location.district_borough
                      )}
                    </div>

                    <div>
                      Simulated allocation point
                    </div>
                  </Popup>
                </CircleMarker>
              ))}

          </MapContainer>

        </div>

        {/* Map legend */}

        <div className="mt-5 flex flex-wrap gap-5">

          {Object.entries(boroughColors).map(
            ([borough, color]) => (
              <div
                key={borough}
                className="flex items-center gap-2 text-sm text-slate-400"
              >
                <span
                  className="h-3 w-3 rounded-sm"
                  style={{ backgroundColor: color }}
                />

                {formatBorough(borough)}
              </div>
            )
          )}

          {showLocations && (
            <div className="flex items-center gap-2 text-sm text-slate-400">

              <span className="h-3 w-3 rounded-full border-2 border-white bg-slate-950" />

              Candidate Location

            </div>
          )}

        </div>

      </section>

      {/* District information */}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">

        <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

          <h2 className="text-lg font-semibold text-white">
            Selected District
          </h2>

          {selectedDistrict ? (
            <div className="mt-5 space-y-4">

              {[
                [
                  'District ID',
                  selectedDistrict.district_id,
                ],
                [
                  'Borough',
                  formatBorough(
                    selectedDistrict.district_borough
                  ),
                ],
                [
                  'Region Type',
                  selectedDistrict.region_type,
                ],
                [
                  'Area',
                  `${selectedDistrict.area_sq_km.toFixed(2)} km²`,
                ],
                [
                  'Latitude',
                  selectedDistrict.latitude.toFixed(5),
                ],
                [
                  'Longitude',
                  selectedDistrict.longitude.toFixed(5),
                ],
              ].map(([label, value]) => (
                <div
                  key={label}
                  className="flex justify-between border-b border-slate-800 pb-3 text-sm"
                >
                  <span className="text-slate-400">
                    {label}
                  </span>

                  <span className="font-medium text-white">
                    {value}
                  </span>
                </div>
              ))}

            </div>
          ) : (
            <p className="mt-5 text-sm text-slate-400">
              Click a district on the map to view its
              geographic details.
            </p>
          )}

        </section>

        <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">

          <h2 className="text-lg font-semibold text-white">
            Geographic Summary
          </h2>

          <div className="mt-5 space-y-4">

            <div className="rounded-lg bg-slate-800/60 p-4">

              <p className="text-sm text-slate-400">
                Selected Geographic Area
              </p>

              <p className="mt-2 text-2xl font-bold text-blue-400">
                {totalArea.toFixed(2)} km²
              </p>

            </div>

            <div className="rounded-lg bg-slate-800/60 p-4">

              <p className="text-sm text-slate-400">
                Candidate Locations
              </p>

              <p className="mt-2 text-2xl font-bold text-emerald-400">
                {filteredLocations.length}
              </p>

              <p className="mt-2 text-xs text-slate-400">
                One representative allocation point per
                regular community district.
              </p>

            </div>

          </div>

        </section>

      </div>

      {/* Geographic limitations */}

      <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">

        <h2 className="font-semibold text-white">
          Geographic Methodology
        </h2>

        <p className="mt-2 text-sm leading-relaxed text-slate-400">
          District boundaries are retrieved from PostgreSQL
          using PostGIS. Candidate locations are geometric
          representative points within regular community
          districts, not actual ambulance stations.
          Joint Interest Areas are included as demand
          regions but excluded as candidate allocation
          locations. Geographic coverage and travel times
          are simulated and do not represent real-world
          emergency response guarantees.
        </p>

      </section>

    </div>
  )
}