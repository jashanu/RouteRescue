import { useState } from 'react'
import { BarChart3, AlertCircle } from 'lucide-react'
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
import api from '../services/api'

interface Scenario {
  timestamp: string
  fleet_size: number
  threshold_minutes: number
  demand_source: string
  algorithm: string
}

interface Strategy {
  strategy: string
  predicted_coverage_percentage: number
  actual_coverage_percentage: number | null
  execution_time_seconds: number
  solver_status: string
  optimality_gap_percentage: number | null
}

interface ComparisonResult {
  timestamp: string
  fleet_size: number
  threshold_minutes: number
  demand_source: string
  best_strategy: string
  improvement_over_random_pp: number
  total_execution_time_seconds: number
  strategies: Strategy[]
}

const tooltipStyle = {
  backgroundColor: '#1e293b',
  border: '1px solid #334155',
  borderRadius: '8px',
  color: '#ffffff',
}

export default function StrategyComparison({
  scenario,
}: {
  scenario: Scenario
}) {
  const [result, setResult] =
    useState<ComparisonResult | null>(null)

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function compareStrategies() {
    setLoading(true)
    setError('')
    setResult(null)

    try {
      const response = await api.post<ComparisonResult>(
        '/optimization/compare',
        scenario,
        { timeout: 60000 }
      )

      setResult(response.data)
    } catch {
      setError(
        'Unable to compare strategies. Check the backend and try again.'
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="space-y-6 rounded-xl border border-slate-800 bg-slate-900 p-6">

      <div className="flex flex-wrap items-center justify-between gap-4">

        <div>
          <h2 className="text-lg font-semibold text-white">
            Allocation Strategy Comparison
          </h2>

          <p className="mt-1 text-sm text-slate-400">
            Compare four allocation strategies using
            the same historical scenario.
          </p>
        </div>

        <button
          onClick={compareStrategies}
          disabled={loading}
          className="flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-3 font-medium text-white hover:bg-blue-500 disabled:opacity-50"
        >
          <BarChart3 size={18} />

          {loading
            ? 'Comparing Strategies...'
            : 'Compare Strategies'}
        </button>

      </div>

      <p className="text-sm text-slate-400">
        {scenario.timestamp.replace('T', ' ')}
        {' | '}
        {scenario.fleet_size} ambulances
        {' | '}
        {scenario.threshold_minutes} minute threshold
        {' | '}
        {scenario.demand_source === 'xgboost'
          ? 'XGBoost'
          : 'Historical Average'}
      </p>

      {error && (
        <div className="flex items-center gap-3 rounded-lg bg-red-950/30 p-4 text-red-400">
          <AlertCircle size={20} />
          {error}
        </div>
      )}

      {loading && (
        <div className="py-10 text-center">

          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-slate-700 border-t-blue-500" />

          <p className="mt-4 text-slate-400">
            Evaluating all four allocation strategies...
          </p>

        </div>
      )}

      {!result && !loading && !error && (
        <div className="rounded-lg bg-slate-800/50 p-6 text-center text-sm text-slate-400">
          Click Compare Strategies to evaluate
          optimization performance against alternative
          allocation methods.
        </div>
      )}

      {result && (
        <>

          {/* Summary cards */}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">

            <div className="rounded-lg bg-slate-800/60 p-5">
              <p className="text-sm text-slate-400">
                Best Estimated Coverage Strategy
              </p>

              <p className="mt-3 text-2xl font-bold text-emerald-400">
                {result.best_strategy}
              </p>
            </div>

            <div className="rounded-lg bg-slate-800/60 p-5">
              <p className="text-sm text-slate-400">
                Improvement Over Random
              </p>

              <p className="mt-3 text-2xl font-bold text-blue-400">
                {result.improvement_over_random_pp.toFixed(2)} pp
              </p>
            </div>

            <div className="rounded-lg bg-slate-800/60 p-5">
              <p className="text-sm text-slate-400">
                Total Comparison Time
              </p>

              <p className="mt-3 text-2xl font-bold text-violet-400">
                {result.total_execution_time_seconds.toFixed(2)} s
              </p>
            </div>

          </div>

          {/* Coverage comparison chart */}

          <div>

            <h3 className="mb-2 font-semibold text-white">
              Demand Coverage by Strategy
            </h3>

            <p className="mb-5 text-sm text-slate-400">
              Estimated and actual mapped demand coverage.
            </p>

            <div className="h-80">

              <ResponsiveContainer width="100%" height="100%">

                <BarChart data={result.strategies}>

                  <CartesianGrid
                    stroke="#1e293b"
                    strokeDasharray="3 3"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="strategy"
                    stroke="#94a3b8"
                    fontSize={12}
                  />

                  <YAxis
                    domain={[0, 100]}
                    stroke="#94a3b8"
                    tickFormatter={value => `${value}%`}
                  />

                  <Tooltip contentStyle={tooltipStyle} />

                  <Legend />

                  <Bar
                    dataKey="predicted_coverage_percentage"
                    name="Estimated Coverage (%)"
                    fill="#3b82f6"
                    radius={[4, 4, 0, 0]}
                  />

                  <Bar
                    dataKey="actual_coverage_percentage"
                    name="Actual Coverage (%)"
                    fill="#10b981"
                    radius={[4, 4, 0, 0]}
                  />

                </BarChart>

              </ResponsiveContainer>

            </div>

          </div>

          {/* Execution time chart */}

          <div>

            <h3 className="mb-5 font-semibold text-white">
              Execution Time Comparison
            </h3>

            <div className="h-64">

              <ResponsiveContainer width="100%" height="100%">

                <BarChart data={result.strategies}>

                  <CartesianGrid
                    stroke="#1e293b"
                    strokeDasharray="3 3"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="strategy"
                    stroke="#94a3b8"
                    fontSize={12}
                  />

                  <YAxis
                    stroke="#94a3b8"
                    tickFormatter={value => `${value}s`}
                  />

                  <Tooltip contentStyle={tooltipStyle} />

                  <Bar
                    dataKey="execution_time_seconds"
                    name="Execution Time (seconds)"
                    fill="#8b5cf6"
                    radius={[4, 4, 0, 0]}
                  />

                </BarChart>

              </ResponsiveContainer>

            </div>

          </div>

          {/* Detailed results */}

          <div className="overflow-x-auto">

            <table className="w-full text-left text-sm">

              <thead className="border-b border-slate-700 text-slate-400">

                <tr>
                  <th className="p-3">Rank</th>
                  <th className="p-3">Strategy</th>
                  <th className="p-3">Estimated Coverage</th>
                  <th className="p-3">Actual Coverage</th>
                  <th className="p-3">Execution Time</th>
                  <th className="p-3">Solver Status</th>
                  <th className="p-3">Optimality Gap</th>
                </tr>

              </thead>

              <tbody>

                {result.strategies.map((strategy, index) => (
                  <tr
                    key={strategy.strategy}
                    className="border-b border-slate-800 hover:bg-slate-800/50"
                  >

                    <td className="p-3 text-slate-400">
                      {index + 1}
                    </td>

                    <td className="p-3 font-semibold text-white">
                      {strategy.strategy}
                    </td>

                    <td className="p-3 text-blue-400">
                      {strategy.predicted_coverage_percentage.toFixed(2)}%
                    </td>

                    <td className="p-3 text-emerald-400">
                      {strategy.actual_coverage_percentage == null
                        ? 'N/A'
                        : `${strategy.actual_coverage_percentage.toFixed(2)}%`}
                    </td>

                    <td className="p-3 text-violet-400">
                      {strategy.execution_time_seconds.toFixed(4)} s
                    </td>

                    <td className="p-3 text-slate-300">
                      {strategy.solver_status}
                    </td>

                    <td className="p-3 text-slate-300">
                      {strategy.optimality_gap_percentage == null
                        ? 'N/A'
                        : `${strategy.optimality_gap_percentage.toFixed(2)}%`}
                    </td>

                  </tr>
                ))}

              </tbody>

            </table>

          </div>

          <div className="rounded-lg bg-slate-800/60 p-5">

            <h3 className="font-semibold text-white">
              Interpretation
            </h3>

            <p className="mt-3 text-sm leading-relaxed text-slate-400">
              Strategies are ranked by estimated demand
              coverage. Actual coverage is evaluated using
              historical mapped incidents and is not used
              to select ambulance locations.
            </p>

            <p className="mt-3 text-sm leading-relaxed text-slate-400">
              Random allocation results are averaged across
              100 trials. OR-Tools may return a feasible
              solution without proving optimality.
              Greedy allocation may provide comparable
              coverage with substantially lower computation time.
            </p>

            <p className="mt-3 text-sm leading-relaxed text-slate-400">
              These results represent simulated geographic
              coverage, not measured improvements in real
              emergency response performance.
            </p>

          </div>

        </>
      )}

    </section>
  )
}