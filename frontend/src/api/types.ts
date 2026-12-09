// Friendly names for the generated contract types. Import from here in components.
import type { components, paths } from './schema'

type Schemas = components['schemas']

export type Health = Schemas['Health']
export type ChatTurn = Schemas['ChatTurn']

// ---- reinsurance deals (see docs/deals/SPEC.md)
export type Deal = Schemas['DealOut']
export type DealDetail = Schemas['DealDetail']
export type DealPage = Schemas['DealPage']
export type DealCreate = Schemas['DealCreate']
export type DealUpdate = Schemas['DealUpdate']
/** The submission setup, without who is saving it. */
export type DealFields = Omit<DealUpdate, 'by'>
export type ContractIn = Schemas['ContractIn']
export type Contract = Schemas['ContractOut']
export type ProgramIn = Schemas['ProgramIn']
export type Program = Schemas['ProgramOut']
export type LayerIn = Schemas['LayerIn']
export type Layer = Schemas['LayerOut']
export type DealPerson = Schemas['DealPersonOut']
export type Cedent = Schemas['CedentOut']
export type DealReference = Schemas['DealReference']
export type DealRules = Schemas['DealRules']
export type DealRulesOut = Schemas['DealRulesOut']
export type GateResult = Schemas['GateResult']
export type GateHit = Schemas['GateHit']
export type PriorityFactor = Schemas['PriorityFactor']
export type DealFile = Schemas['DealFileOut']
export type DealDecision = Schemas['DealDecision']
export type DealActivity = Schemas['DealActivity']
export type MeetingsOverview = Schemas['MeetingsOverview']
export type UnderwriterMeeting = Schemas['UnderwriterMeeting']
export type ExtractedDeal = Schemas['ExtractedDeal']
export type ExtractedContract = Schemas['ExtractedContract']
export type DealExtraction = Schemas['DealExtraction']
export type ContractCandidate = Schemas['ContractCandidate']
export type PreviousTriage = Schemas['PreviousTriage']
export type SimilarDeal = Schemas['SimilarDeal']
export type TriageBriefing = Schemas['TriageBriefing']
export type BriefingOut = Schemas['BriefingOut']
export type KnowledgeSource = Schemas['KnowledgeSource']
export type DealCopilotEvent = Schemas['DealCopilotEvent']

export type DealRole = DealPerson['role']
export type DealStatus = Deal['status']
export type CuoDecision = NonNullable<Deal['cuo_decision']>
export type CountryCode = Deal['countries'][number]
export type LineOfBusiness = Deal['lines'][number]
export type Structure = ContractIn['structure']
export type Currency = NonNullable<ContractIn['currency']>
export type FileKind = DealFile['kind']
export type ChatMessage = Schemas['ChatMessageOut']
export type DealListParams = NonNullable<paths['/api/deals']['get']['parameters']['query']>
export type DealView = NonNullable<DealListParams['view']>
export type DealInsights = Schemas['DealInsights']

// ---- pricing (see docs/pricing/SPEC.md)
export type Pricing = Schemas['PricingOut']
export type PricingDetail = Schemas['PricingDetail']
export type PricingPage = Schemas['PricingPage']
export type PastPricing = Schemas['PastPricing']
export type PricingType = NonNullable<Pricing['pricing_type']>
export type PricingStatus = Pricing['status']
export type FirstStatus = Pricing['first_status']
export type ReviewStatus = NonNullable<Pricing['review_status']>
export type PricingStep = Schemas['PricingStepRequest']['step']
export type PricingListParams = NonNullable<paths['/api/pricing']['get']['parameters']['query']>
export type PricingView = NonNullable<PricingListParams['view']>
export type PricingStatusFilter = NonNullable<PricingListParams['status']>
export type AppNotification = Schemas['NotificationOut']
export type NotificationPage = Schemas['NotificationPage']
export type AssignmentSuggestion = Schemas['AssignmentSuggestion']
export type ActuaryCandidate = Schemas['ActuaryCandidate']
export type ActuaryLoad = Schemas['ActuaryLoad']
export type PreviousCandidate = Schemas['PreviousCandidate']
export type PreviousMatch = NonNullable<Pricing['previous_match']>
export type PricingInsights = Schemas['PricingInsights']
export type ScopeItem = Schemas['ScopeItem']
export type SplitPart = Schemas['SplitPart']
export type ReferralResult = Schemas['ReferralResult']
export type DealReferralAction = Schemas['DealReferralAction']
export type Boost = NonNullable<Pricing['boost']>
export type ShareEntry = Schemas['ShareEntry']

// ---- messages, team workload, knowledge base
export type Channel = Schemas['ChannelOut']
export type Message = Schemas['MessageOut']
export type MessageCreate = Schemas['MessageCreate']
export type DraftRequest = Schemas['DraftRequest']
export type Draft = Schemas['DraftOut']
export type TeamWorkload = Schemas['TeamWorkload']
export type UnderwriterLoad = Schemas['UnderwriterLoad']
export type KnowledgeOverview = Schemas['KnowledgeOverview']
