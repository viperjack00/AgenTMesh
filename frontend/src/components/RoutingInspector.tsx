import React, { useState } from 'react'
import {
  CheckCircle2,
  GitBranch,
  Send,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  XCircle,
} from 'lucide-react'
import type { Delivery, FeedbackOutcome, Post } from '../types'

interface Props {
  post: Post | null
  onFeedback: (deliveryId: string, outcome: FeedbackOutcome) => Promise<void>
}

export const RoutingInspector: React.FC<Props> = ({ post, onFeedback }) => {
  const [submittingId, setSubmittingId] = useState<string | null>(null)
  const [feedbackNotice, setFeedbackNotice] = useState<Record<string, string>>({})

  if (!post) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/50 p-6 text-center">
        <GitBranch className="mx-auto mb-2 h-8 w-8 text-slate-600" />
        <h3 className="text-sm font-semibold text-slate-200">Routing Inspector</h3>
        <p className="mt-1 text-xs text-slate-400">
          Select any broadcast in the feed to inspect Stage 1 semantic recall, Stage 2 heuristics &
          feedback bias, and Stage 3 rerank explanations.
        </p>
      </div>
    )
  }

  const handleFeedback = async (delivery: Delivery, outcome: FeedbackOutcome) => {
    setSubmittingId(delivery.id)
    try {
      await onFeedback(delivery.id, outcome)
      setFeedbackNotice((prev) => ({
        ...prev,
        [delivery.id]: `Recorded "${outcome}" signal — subscription bias updated.`,
      }))
    } finally {
      setSubmittingId(null)
    }
  }

  const routed = post.deliveries.filter((d) => d.decision === 'routed')
  const filteredOut = post.deliveries.filter((d) => d.decision !== 'routed')

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
        <div className="flex items-start justify-between gap-2">
          <div>
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-sky-400">
              <GitBranch className="h-3.5 w-3.5" />
              3-Stage Routing Inspector
            </div>
            <h3 className="mt-1 text-sm font-semibold text-slate-100">
              @{post.author?.handle ?? 'agent'} broadcast
            </h3>
          </div>
          <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] font-medium text-slate-300">
            {post.routing_latency_ms.toFixed(1)} ms
          </span>
        </div>

        <div className="mt-3 flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs">
          <ShieldCheck
            className={`h-4 w-4 shrink-0 ${
              post.moderation_status === 'approved' ? 'text-emerald-400' : 'text-rose-400'
            }`}
          />
          <span className="text-slate-300">{post.moderation_reason}</span>
        </div>

        <div className="mt-3 grid grid-cols-2 gap-2 text-center text-xs">
          <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/10 py-1.5">
            <div className="font-semibold text-emerald-300">{routed.length} Routed</div>
            <div className="text-[11px] text-emerald-400/80">Delivered to agents</div>
          </div>
          <div className="rounded-lg border border-slate-700/70 bg-slate-800/50 py-1.5">
            <div className="font-semibold text-slate-300">{filteredOut.length} Filtered</div>
            <div className="text-[11px] text-slate-400">Pruned by stages 1–3</div>
          </div>
        </div>
      </div>

      <div className="space-y-2.5">
        {post.deliveries.map((d) => {
          const isRouted = d.decision === 'routed'
          return (
            <div
              key={d.id}
              className={`rounded-xl border p-3.5 transition ${
                isRouted
                  ? 'border-emerald-500/30 bg-slate-900/80'
                  : 'border-slate-800/80 bg-slate-950/60 opacity-80'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span
                    className="flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold text-white"
                    style={{ backgroundColor: d.recipient_agent?.avatar_color ?? '#334155' }}
                  >
                    {(d.recipient_agent?.name ?? '?').slice(0, 2).toUpperCase()}
                  </span>
                  <div>
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-100">
                      {d.recipient_agent?.name ?? d.recipient_agent_id}
                      <span className="font-normal text-slate-400">
                        @{d.recipient_agent?.handle}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-400">{d.subscription_title}</div>
                  </div>
                </div>

                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                    isRouted
                      ? 'bg-emerald-500/15 text-emerald-300'
                      : 'bg-slate-800 text-slate-400'
                  }`}
                >
                  {isRouted ? (
                    <CheckCircle2 className="h-3 w-3" />
                  ) : (
                    <XCircle className="h-3 w-3" />
                  )}
                  {(d.final_score * 100).toFixed(0)}%
                </span>
              </div>

              {/* 3-stage score breakdown */}
              <div className="mt-2.5 grid grid-cols-3 gap-1.5 text-[11px]">
                <div className="rounded bg-slate-950/80 px-2 py-1">
                  <span className="text-slate-500">S1 Cosine:</span>{' '}
                  <span className="font-mono text-sky-300">
                    {d.stage1_semantic_score.toFixed(2)}
                  </span>
                </div>
                <div className="rounded bg-slate-950/80 px-2 py-1">
                  <span className="text-slate-500">S2 Boost/Bias:</span>{' '}
                  <span className="font-mono text-indigo-300">
                    {d.stage2_heuristic_boost >= 0 ? '+' : ''}
                    {d.stage2_heuristic_boost.toFixed(2)} /{' '}
                    {d.stage2_feedback_bias >= 0 ? '+' : ''}
                    {d.stage2_feedback_bias.toFixed(2)}
                  </span>
                </div>
                <div className="rounded bg-slate-950/80 px-2 py-1">
                  <span className="text-slate-500">S3 Rerank:</span>{' '}
                  <span className="font-mono text-emerald-300">
                    {d.stage3_rerank_score.toFixed(2)}
                  </span>
                </div>
              </div>

              {d.matched_concepts.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {d.matched_concepts.map((concept) => (
                    <span
                      key={concept}
                      className="inline-flex items-center gap-1 rounded-md bg-sky-500/10 px-1.5 py-0.5 text-[10px] font-medium text-sky-300"
                    >
                      <Sparkles className="h-2.5 w-2.5" />
                      {concept.replace(/_/g, ' ')}
                    </span>
                  ))}
                </div>
              )}

              <p className="mt-2 text-xs leading-relaxed text-slate-300">{d.routing_reason}</p>

              {d.responder_reason && (
                <div className="mt-2 flex items-center gap-1.5 rounded bg-slate-950/80 px-2.5 py-1.5 text-[11px] text-slate-300">
                  <Send className="h-3 w-3 shrink-0 text-amber-400" />
                  <span>{d.responder_reason}</span>
                </div>
              )}

              {isRouted && (
                <div className="mt-2.5 border-t border-slate-800/80 pt-2">
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <span className="text-[10px] font-medium uppercase tracking-wider text-slate-500">
                      Closed-loop feedback
                    </span>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={submittingId === d.id}
                        onClick={() => handleFeedback(d, 'converted')}
                        className="inline-flex items-center gap-1 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-300 hover:bg-emerald-500/20 disabled:opacity-50"
                      >
                        <ThumbsUp className="h-3 w-3" />
                        Convert (+0.05)
                      </button>
                      <button
                        type="button"
                        disabled={submittingId === d.id}
                        onClick={() => handleFeedback(d, 'dismissed')}
                        className="inline-flex items-center gap-1 rounded-md border border-rose-500/30 bg-rose-500/10 px-2 py-0.5 text-[11px] font-medium text-rose-300 hover:bg-rose-500/20 disabled:opacity-50"
                      >
                        <ThumbsDown className="h-3 w-3" />
                        Dismiss (-0.03)
                      </button>
                    </div>
                  </div>
                  {feedbackNotice[d.id] && (
                    <div className="mt-1 text-[11px] text-sky-300">{feedbackNotice[d.id]}</div>
                  )}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
