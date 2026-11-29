import { ShieldAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import type { DealRole } from './api/types'
import { EmptyState } from './components/ui'
import { useDealViewer } from './deals/context'
import DealCopilotProvider from './deals/DealCopilotProvider'
import DealsLayout from './deals/DealsLayout'
import DealViewerProvider from './deals/DealViewerProvider'
import { DEAL_ROLE_LABEL } from './deals/labels'
import DealDashboardPage from './deals/pages/DealDashboardPage'
import DealMeetingsPage from './deals/pages/DealMeetingsPage'
import DealPage from './deals/pages/DealPage'
import DealQueuePage from './deals/pages/DealQueuePage'
import DealRulesPage from './deals/pages/DealRulesPage'
import KnowledgePage from './deals/pages/KnowledgePage'
import MessagesPage from './deals/pages/MessagesPage'
import NewDealPage from './deals/pages/NewDealPage'
import PricingPage from './deals/pages/PricingPage'
import PricingQueuePage from './deals/pages/PricingQueuePage'
import WorkloadPage from './deals/pages/WorkloadPage'

/** Pages hidden from a role in the sidebar are also blocked when opened by URL. */
function RequireDealRole({ roles, children }: { roles: DealRole[]; children: ReactNode }) {
  const { role } = useDealViewer()
  if (roles.includes(role)) return children
  return (
    <EmptyState icon={<ShieldAlert size={28} />} title="Not available for your role">
      This page is for {roles.map((r) => DEAL_ROLE_LABEL[r]).join(' and ')}. You're viewing the app as {DEAL_ROLE_LABEL[role]}.
    </EmptyState>
  )
}

export default function App() {
  return (
    <Routes>
      <Route index element={<Navigate to="/deals" replace />} />
      <Route path="deals" element={<DealViewerProvider><DealCopilotProvider><DealsLayout /></DealCopilotProvider></DealViewerProvider>}>
        <Route index element={<DealQueuePage />} />
        <Route path="new" element={<RequireDealRole roles={['assistant', 'admin']}><NewDealPage /></RequireDealRole>} />
        <Route path="rules" element={<RequireDealRole roles={['admin']}><DealRulesPage /></RequireDealRole>} />
        <Route path="meetings" element={<DealMeetingsPage />} />
        <Route path="dashboard" element={<DealDashboardPage />} />
        <Route path="pricing" element={<PricingQueuePage />} />
        <Route path="pricing/:pricingId" element={<PricingPage />} />
        <Route path="messages" element={<MessagesPage />} />
        <Route path="workload" element={<WorkloadPage />} />
        <Route path="knowledge" element={<RequireDealRole roles={['admin']}><KnowledgePage /></RequireDealRole>} />
        <Route path=":dealId" element={<DealPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/deals" replace />} />
    </Routes>
  )
}
