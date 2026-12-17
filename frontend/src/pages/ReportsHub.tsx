/** Reports (owner 2026-12-17): one place for every graph and report - the menu keeps it simple.
 *  Graphs = daily charts of every subsystem; Lab usage = the former Operations Center; Reports = generated summaries (admin). */
import { lazy, Suspense } from 'react'
import { useSearchParams } from 'react-router-dom'
import { isAdmin, useAuth } from '../lib/auth'
import { PageHeader, Skeleton, Tabs } from '../components/ui'

const SystemAnalytics = lazy(() => import('./SystemAnalytics'))
const Operations = lazy(() => import('./Operations'))
const Reports = lazy(() => import('./Reports'))

export default function ReportsHub() {
  const { user } = useAuth()
  const admin = isAdmin(user)
  const [params, setParams] = useSearchParams()
  const tabs = [{ key: 'graphs', label: 'Graphs' }, { key: 'usage', label: 'Lab usage' }, ...(admin ? [{ key: 'reports', label: 'Reports' }] : [])]
  const t = params.get('tab')
  const tab = tabs.some(x => x.key === t) ? t! : 'graphs'
  return (
    <div className="space-y-4">
      {tab === 'graphs' && <PageHeader eyebrow="Analytics" title="Reports" sub="Every graph of the lab in one place - pick a range, export to Excel or PDF." />}
      <Tabs id="reports-view" value={tab} onChange={v => setParams(v === 'graphs' ? {} : { tab: v }, { replace: true })} tabs={tabs} />
      <Suspense fallback={<Skeleton className="h-80" />}>
        {tab === 'graphs' ? <SystemAnalytics embedded /> : tab === 'usage' ? <Operations /> : <Reports />}
      </Suspense>
    </div>)
}
