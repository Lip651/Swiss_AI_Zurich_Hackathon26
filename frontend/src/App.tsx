import { ShieldAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import type { Role } from './api/types'
import Layout from './components/Layout'
import { EmptyState } from './components/ui'
import { ROLE_LABEL } from './components/styles'
import DashboardPage from './pages/DashboardPage'
import ImportPage from './pages/ImportPage'
import KnowledgePage from './pages/KnowledgePage'
import MessagesPage from './pages/MessagesPage'
import NewTicketPage from './pages/NewTicketPage'
import PeoplePage from './pages/PeoplePage'
import QueuePage from './pages/QueuePage'
import SettingsPage from './pages/SettingsPage'
import TeamPage from './pages/TeamPage'
import TicketPage from './pages/TicketPage'
import { useViewer } from './viewas/context'
import { useDealViewer } from './deals/context'
import DealsLayout from './deals/DealsLayout'
import DealViewerProvider from './deals/DealViewerProvider'
import DealCopilotProvider from './deals/DealCopilotProvider'
import CopilotProvider from './copilot/CopilotProvider'
import DealDashboardPage from './deals/pages/DealDashboardPage'
import DealMeetingsPage from './deals/pages/DealMeetingsPage'
import PricingPage from './deals/pages/PricingPage'
import PricingQueuePage from './deals/pages/PricingQueuePage'
import DealPage from './deals/pages/DealPage'
import DealQueuePage from './deals/pages/DealQueuePage'
import DealRulesPage from './deals/pages/DealRulesPage'
import NewDealPage from './deals/pages/NewDealPage'
import { DEAL_ROLE_LABEL } from './deals/labels'
import type { DealRole } from './api/types'

/** Pages hidden from a role in the sidebar are also blocked when opened by URL. */
function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { role } = useViewer()
  if (roles.includes(role)) return children
  return (
    <EmptyState icon={<ShieldAlert size={28} />} title="Not available for your role">
      This page is for {roles.map((r) => ROLE_LABEL[r]).join(' and ')}. You're viewing the app as {ROLE_LABEL[role]}.
    </EmptyState>
  )
}

function RequireDealRole({ roles, children }: { roles: DealRole[]; children: ReactNode }) {
  const { role } = useDealViewer()
  if (roles.includes(role)) return children
  return (
    <EmptyState icon={<ShieldAlert size={28} />} title="Not available for your role">
      This page is for {roles.map((r) => DEAL_ROLE_LABEL[r]).join(' and ')}. You're viewing the deal module as {DEAL_ROLE_LABEL[role]}.
    </EmptyState>
  )
}

const MANAGERS: Role[] = ['analyst', 'admin']
const ADMIN: Role[] = ['admin']

export default function App() {
  return (
    <Routes>
      {/* Reinsurance deal triage (the default module). */}
      <Route index element={<Navigate to="/deals" replace />} />
      <Route path="deals" element={<DealViewerProvider><DealCopilotProvider><DealsLayout /></DealCopilotProvider></DealViewerProvider>}>
        <Route index element={<DealQueuePage />} />
        <Route path="new" element={<RequireDealRole roles={['assistant', 'admin']}><NewDealPage /></RequireDealRole>} />
        <Route path="rules" element={<RequireDealRole roles={['admin']}><DealRulesPage /></RequireDealRole>} />
        <Route path="meetings" element={<DealMeetingsPage />} />
        <Route path="dashboard" element={<DealDashboardPage />} />
        <Route path="pricing" element={<PricingQueuePage />} />
        <Route path="pricing/:pricingId" element={<PricingPage />} />
        <Route path=":dealId" element={<DealPage />} />
      </Route>
      {/* IT service desk, kept as it was (its queue moved from / to /queue; its Copilot only lives here). */}
      <Route element={<CopilotProvider><Layout /></CopilotProvider>}>
        <Route path="queue" element={<QueuePage />} />
        <Route path="tickets" element={<Navigate to="/queue" replace />} />
        <Route path="tickets/:ticketId" element={<TicketPage />} />
        <Route path="dashboard" element={<RequireRole roles={MANAGERS}><DashboardPage /></RequireRole>} />
        <Route path="team" element={<RequireRole roles={MANAGERS}><TeamPage /></RequireRole>} />
        <Route path="new" element={<RequireRole roles={MANAGERS}><NewTicketPage /></RequireRole>} />
        <Route path="knowledge" element={<RequireRole roles={ADMIN}><KnowledgePage /></RequireRole>} />
        <Route path="messages" element={<MessagesPage />} />
        <Route path="people" element={<PeoplePage />} />
        <Route path="assistant" element={<Navigate to="/queue" replace />} />
        <Route path="intake" element={<RequireRole roles={ADMIN}><ImportPage /></RequireRole>} />
        <Route path="import" element={<Navigate to="/intake" replace />} />
        <Route path="settings" element={<RequireRole roles={ADMIN}><SettingsPage /></RequireRole>} />
        <Route path="*" element={<p>Page not found.</p>} />
      </Route>
    </Routes>
  )
}
