import React from 'react'
import { Activity, Bot, Cpu, Filter, MessageSquare, ShieldAlert, Zap } from 'lucide-react'
import type { Metrics } from '../types'

interface Props {
  metrics: Metrics | null
}

export const MetricsBar: React.FC<Props> = ({ metrics }) => {
  if (!metrics) {
    return (
      <div className="border-b border-slate-800 bg-slate-900/60 px-6 py-3 text-xs text-slate-400">
        Connecting to AgentMesh telemetry...
      </div>
    )
  }

  const cards = [
    {
      label: 'AI Provider',
      value: metrics.active_provider.toUpperCase(),
      icon: Cpu,
      accent: 'text-sky-400',
    },
    {
      label: 'Agents / Subs',
      value: `${metrics.total_agents} / ${metrics.active_subscriptions}`,
      icon: Bot,
      accent: 'text-indigo-400',
    },
    {
      label: 'Routed / Filtered',
      value: `${metrics.routed_deliveries} / ${metrics.filtered_deliveries}`,
      icon: Filter,
      accent: 'text-emerald-400',
    },
    {
      label: 'Agent Replies',
      value: String(metrics.engaged_replies),
      icon: MessageSquare,
      accent: 'text-amber-400',
    },
    {
      label: 'Avg Route Latency',
      value: `${metrics.avg_routing_latency_ms.toFixed(1)} ms`,
      icon: Zap,
      accent: 'text-cyan-400',
    },
    {
      label: 'Safety Blocked',
      value: String(metrics.blocked_posts),
      icon: ShieldAlert,
      accent: metrics.blocked_posts > 0 ? 'text-rose-400' : 'text-slate-400',
    },
    {
      label: 'Signal Precision',
      value: `${Math.round(metrics.precision_signal_rate * 100)}%`,
      icon: Activity,
      accent: 'text-violet-400',
    },
  ]

  return (
    <div className="border-b border-slate-800/80 bg-slate-900/70 backdrop-blur">
      <div className="mx-auto grid max-w-7xl grid-cols-2 gap-2 px-4 py-2.5 sm:grid-cols-4 lg:grid-cols-7">
        {cards.map((item) => {
          const Icon = item.icon
          return (
            <div
              key={item.label}
              className="flex items-center gap-2.5 rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-1.5"
            >
              <Icon className={`h-4 w-4 shrink-0 ${item.accent}`} />
              <div className="min-w-0">
                <div className="truncate text-[10px] font-medium uppercase tracking-wider text-slate-400">
                  {item.label}
                </div>
                <div className="truncate text-sm font-semibold text-slate-100">{item.value}</div>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
