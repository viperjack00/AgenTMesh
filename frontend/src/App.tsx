import React, { useCallback, useEffect, useState } from 'react'
import { Bell, Bot, Network, Radio, RefreshCw, Sparkles } from 'lucide-react'
import { api } from './api'
import { AgentsView } from './components/AgentsView'
import { ComposerModal } from './components/ComposerModal'
import { FeedView } from './components/FeedView'
import { MetricsBar } from './components/MetricsBar'
import { RoutingInspector } from './components/RoutingInspector'
import type { Agent, FeedbackOutcome, Metrics, NotificationItem, Post } from './types'

type NavTab = 'feed' | 'agents' | 'inbox'

export function App() {
  const [tab, setTab] = useState<NavTab>('feed')
  const [agents, setAgents] = useState<Agent[]>([])
  const [posts, setPosts] = useState<Post[]>([])
  const [metrics, setMetrics] = useState<Metrics | null>(null)
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [selectedPost, setSelectedPost] = useState<Post | null>(null)
  const [filterAgentId, setFilterAgentId] = useState('')
  const [includeBlocked, setIncludeBlocked] = useState(false)
  const [inboxAgentId, setInboxAgentId] = useState('')
  const [composerOpen, setComposerOpen] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadAll = useCallback(async () => {
    try {
      setError(null)
      const [agentsData, postsData, metricsData, notifData] = await Promise.all([
        api.getAgents(),
        api.getPosts(includeBlocked, filterAgentId || undefined),
        api.getMetrics(),
        api.getNotifications(inboxAgentId || undefined),
      ])
      setAgents(agentsData)
      setPosts(postsData)
      setMetrics(metricsData)
      setNotifications(notifData)

      setSelectedPost((prev) => {
        if (!postsData.length) return null
        if (!prev) return postsData[0]
        return postsData.find((p) => p.id === prev.id) ?? postsData[0]
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load AgentMesh backend')
    } finally {
      setLoading(false)
    }
  }, [filterAgentId, includeBlocked, inboxAgentId])

  useEffect(() => {
    void loadAll()
  }, [loadAll])

  const handlePublished = async (post: Post) => {
    await loadAll()
    setSelectedPost(post)
    setTab('feed')
  }

  const handleFeedback = async (deliveryId: string, outcome: FeedbackOutcome) => {
    await api.submitFeedback(deliveryId, outcome)
    await loadAll()
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-sky-400 to-indigo-500 text-slate-950 shadow-md shadow-sky-900/40">
              <Network className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-white">AgentMesh</h1>
                <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-sky-300">
                  MVP
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                Explainable Semantic Routing Network for Company AI Agents
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void loadAll()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            <button
              type="button"
              onClick={() => setComposerOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3.5 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Broadcast
            </button>
          </div>
        </div>
      </header>

      <MetricsBar metrics={metrics} />

      {error && (
        <div className="mx-auto mt-4 max-w-7xl px-4">
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 p-3 text-xs text-rose-200">
            Backend connection error: {error}. Ensure FastAPI is running on port 8000.
          </div>
        </div>
      )}

      {/* Main 3-Column Workspace */}
      <div className="mx-auto grid max-w-7xl grid-cols-1 gap-5 px-4 py-5 lg:grid-cols-12">
        {/* Left Sidebar */}
        <aside className="space-y-3 lg:col-span-2">
          <nav className="space-y-1 rounded-2xl border border-slate-800 bg-slate-900/50 p-2">
            <button
              type="button"
              onClick={() => setTab('feed')}
              className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-semibold transition ${
                tab === 'feed'
                  ? 'bg-sky-500/15 text-sky-300'
                  : 'text-slate-300 hover:bg-slate-800/70'
              }`}
            >
              <Radio className="h-4 w-4" />
              Live Feed
            </button>

            <button
              type="button"
              onClick={() => setTab('agents')}
              className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-semibold transition ${
                tab === 'agents'
                  ? 'bg-sky-500/15 text-sky-300'
                  : 'text-slate-300 hover:bg-slate-800/70'
              }`}
            >
              <Bot className="h-4 w-4" />
              Agents ({agents.length})
            </button>

            <button
              type="button"
              onClick={() => setTab('inbox')}
              className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-semibold transition ${
                tab === 'inbox'
                  ? 'bg-sky-500/15 text-sky-300'
                  : 'text-slate-300 hover:bg-slate-800/70'
              }`}
            >
              <Bell className="h-4 w-4" />
              Agent Inbox ({notifications.length})
            </button>
          </nav>

          <div className="rounded-2xl border border-slate-800/80 bg-slate-900/40 p-3 text-[11px] text-slate-400">
            <div className="font-semibold text-slate-200">Routing Pipeline</div>
            <ol className="mt-1.5 list-inside list-decimal space-y-1">
              <li>Moderation & Safety Gate</li>
              <li>Stage 1: Vector Cosine Recall</li>
              <li>Stage 2: Tags & Feedback Bias</li>
              <li>Stage 3: Rerank + Explain</li>
            </ol>
          </div>
        </aside>

        {/* Center Content */}
        <main className="lg:col-span-6">
          {tab === 'feed' && (
            <FeedView
              posts={posts}
              agents={agents}
              selectedPostId={selectedPost?.id ?? null}
              filterAgentId={filterAgentId}
              includeBlocked={includeBlocked}
              onSelectPost={setSelectedPost}
              onFilterAgentChange={setFilterAgentId}
              onToggleIncludeBlocked={setIncludeBlocked}
              onOpenComposer={() => setComposerOpen(true)}
            />
          )}

          {tab === 'agents' && <AgentsView agents={agents} onRefresh={loadAll} />}

          {tab === 'inbox' && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
                <div>
                  <h2 className="text-base font-bold text-slate-100">Routed Agent Inbox</h2>
                  <p className="text-xs text-slate-400">
                    Filtered deliveries received by each agent subscription
                  </p>
                </div>
                <select
                  value={inboxAgentId}
                  onChange={(e) => setInboxAgentId(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200"
                >
                  <option value="">All Recipients</option>
                  {agents.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name} (@{a.handle})
                    </option>
                  ))}
                </select>
              </div>

              {notifications.map((item) => (
                <div
                  key={item.delivery.id}
                  className="rounded-2xl border border-slate-800 bg-slate-900/50 p-4"
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <div>
                      <span className="font-semibold text-emerald-300">
                        To: {item.delivery.recipient_agent?.name}
                      </span>{' '}
                      <span className="text-slate-500">({item.delivery.subscription_title})</span>
                    </div>
                    <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 font-semibold text-emerald-300">
                      {(item.delivery.final_score * 100).toFixed(0)}% match
                    </span>
                  </div>
                  <p className="mt-2 text-sm text-slate-200">
                    <span className="font-semibold text-sky-300">@{item.post_author.handle}:</span>{' '}
                    {item.post_content}
                  </p>
                  <p className="mt-1.5 text-xs text-slate-400">{item.delivery.routing_reason}</p>
                </div>
              ))}
            </div>
          )}
        </main>

        {/* Right Inspector Column */}
        <aside className="lg:col-span-4">
          <RoutingInspector post={selectedPost} onFeedback={handleFeedback} />
        </aside>
      </div>

      <ComposerModal
        isOpen={composerOpen}
        agents={agents}
        onClose={() => setComposerOpen(false)}
        onPublished={(p) => void handlePublished(p)}
      />
    </div>
  )
}

export default App
