import { NavLink } from 'react-router-dom'
import {
  Ambulance,
  LayoutDashboard,
  BarChart3,
  Map,
  TrendingUp,
  Settings2,
  ShieldCheck,
} from 'lucide-react'

const navigation = [
  {
    name: 'Overview',
    path: '/',
    icon: LayoutDashboard,
  },
  {
    name: 'Demand Analytics',
    path: '/analytics',
    icon: BarChart3,
  },
  {
    name: 'Geographic Analysis',
    path: '/geography',
    icon: Map,
  },
  {
    name: 'Demand Forecasting',
    path: '/forecasting',
    icon: TrendingUp,
  },
  {
    name: 'Optimization',
    path: '/optimization',
    icon: Settings2,
  },
]

export default function Sidebar() {
  return (
    <aside className="fixed left-0 top-0 h-screen w-64 bg-slate-900 border-r border-slate-800 flex flex-col">

      <div className="p-6 border-b border-slate-800">
        <div className="flex items-center gap-3">
          <Ambulance size={32} className="text-blue-400" />

          <div>
            <h1 className="text-xl font-bold text-white">
              RouteRescue
            </h1>

            <p className="text-xs text-slate-400">
              Emergency Response Analytics
            </p>
          </div>
        </div>
      </div>

      <nav className="flex-1 px-4 py-6 space-y-2">

        <p className="px-3 mb-4 text-xs font-semibold tracking-wider text-slate-500">
          WORKSPACE
        </p>

        {navigation.map(item => {
          const Icon = item.icon

          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-3 text-sm transition-colors ${
                  isActive
                    ? 'bg-blue-500/15 text-blue-400'
                    : 'text-slate-400 hover:bg-slate-800 hover:text-white'
                }`
              }
            >
              <Icon size={20} />
              {item.name}
            </NavLink>
          )
        })}
      </nav>

      <div className="p-4 border-t border-slate-800">
        <div className="rounded-lg bg-slate-800/60 p-4">

          <div className="flex items-center gap-2 text-blue-400">
            <ShieldCheck size={18} />
            <span className="text-sm font-medium">
              Research Platform
            </span>
          </div>

          <p className="mt-2 text-xs leading-relaxed text-slate-400">
            Historical NYC emergency response planning
            and allocation simulation.
          </p>

          <p className="mt-3 text-xs text-slate-500">
            Version 1.0.0
          </p>

        </div>
      </div>
    </aside>
  )
}