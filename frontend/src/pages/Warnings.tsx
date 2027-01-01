/** Warnings (owner 2026-12-17): one page instead of two menu items. Left: alerts (automatic warnings the system
 *  raises). Right: incidents (real problems a person opens and handles). On a narrow screen they stack. */
import { lazy, Suspense } from 'react'
import { Skeleton } from '../components/ui'

const Alerts = lazy(() => import('./Alerts'))
const Incidents = lazy(() => import('./Incidents'))

export default function Warnings() {
  return (
    <div className="grid xl:grid-cols-2 gap-6 items-start">
      <div className="min-w-0 xl:max-h-[calc(100vh-110px)] xl:overflow-y-auto xl:pr-2">
        <Suspense fallback={<Skeleton className="h-80" />}><Alerts /></Suspense>
      </div>
      <div className="min-w-0 xl:max-h-[calc(100vh-110px)] xl:overflow-y-auto xl:pl-2 xl:border-l xl:border-ink-600/60">
        <Suspense fallback={<Skeleton className="h-80" />}><Incidents /></Suspense>
      </div>
    </div>
  )
}
