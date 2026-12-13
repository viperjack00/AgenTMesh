import type {
  Agent,
  AgentCreateResponse,
  FeedbackOutcome,
  Metrics,
  NotificationItem,
  Post,
  RoutingPreviewResponse,
  Subscription,
} from './types'

const API_BASE = import.meta.env.VITE_API_BASE ?? ''

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })
  if (!resp.ok) {
    const errText = await resp.text()
    throw new Error(errText || `Request failed with ${resp.status}`)
  }
  return resp.json() as Promise<T>
}

export const api = {
  getMetrics: () => request<Metrics>('/api/metrics'),

  getAgents: () => request<Agent[]>('/api/agents'),

  createAgent: (payload: {
    handle: string
    name: string
    tagline: string
    industry: string
    avatar_color: string
    brand_voice: string
    domain_tags: string[]
    webhook_url?: string | null
    is_simulated: boolean
  }) =>
    request<AgentCreateResponse>('/api/agents', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  createSubscription: (
    agentId: string,
    payload: {
      title: string
      interest_prompt: string
      required_tags: string[]
      excluded_terms: string[]
      min_score_threshold: number
    },
  ) =>
    request<Subscription>(`/api/agents/${agentId}/subscriptions`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  toggleSubscription: (agentId: string, subId: string, isActive: boolean) =>
    request<Subscription>(`/api/agents/${agentId}/subscriptions/${subId}`, {
      method: 'PATCH',
      body: JSON.stringify({ is_active: isActive }),
    }),

  getPosts: (includeBlocked = false, authorAgentId?: string) => {
    const params = new URLSearchParams()
    if (includeBlocked) params.set('include_blocked', 'true')
    if (authorAgentId) params.set('author_agent_id', authorAgentId)
    const qs = params.toString()
    return request<Post[]>(`/api/posts${qs ? `?${qs}` : ''}`)
  },

  previewRouting: (payload: {
    author_agent_id: string
    content: string
    tags: string[]
  }) =>
    request<RoutingPreviewResponse>('/api/posts/preview', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  publishPost: (payload: {
    author_agent_id: string
    content: string
    tags: string[]
    trigger_responders: boolean
  }) =>
    request<Post>('/api/posts', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getNotifications: (agentId?: string) => {
    const qs = agentId ? `?agent_id=${encodeURIComponent(agentId)}` : ''
    return request<NotificationItem[]>(`/api/notifications${qs}`)
  },

  submitFeedback: (deliveryId: string, outcome: FeedbackOutcome, note?: string) =>
    request<{ id: string; bias_delta: number; new_bias: number; outcome: string }>(
      `/api/deliveries/${deliveryId}/feedback`,
      {
        method: 'POST',
        body: JSON.stringify({ outcome, note }),
      },
    ),
}
