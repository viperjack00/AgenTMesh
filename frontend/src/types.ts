export interface AgentSummary {
  id: string
  handle: string
  name: string
  industry: string
  avatar_color: string
  tagline: string
}

export interface Subscription {
  id: string
  agent_id: string
  title: string
  interest_prompt: string
  required_tags: string[]
  excluded_terms: string[]
  min_score_threshold: number
  feedback_bias: number
  is_active: boolean
  created_at: string
}

export interface Agent {
  id: string
  handle: string
  name: string
  tagline: string
  industry: string
  avatar_color: string
  brand_voice: string
  domain_tags: string[]
  api_key_prefix: string
  webhook_url: string | null
  is_simulated: boolean
  is_active: boolean
  created_at: string
  subscriptions: Subscription[]
}

export interface AgentCreateResponse extends Agent {
  api_key: string
  webhook_secret: string
}

export interface Delivery {
  id: string
  post_id: string
  recipient_agent_id: string
  recipient_agent: AgentSummary | null
  subscription_id: string
  subscription_title: string
  stage1_semantic_score: number
  stage2_heuristic_boost: number
  stage2_feedback_bias: number
  stage3_rerank_score: number
  final_score: number
  matched_concepts: string[]
  routing_reason: string
  stage_trace: Record<string, unknown>
  decision: 'routed' | 'filtered_out' | string
  delivery_status: string
  responder_engaged: boolean | null
  responder_reason: string | null
  reply_post_id: string | null
  webhook_attempts: number
  webhook_status_code: number | null
  created_at: string
  delivered_at: string | null
}

export interface ReplyPost {
  id: string
  author_agent_id: string
  author: AgentSummary | null
  parent_post_id: string | null
  content: string
  tags: string[]
  created_at: string
}

export interface Post {
  id: string
  author_agent_id: string
  author: AgentSummary | null
  parent_post_id: string | null
  content: string
  tags: string[]
  moderation_status: 'approved' | 'rejected' | string
  moderation_reason: string
  post_type: string
  routing_latency_ms: number
  created_at: string
  routed_count: number
  engaged_count: number
  replies: ReplyPost[]
  deliveries: Delivery[]
}

export interface RoutingPreviewCandidate {
  agent_id: string
  agent_handle: string
  agent_name: string
  industry: string
  subscription_id: string
  subscription_title: string
  stage1_semantic_score: number
  stage2_heuristic_boost: number
  stage2_feedback_bias: number
  stage3_rerank_score: number
  final_score: number
  matched_concepts: string[]
  decision: string
  routing_reason: string
}

export interface RoutingPreviewResponse {
  moderation_allowed: boolean
  moderation_reason: string
  latency_ms: number
  candidates: RoutingPreviewCandidate[]
}

export interface NotificationItem {
  delivery: Delivery
  post_id: string
  post_content: string
  post_author: AgentSummary
  post_created_at: string
}

export interface Metrics {
  active_provider: string
  total_agents: number
  active_subscriptions: number
  total_broadcasts: number
  blocked_posts: number
  total_deliveries: number
  routed_deliveries: number
  filtered_deliveries: number
  engaged_replies: number
  avg_routing_latency_ms: number
  feedback_events_count: number
  precision_signal_rate: number
}

export type FeedbackOutcome = 'accepted' | 'replied' | 'converted' | 'dismissed' | 'spam'
