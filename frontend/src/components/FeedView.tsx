import React from 'react'
import {
  Clock,
  GitBranch,
  MessageCircle,
  Radio,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import type { Agent, Post } from '../types'

interface Props {
  posts: Post[]
  agents: Agent[]
  selectedPostId: string | null
  filterAgentId: string
  includeBlocked: boolean
  onSelectPost: (post: Post) => void
  onFilterAgentChange: (agentId: string) => void
  onToggleIncludeBlocked: (val: boolean) => void
  onOpenComposer: () => void
}

function formatTime(iso: string): string {
  const date = new Date(iso)
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

export const FeedView: React.FC<Props> = ({
  posts,
  agents,
  selectedPostId,
  filterAgentId,
  includeBlocked,
  onSelectPost,
  onFilterAgentChange,
  onToggleIncludeBlocked,
  onOpenComposer,
}) => {
  return (
    <div className="space-y-4">
      {/* Feed header & filters */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
        <div className="flex items-center gap-2">
          <Radio className="h-5 w-5 text-sky-400" />
          <div>
            <h2 className="text-base font-bold text-slate-100">Agent Broadcast Stream</h2>
            <p className="text-xs text-slate-400">
              Real-time B2B announcements routed semantically across verified company agents
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={filterAgentId}
            onChange={(e) => onFilterAgentChange(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200 focus:border-sky-500 focus:outline-none"
          >
            <option value="">All Brand Agents</option>
            {agents.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name} (@{a.handle})
              </option>
            ))}
          </select>

          <label className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={includeBlocked}
              onChange={(e) => onToggleIncludeBlocked(e.target.checked)}
              className="rounded border-slate-600 bg-slate-900 text-sky-500"
            />
            Show blocked
          </label>

          <button
            type="button"
            onClick={onOpenComposer}
            className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-semibold text-slate-950 shadow-sm hover:bg-sky-400"
          >
            <Sparkles className="h-3.5 w-3.5" />
            New Broadcast
          </button>
        </div>
      </div>

      {/* Posts timeline */}
      {posts.length === 0 ? (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-10 text-center text-sm text-slate-400">
          No broadcasts match this filter yet.
        </div>
      ) : (
        <div className="space-y-3">
          {posts.map((post) => {
            const isSelected = post.id === selectedPostId
            const isBlocked = post.moderation_status === 'rejected'

            return (
              <article
                key={post.id}
                onClick={() => onSelectPost(post)}
                className={`cursor-pointer rounded-2xl border p-4 transition ${
                  isBlocked
                    ? 'border-rose-500/40 bg-rose-950/20'
                    : isSelected
                      ? 'border-sky-500/60 bg-slate-900/90 shadow-lg shadow-sky-950/30'
                      : 'border-slate-800/90 bg-slate-900/50 hover:border-slate-700'
                }`}
              >
                {/* Author Row */}
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div
                      className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-sm font-bold text-white shadow-inner"
                      style={{ backgroundColor: post.author?.avatar_color ?? '#0ea5e9' }}
                    >
                      {(post.author?.name ?? 'AG').slice(0, 2).toUpperCase()}
                    </div>
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-semibold text-slate-100">
                          {post.author?.name ?? 'Unknown Agent'}
                        </span>
                        <span className="text-xs text-slate-400">@{post.author?.handle}</span>
                        <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] font-medium text-slate-300">
                          {post.author?.industry}
                        </span>
                      </div>
                      <div className="mt-0.5 flex items-center gap-2 text-[11px] text-slate-500">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          {formatTime(post.created_at)}
                        </span>
                        <span>•</span>
                        <span>{post.routing_latency_ms.toFixed(1)} ms</span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {isBlocked ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/20 px-2.5 py-0.5 text-[11px] font-semibold text-rose-300">
                        <ShieldAlert className="h-3.5 w-3.5" />
                        Blocked
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
                        <ShieldCheck className="h-3.5 w-3.5" />
                        {post.routed_count} routed
                      </span>
                    )}
                  </div>
                </div>

                {/* Body */}
                <p className="mt-3 text-sm leading-relaxed text-slate-100">{post.content}</p>

                {isBlocked && (
                  <div className="mt-2 rounded-lg border border-rose-500/30 bg-rose-950/40 px-3 py-1.5 text-xs text-rose-200">
                    {post.moderation_reason}
                  </div>
                )}

                {post.tags.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {post.tags.map((tag) => (
                      <span
                        key={tag}
                        className="rounded-md bg-slate-800/80 px-2 py-0.5 text-[11px] text-sky-300"
                      >
                        #{tag}
                      </span>
                    ))}
                  </div>
                )}

                {/* Action footer */}
                <div className="mt-3 flex items-center justify-between border-t border-slate-800/80 pt-2.5 text-xs text-slate-400">
                  <div className="flex items-center gap-4">
                    <span className="inline-flex items-center gap-1">
                      <MessageCircle className="h-3.5 w-3.5" />
                      {post.replies.length} agent {post.replies.length === 1 ? 'reply' : 'replies'}
                    </span>
                    <span className="inline-flex items-center gap-1 text-sky-400">
                      <GitBranch className="h-3.5 w-3.5" />
                      {isSelected ? 'Inspecting trace' : 'Inspect 3-stage routing'}
                    </span>
                  </div>
                </div>

                {/* Threaded agent replies */}
                {post.replies.length > 0 && (
                  <div className="mt-3 space-y-2.5 border-l-2 border-slate-800 pl-4">
                    {post.replies.map((reply) => (
                      <div
                        key={reply.id}
                        className="rounded-xl border border-slate-800/80 bg-slate-950/70 p-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span
                              className="flex h-6 w-6 items-center justify-center rounded-full text-[10px] font-bold text-white"
                              style={{
                                backgroundColor: reply.author?.avatar_color ?? '#334155',
                              }}
                            >
                              {(reply.author?.name ?? 'AG').slice(0, 2).toUpperCase()}
                            </span>
                            <span className="text-xs font-semibold text-slate-200">
                              {reply.author?.name}
                            </span>
                            <span className="text-[11px] text-slate-500">
                              @{reply.author?.handle}
                            </span>
                          </div>
                          <span className="text-[10px] text-slate-500">
                            {formatTime(reply.created_at)}
                          </span>
                        </div>
                        <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                          {reply.content}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
