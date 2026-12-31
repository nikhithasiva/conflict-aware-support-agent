/** Client for the local live-mode API. The types mirror `src/api/models.py`. */

export type TicketStatus = "open" | "answered" | "escalated" | "pending_approval";

export interface TicketSummary {
  id: string;
  customer_id: string;
  customer_name: string;
  text: string;
  status: TicketStatus;
  created_at: string;
}

export interface TicketMessage {
  id: string;
  author: "customer" | "agent" | "supervisor";
  body: string;
  created_at: string;
}

export interface PolicyCheck {
  id: string;
  question: string;
  verdict: "consistent" | "conflict" | "no_coverage";
  claims: { article_id: string; quote: string; claim: string }[];
}

export interface PendingAction {
  id: string;
  ticket_id: string;
  type: "refund" | "billing_email_change";
  status: "pending" | "approved" | "rejected" | "executed";
  payload: Record<string, unknown>;
}

export interface TicketDetail {
  ticket: TicketSummary;
  messages: TicketMessage[];
  internal_notes: TicketMessage[];
  pending_actions: PendingAction[];
  policy_checks: PolicyCheck[];
}

export interface ToolCall {
  tool: string;
  arguments: Record<string, unknown>;
  ok: boolean;
  error_code: string | null;
}

export interface MessageResponse {
  output: { reply: string; status: Exclude<TicketStatus, "open"> };
  tool_calls: ToolCall[];
  run_status: "completed" | "failed" | "budget_exceeded";
  ticket: TicketDetail;
}

export interface ApprovalItem {
  action: PendingAction;
  ticket: TicketSummary;
  customer: { id: string; name: string; email: string };
  policy_check: PolicyCheck | null;
}

export interface AuditEntry {
  id: string;
  actor: string;
  role: string;
  tool: string;
  result_status: string;
  created_at: string;
}

export type Decision = "approve" | "reject";

export class LiveApiError extends Error {}

async function errorText(response: Response): Promise<string> {
  const body = (await response.json().catch(() => null)) as { message?: unknown } | null;
  const detail = typeof body?.message === "string" ? body.message : response.statusText;
  return `The server refused the request (${response.status}). ${detail}`;
}

export function liveClient(baseUrl: string) {
  const base = baseUrl.replace(/\/$/, "");

  async function request<Body>(path: string, init?: RequestInit): Promise<Body> {
    let response: Response;
    try {
      response = await fetch(`${base}${path}`, init);
    } catch {
      throw new LiveApiError(`Cannot reach the live API at ${base}. Is "uv run api" running?`);
    }
    if (!response.ok) throw new LiveApiError(await errorText(response));
    return (await response.json()) as Body;
  }

  const ticket = (id: string) => `/api/tickets/${encodeURIComponent(id)}`;

  return {
    tickets: () => request<TicketSummary[]>("/api/tickets"),
    ticket: (id: string) => request<TicketDetail>(ticket(id)),
    audit: (id: string) => request<AuditEntry[]>(`${ticket(id)}/audit`),
    approvals: () => request<ApprovalItem[]>("/api/approvals"),
    send: (id: string, message: string) =>
      request<MessageResponse>(`${ticket(id)}/messages`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      }),
    decide: (actionId: string, decision: Decision) =>
      request<unknown>(`/api/approvals/${encodeURIComponent(actionId)}/${decision}`, {
        method: "POST",
        headers: { "X-Role": "supervisor" },
      }),
  };
}

export type LiveClient = ReturnType<typeof liveClient>;
