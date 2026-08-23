"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { Check, Send, X } from "lucide-react";

type RoleChoice = "support_northstar" | "support_lumenworks" | "ops_lead";

type Citation = {
  title: string;
  section?: string | null;
  page?: number | null;
  authority_tier: number;
  status: string;
  scope: string;
};

type ToolEvent = {
  tool: string;
  summary: string;
  data: Record<string, unknown>;
};

type PendingAction = {
  action_id: string;
  action_type: "create_escalation";
  account_id?: string | null;
  summary: string;
  confirmation_token: string;
};

type ChatResponse = {
  verdict: string;
  reasoning: string;
  confidence: "high" | "medium" | "low";
  citations: Citation[];
  tool_events: ToolEvent[];
  escalation_recommended: boolean;
  pending_action?: PendingAction | null;
};

type ChatMessage =
  | { id: string; kind: "user"; text: string }
  | { id: string; kind: "assistant"; response: ChatResponse };

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const roleConfig: Record<RoleChoice, { role: string; account_id: string | null; label: string }> = {
  support_northstar: { role: "support_agent", account_id: "ACCT-001", label: "Northstar support" },
  support_lumenworks: { role: "support_agent", account_id: "ACCT-002", label: "LumenWorks support" },
  ops_lead: { role: "ops_lead", account_id: null, label: "Ops lead" }
};

export default function Home() {
  const [roleChoice, setRoleChoice] = useState<RoleChoice>("support_northstar");
  const [token, setToken] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("Can Northstar cancel ORD-1001 without a cancellation fee? Explain why.");
  const [loading, setLoading] = useState(false);
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const selectedRole = useMemo(() => roleConfig[roleChoice], [roleChoice]);

  function changeRole(nextRole: RoleChoice) {
    setRoleChoice(nextRole);
    setMessages([]);
    setConfirmingId(null);
  }

  useEffect(() => {
    async function loadToken() {
      const response = await fetch(`${API_URL}/auth/demo-token`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          role: selectedRole.role,
          account_id: selectedRole.account_id,
          user_id: selectedRole.account_id ? `${selectedRole.role}-${selectedRole.account_id}` : selectedRole.role
        })
      });
      const data = await response.json();
      setToken(data.token);
    }
    loadToken().catch(() => setToken(""));
  }, [selectedRole]);

  async function sendMessage(event: FormEvent) {
    event.preventDefault();
    const text = input.trim();
    if (!text || !token || loading) return;
    setLoading(true);
    setInput("");
    setMessages((current) => [...current, { id: crypto.randomUUID(), kind: "user", text }]);
    try {
      const response = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({ message: text })
      });
      if (!response.ok) {
        throw new Error(await response.text());
      }
      const data = (await response.json()) as ChatResponse;
      setMessages((current) => [...current, { id: crypto.randomUUID(), kind: "assistant", response: data }]);
    } catch (error) {
      const fallback: ChatResponse = {
        verdict: "The backend request failed.",
        reasoning: error instanceof Error ? error.message : "Unknown error",
        confidence: "low",
        citations: [],
        tool_events: [],
        escalation_recommended: true
      };
      setMessages((current) => [...current, { id: crypto.randomUUID(), kind: "assistant", response: fallback }]);
    } finally {
      setLoading(false);
    }
  }

  async function confirmAction(action: PendingAction) {
    if (!token || confirmingId) return;
    setConfirmingId(action.action_id);
    try {
      const response = await fetch(`${API_URL}/actions/${action.action_id}/confirm`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({ confirmation_token: action.confirmation_token })
      });
      const data = await response.json();
      const result: ChatResponse = {
        verdict: response.ok ? "Escalation created." : "Escalation was not created.",
        reasoning: response.ok ? JSON.stringify(data.escalation, null, 2) : data.detail || "Confirmation failed.",
        confidence: response.ok ? "high" : "low",
        citations: [],
        tool_events: [{ tool: "commit_action", summary: response.ok ? "Committed escalation" : "Commit failed", data }],
        escalation_recommended: false
      };
      setMessages((current) => [...current, { id: crypto.randomUUID(), kind: "assistant", response: result }]);
    } finally {
      setConfirmingId(null);
    }
  }

  return (
    <main className="page">
      <header className="header">
        <div className="brand">
          <h1>ParcelPilot Support Agent</h1>
          <span>Internal support workspace</span>
        </div>
        <div className="roleBar">
          <select className="select" value={roleChoice} onChange={(event) => changeRole(event.target.value as RoleChoice)}>
            {Object.entries(roleConfig).map(([key, value]) => (
              <option key={key} value={key}>
                {value.label}
              </option>
            ))}
          </select>
        </div>
      </header>

      <section className="main">
        <div className="chatShell">
          <div className="messages">
            {messages.length === 0 && (
              <div className="message assistant">
                <div className="bubble">
                  Ask a policy, order, SLA, service-credit, or escalation question. Tool calls and citations will appear below each answer.
                </div>
              </div>
            )}

            {messages.map((message) =>
              message.kind === "user" ? (
                <div className="message user" key={message.id}>
                  <div className="bubble">{message.text}</div>
                </div>
              ) : (
                <AssistantMessage key={message.id} response={message.response} onConfirm={confirmAction} confirmingId={confirmingId} />
              )
            )}
          </div>

          <form className="composer" onSubmit={sendMessage}>
            <textarea value={input} onChange={(event) => setInput(event.target.value)} placeholder="Ask ParcelPilot support..." />
            <button className="button" disabled={loading || !token}>
              <Send size={16} />
              Send
            </button>
          </form>
        </div>

        <aside className="sidePanel">
          <h2>Demo context</h2>
          <p>
            Current role: <strong>{selectedRole.label}</strong>
          </p>
          <p>The backend token is signed, and repository functions apply account scope before returning data.</p>
          <div className="status">
            <p>Expected data path:</p>
            <p>
              <code>data/raw/</code>
            </p>
          </div>
          <h2>Try</h2>
          <ul>
            <li>Can Northstar cancel ORD-1001 without a cancellation fee?</li>
            <li>A pickup is three hours late because of carrier fault. Should I get a service credit?</li>
            <li>Create an escalation for this issue.</li>
          </ul>
        </aside>
      </section>
    </main>
  );
}

function AssistantMessage({
  response,
  onConfirm,
  confirmingId
}: {
  response: ChatResponse;
  onConfirm: (action: PendingAction) => void;
  confirmingId: string | null;
}) {
  return (
    <div className="message assistant">
      <div className="bubble">
        <strong>{response.verdict}</strong>
        {"\n\n"}
        {response.reasoning}
        {"\n\n"}
        <span className="meta">Confidence: {response.confidence}</span>
        {response.escalation_recommended && <span className="meta"> · Escalation recommended</span>}
      </div>

      {response.tool_events.length > 0 && (
        <div className="toolTrace">
          {response.tool_events.map((event, index) => (
            <details className="toolItem" key={`${event.tool}-${index}`}>
              <summary>
                {event.tool}: {event.summary}
              </summary>
              <pre>{JSON.stringify(event.data, null, 2)}</pre>
            </details>
          ))}
        </div>
      )}

      {response.citations.length > 0 && (
        <div className="citations">
          {response.citations.map((citation, index) => (
            <span className="citation" key={`${citation.title}-${index}`}>
              {citation.title}
              {citation.section ? ` · ${citation.section}` : ""}
              {citation.page ? ` · p.${citation.page}` : ""} · tier {citation.authority_tier}
            </span>
          ))}
        </div>
      )}

      {response.pending_action && (
        <div className="confirmCard">
          <strong>Confirmation required</strong>
          <span>{response.pending_action.summary}</span>
          <span className="meta">
            Account: {response.pending_action.account_id || "not linked"} · Action ID: {response.pending_action.action_id}
          </span>
          <div className="confirmActions">
            <button
              className="button"
              disabled={confirmingId === response.pending_action.action_id}
              onClick={() => onConfirm(response.pending_action as PendingAction)}
            >
              <Check size={16} />
              Confirm
            </button>
            <button className="button secondary" disabled={confirmingId === response.pending_action.action_id}>
              <X size={16} />
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
