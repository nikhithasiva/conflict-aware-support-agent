"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { liveClient } from "../../lib/liveApi";
import type {
  ApprovalItem,
  AuditEntry,
  Decision,
  TicketDetail,
  TicketSummary,
} from "../../lib/liveApi";
import { ApprovalQueue } from "./ApprovalQueue";
import type { Deciding } from "./ApprovalQueue";
import { AuditTrail } from "./AuditTrail";
import { Chat } from "./Chat";
import type { TurnLog } from "./Chat";
import { Spinner } from "./Spinner";

interface Snapshot {
  tickets: TicketSummary[];
  detail: TicketDetail | undefined;
  approvals: ApprovalItem[];
  audit: AuditEntry[];
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

export function LiveTab({ baseUrl }: { baseUrl: string }) {
  const client = useMemo(() => liveClient(baseUrl), [baseUrl]);
  const [ticketId, setTicketId] = useState<string | undefined>(undefined);
  const [snapshot, setSnapshot] = useState<Snapshot | undefined>(undefined);
  const [turns, setTurns] = useState<TurnLog>({});
  const [loading, setLoading] = useState(true);
  const [sendingText, setSendingText] = useState<string | undefined>(undefined);
  const [deciding, setDeciding] = useState<Deciding | undefined>(undefined);
  const [error, setError] = useState<string | undefined>(undefined);

  const load = useCallback(
    async (wanted: string | undefined): Promise<Snapshot> => {
      const tickets = await client.tickets();
      const id = wanted ?? tickets[0]?.id;
      const [detail, audit, approvals] = await Promise.all([
        id === undefined ? undefined : client.ticket(id),
        id === undefined ? [] : client.audit(id),
        client.approvals(),
      ]);
      return { tickets, detail, audit, approvals };
    },
    [client],
  );

  useEffect(() => {
    let superseded = false;
    setLoading(true);
    load(ticketId)
      .then((next) => {
        if (!superseded) setSnapshot(next);
      })
      .catch((failure: unknown) => {
        if (!superseded) setError(messageOf(failure));
      })
      .finally(() => {
        if (!superseded) setLoading(false);
      });
    return () => {
      superseded = true;
    };
  }, [load, ticketId]);

  async function refresh() {
    setSnapshot(await load(snapshot?.detail?.ticket.id));
  }

  async function refreshAfter() {
    try {
      await refresh();
    } catch (failure) {
      setError(messageOf(failure));
    }
  }

  /** True once the server has run the turn, so the same message is not paid for twice. */
  async function send(message: string): Promise<boolean> {
    const id = snapshot?.detail?.ticket.id;
    if (id === undefined) return false;
    setSendingText(message);
    setError(undefined);
    try {
      const turn = await client.send(id, message);
      const reply = turn.ticket.messages.findLast((item) => item.author === "agent");
      if (reply) setTurns((known) => ({ ...known, [reply.id]: turn }));
      await refreshAfter();
      return true;
    } catch (failure) {
      setError(messageOf(failure));
      return false;
    } finally {
      setSendingText(undefined);
    }
  }

  async function decide(actionId: string, decision: Decision) {
    setDeciding({ actionId, decision });
    setError(undefined);
    try {
      await client.decide(actionId, decision);
    } catch (failure) {
      setError(messageOf(failure));
    }
    await refreshAfter();
    setDeciding(undefined);
  }

  const detail = snapshot?.detail;
  return (
    <>
      {error !== undefined && (
        <p className="error-banner" role="alert">
          {error}
        </p>
      )}
      {loading && (
        <p role="status">
          <Spinner /> Loading…
        </p>
      )}
      {snapshot && (
        <main className="columns live-columns">
          <section className="panel" aria-labelledby="chat-heading">
            <h2 id="chat-heading">Ticket chat</h2>
            <label className="filter-select">
              Ticket{" "}
              <select
                value={ticketId ?? detail?.ticket.id ?? ""}
                disabled={sendingText !== undefined}
                onChange={(event) => {
                  setError(undefined);
                  setTicketId(event.target.value);
                }}
              >
                {snapshot.tickets.map((ticket) => (
                  <option key={ticket.id} value={ticket.id}>
                    {ticket.id}: {ticket.customer_name} ({ticket.status})
                  </option>
                ))}
              </select>
            </label>
            {detail && (
              <Chat
                key={detail.ticket.id}
                detail={detail}
                turns={turns}
                sendingText={sendingText}
                onSend={send}
              />
            )}
          </section>
          <div className="stack">
            <ApprovalQueue items={snapshot.approvals} deciding={deciding} onDecide={decide} />
            <AuditTrail entries={snapshot.audit} />
          </div>
        </main>
      )}
    </>
  );
}
