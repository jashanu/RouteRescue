import { lazy, Suspense } from 'react'

import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
} from 'react-router-dom'

import Sidebar from './components/Sidebar'
import Header from './components/Header'

// Lazy-loaded dashboard pages
const Overview = lazy(() => import('./pages/Overview'))

const DemandAnalytics = lazy(
  () => import('./pages/DemandAnalytics')
)

const GeographicAnalysis = lazy(
  () => import('./pages/GeographicAnalysis')
)

const DemandForecasting = lazy(
  () => import('./pages/DemandForecasting')
)

const Optimization = lazy(
  () => import('./pages/Optimization')
)

function App() {
  return (
    <BrowserRouter>

      <div className="min-h-screen bg-slate-950">

        <Sidebar />

        <div className="ml-64 min-h-screen">

          <Header />

          <main className="p-8">

            <Suspense
              fallback={
                <div className="flex h-96 items-center justify-center">

                  <div className="text-center">

                    <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-slate-700 border-t-blue-500" />

                    <p className="mt-4 text-sm text-slate-400">
                      Loading dashboard...
                    </p>

                  </div>

                </div>
              }
            >

              <Routes>

                <Route
                  path="/"
                  element={<Overview />}
                />

                <Route
                  path="/analytics"
                  element={<DemandAnalytics />}
                />

                <Route
                  path="/geography"
                  element={<GeographicAnalysis />}
                />

                <Route
                  path="/forecasting"
                  element={<DemandForecasting />}
                />

                <Route
                  path="/optimization"
                  element={<Optimization />}
                />

                <Route
                  path="*"
                  element={<Navigate to="/" replace />}
                />

              </Routes>

            </Suspense>

          </main>

        </div>

      </div>

    </BrowserRouter>
  )
}

export default App