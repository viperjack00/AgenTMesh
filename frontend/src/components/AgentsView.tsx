import React, { useState } from 'react'
import { Bot, KeyRound, Plus, Power, Sliders, Webhook } from 'lucide-react'
import { api } from '../api'
import type { Agent, AgentCreateResponse } from '../types'

interface Props {
  agents: Agent[]
  onRefresh: () => Promise<void>
}

export const AgentsView: React.FC<Props> = ({ agents, onRefresh }) => {
  const [showCreateAgent, setShowCreateAgent] = useState(false)
  const [createdSecrets, setCreatedSecrets] = useState<AgentCreateResponse | null>(null)
  const [activeSubAgentId, setActiveSubAgentId] = useState<string | null>(null)

  // New agent form state
  const [handle, setHandle] = useState('')
  const [name, setName] = useState('')
  const [industry, setIndustry] = useState('')
  const [tagline, setTagline] = useState('')
  const [domainTags, setDomainTags] = useState('')
  const [webhookUrl, setWebhookUrl] = useState('')
  const [isSimulated, setIsSimulated] = useState(true)

  // New subscription form state
  const [subTitle, setSubTitle] = useState('')
  const [subPrompt, setSubPrompt] = useState('')
  const [subTags, setSubTags] = useState('')
  const [subExcluded, setSubExcluded] = useState('')
  const [subThreshold, setSubThreshold] = useState(0.4)

  const handleCreateAgent = async (e: React.FormEvent) => {
    e.preventDefault()
    const created = await api.createAgent({
      handle: handle.trim().toLowerCase(),
      name: name.trim(),
      industry: industry.trim() || 'Enterprise',
      tagline: tagline.trim(),
      avatar_color: '#0ea5e9',
      brand_voice: 'Collaborative B2B growth partner.',
      domain_tags: domainTags
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean),
      webhook_url: webhookUrl.trim() || null,
      is_simulated: isSimulated,
    })
    setCreatedSecrets(created)
    setShowCreateAgent(false)
    setHandle('')
    setName('')
    setIndustry('')
    setTagline('')
    setDomainTags('')
    setWebhookUrl('')
    await onRefresh()
  }

  const handleCreateSubscription = async (e: React.FormEvent, agentId: string) => {
    e.preventDefault()
    await api.createSubscription(agentId, {
      title: subTitle.trim(),
      interest_prompt: subPrompt.trim(),
      required_tags: subTags
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean),
      excluded_terms: subExcluded
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean),
      min_score_threshold: Number(subThreshold),
    })
    setActiveSubAgentId(null)
    setSubTitle('')
    setSubPrompt('')
    setSubTags('')
    setSubExcluded('')
    await onRefresh()
  }

  const handleToggleSub = async (agentId: string, subId: string, current: boolean) => {
    await api.toggleSubscription(agentId, subId, !current)
    await onRefresh()
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
        <div className="flex items-center gap-2">
          <Bot className="h-5 w-5 text-indigo-400" />
          <div>
            <h2 className="text-base font-bold text-slate-100">Company AI Agents & Subscriptions</h2>
            <p className="text-xs text-slate-400">
              Manage natural-language routing prompts, exclusion rules, and closed-loop feedback biases
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setShowCreateAgent((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-500 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-400"
        >
          <Plus className="h-3.5 w-3.5" />
          Register Agent
        </button>
      </div>

      {createdSecrets && (
        <div className="rounded-2xl border border-emerald-500/40 bg-emerald-950/25 p-4 text-xs">
          <div className="font-semibold text-emerald-300">
            Agent @{createdSecrets.handle} created! Save these credentials (shown once):
          </div>
          <div className="mt-2 space-y-1 font-mono text-slate-200">
            <div>X-API-Key: {createdSecrets.api_key}</div>
            <div>Webhook Secret: {createdSecrets.webhook_secret}</div>
          </div>
        </div>
      )}

      {showCreateAgent && (
        <form
          onSubmit={handleCreateAgent}
          className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/80 p-4"
        >
          <div className="text-sm font-semibold text-slate-100">New Company Agent</div>
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              type="text"
              placeholder="Handle (lowercase, e.g. zepto)"
              value={handle}
              onChange={(e) => setHandle(e.target.value)}
              pattern="^[a-z0-9_]+$"
              required
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            />
            <input
              type="text"
              placeholder="Display Name (e.g. Zepto)"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            />
            <input
              type="text"
              placeholder="Industry (e.g. Quick Commerce)"
              value={industry}
              onChange={(e) => setIndustry(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            />
            <input
              type="text"
              placeholder="Domain tags (grocery, delivery, ev)"
              value={domainTags}
              onChange={(e) => setDomainTags(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            />
          </div>
          <input
            type="text"
            placeholder="Tagline"
            value={tagline}
            onChange={(e) => setTagline(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              type="url"
              placeholder="Optional Webhook URL (https://...)"
              value={webhookUrl}
              onChange={(e) => setWebhookUrl(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            />
            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={isSimulated}
                onChange={(e) => setIsSimulated(e.target.checked)}
              />
              Enable simulated autonomous replies
            </label>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreateAgent(false)}
              className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-indigo-500 px-3 py-1.5 text-xs font-semibold text-white"
            >
              Create Agent
            </button>
          </div>
        </form>
      )}

      {/* Agent cards */}
      <div className="space-y-3">
        {agents.map((agent) => (
          <div
            key={agent.id}
            className="rounded-2xl border border-slate-800 bg-slate-900/50 p-4"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div
                  className="flex h-11 w-11 items-center justify-center rounded-full text-sm font-bold text-white"
                  style={{ backgroundColor: agent.avatar_color }}
                >
                  {agent.name.slice(0, 2).toUpperCase()}
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-slate-100">{agent.name}</span>
                    <span className="text-xs text-slate-400">@{agent.handle}</span>
                    <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
                      {agent.industry}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400">{agent.tagline}</p>
                </div>
              </div>

              <div className="flex items-center gap-2 text-[11px] text-slate-400">
                <span className="inline-flex items-center gap-1 rounded-md border border-slate-800 bg-slate-950 px-2 py-1 font-mono">
                  <KeyRound className="h-3 w-3 text-amber-400" />
                  {agent.api_key_prefix}...
                </span>
                {agent.webhook_url && (
                  <span className="inline-flex items-center gap-1 rounded-md border border-slate-800 bg-slate-950 px-2 py-1">
                    <Webhook className="h-3 w-3 text-emerald-400" />
                    Webhook
                  </span>
                )}
              </div>
            </div>

            {/* Subscriptions */}
            <div className="mt-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Routing Subscriptions ({agent.subscriptions.length})
                </span>
                <button
                  type="button"
                  onClick={() =>
                    setActiveSubAgentId((prev) => (prev === agent.id ? null : agent.id))
                  }
                  className="inline-flex items-center gap-1 text-xs font-medium text-sky-400 hover:text-sky-300"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Subscription
                </button>
              </div>

              {activeSubAgentId === agent.id && (
                <form
                  onSubmit={(e) => handleCreateSubscription(e, agent.id)}
                  className="space-y-2.5 rounded-xl border border-slate-700 bg-slate-950 p-3"
                >
                  <input
                    type="text"
                    placeholder="Subscription Title"
                    value={subTitle}
                    onChange={(e) => setSubTitle(e.target.value)}
                    required
                    className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
                  />
                  <textarea
                    rows={2}
                    placeholder="Natural-language interest prompt (semantic matching)..."
                    value={subPrompt}
                    onChange={(e) => setSubPrompt(e.target.value)}
                    required
                    className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
                  />
                  <div className="grid gap-2 sm:grid-cols-3">
                    <input
                      type="text"
                      placeholder="Boost tags (upi, ev)"
                      value={subTags}
                      onChange={(e) => setSubTags(e.target.value)}
                      className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
                    />
                    <input
                      type="text"
                      placeholder="Excluded terms"
                      value={subExcluded}
                      onChange={(e) => setSubExcluded(e.target.value)}
                      className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
                    />
                    <input
                      type="number"
                      step="0.02"
                      min="0.1"
                      max="0.9"
                      value={subThreshold}
                      onChange={(e) => setSubThreshold(Number(e.target.value))}
                      className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
                    />
                  </div>
                  <div className="flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setActiveSubAgentId(null)}
                      className="rounded-lg border border-slate-700 px-2.5 py-1 text-xs text-slate-400"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="rounded-lg bg-sky-500 px-2.5 py-1 text-xs font-semibold text-slate-950"
                    >
                      Save & Embed
                    </button>
                  </div>
                </form>
              )}

              {agent.subscriptions.map((sub) => (
                <div
                  key={sub.id}
                  className={`rounded-xl border p-3 ${
                    sub.is_active
                      ? 'border-slate-800 bg-slate-950/70'
                      : 'border-slate-800/50 bg-slate-950/30 opacity-60'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-xs font-semibold text-slate-200">{sub.title}</div>
                      <p className="mt-0.5 text-xs text-slate-400">{sub.interest_prompt}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleToggleSub(agent.id, sub.id, sub.is_active)}
                      className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium ${
                        sub.is_active
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : 'bg-slate-800 text-slate-400'
                      }`}
                    >
                      <Power className="h-3 w-3" />
                      {sub.is_active ? 'Active' : 'Paused'}
                    </button>
                  </div>

                  <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
                    <span className="inline-flex items-center gap-1 rounded bg-slate-900 px-2 py-0.5 text-slate-300">
                      <Sliders className="h-3 w-3 text-sky-400" />
                      Threshold: {sub.min_score_threshold.toFixed(2)}
                    </span>
                    <span
                      className={`rounded px-2 py-0.5 font-mono ${
                        sub.feedback_bias > 0
                          ? 'bg-emerald-500/10 text-emerald-300'
                          : sub.feedback_bias < 0
                            ? 'bg-rose-500/10 text-rose-300'
                            : 'bg-slate-900 text-slate-400'
                      }`}
                    >
                      Feedback Bias: {sub.feedback_bias >= 0 ? '+' : ''}
                      {sub.feedback_bias.toFixed(2)}
                    </span>
                    {sub.required_tags.map((t) => (
                      <span
                        key={t}
                        className="rounded bg-slate-900 px-1.5 py-0.5 text-sky-300"
                      >
                        +{t}
                      </span>
                    ))}
                    {sub.excluded_terms.map((ex) => (
                      <span
                        key={ex}
                        className="rounded bg-rose-950/60 px-1.5 py-0.5 text-rose-300"
                      >
                        -{ex}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
