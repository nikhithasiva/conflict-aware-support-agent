import { useState } from "react";
import type { FormEvent } from "react";

import type { JsonValue } from "../../types/ActionsBundle";
import { STATUS_LABELS } from "../../lib/vocabulary";
import type { MessageResponse, TicketDetail } from "../../lib/liveApi";
import { ActionCard } from "../actions/ActionCard";
import { ToolCalls } from "../actions/ToolCalls";
import type { ShownCall } from "../actions/ToolCalls";
import { Spinner } from "./Spinner";

/** Turns sent from this page, keyed by the id of the agent's reply message. */
export type TurnLog = Record<string, MessageResponse>;

function shownCalls(turn: MessageResponse): ShownCall[] {
  return turn.tool_calls.map((call) => ({
    ...call,
    arguments: call.arguments as Record<string, JsonValue>,
  }));
}

const AUTHORS: Record<string, string> = {
  customer: "Customer",
  agent: "Agent",
  supervisor: "Supervisor",
};

function Messages({ detail, turns }: { detail: TicketDetail; turns: TurnLog }) {
  const opening = { id: "opening", author: "customer", body: detail.ticket.text };
  return (
    <ol className="timeline" aria-label="Messages on this ticket">
      {[opening, ...detail.messages].map((message) => {
        const turn = turns[message.id];
        return (
          <li key={message.id} className={`turn turn-${message.author}`}>
            {turn && (
              <>
                <h4>What the agent did</h4>
                <ToolCalls calls={shownCalls(turn)} />
              </>
            )}
            <h4>{AUTHORS[message.author] ?? message.author}</h4>
            <p className={`bubble bubble-${message.author}`}>{message.body}</p>
            {turn && (
              <p className="small">
                Reported status: <strong>{STATUS_LABELS[turn.output.status]}</strong>
              </p>
            )}
            {turn && turn.run_status !== "completed" && (
              <p className="warning">The agent run did not finish; the ticket was escalated.</p>
            )}
          </li>
        );
      })}
    </ol>
  );
}

interface ChatProps {
  detail: TicketDetail;
  turns: TurnLog;
  sendingText: string | undefined;
  onSend: (message: string) => Promise<boolean>;
}

export function Chat({ detail, turns, sendingText, onSend }: ChatProps) {
  const [draft, setDraft] = useState("");
  const sending = sendingText !== undefined;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (await onSend(draft.trim())) setDraft("");
  }

  return (
    <>
      <p className="muted small">
        {detail.ticket.customer_name}, status {STATUS_LABELS[detail.ticket.status]}. The agent
        counts days from the date the ticket was created ({detail.ticket.created_at.slice(0, 10)}).
      </p>
      <Messages detail={detail} turns={turns} />
      {sending && (
        <div className="turn turn-customer">
          <h4>Customer</h4>
          <p className="bubble bubble-customer">{sendingText}</p>
          <p role="status">
            <Spinner /> The agent is working… tool calls appear when the turn ends.
          </p>
        </div>
      )}
      {detail.pending_actions.length > 0 && (
        <section aria-label="Requests on this ticket">
          <h3>Requests on this ticket</h3>
          {detail.pending_actions.map(({ id, type, payload, status }) => (
            <ActionCard key={id} action={{ action_id: id, type, payload }} state={status} />
          ))}
        </section>
      )}
      {detail.internal_notes.length > 0 && (
        <details>
          <summary>Internal notes ({detail.internal_notes.length})</summary>
          {detail.internal_notes.map((note) => (
            <p key={note.id} className="note">
              {note.body}
            </p>
          ))}
        </details>
      )}
      <form className="composer" onSubmit={submit}>
        <label htmlFor="live-message">Customer message</label>
        <textarea
          id="live-message"
          rows={3}
          maxLength={4000}
          value={draft}
          disabled={sending}
          onChange={(event) => setDraft(event.target.value)}
        />
        <button type="submit" className="button" disabled={sending || draft.trim() === ""}>
          {sending ? (
            <>
              <Spinner /> Sending…
            </>
          ) : (
            "Send (costs an API call)"
          )}
        </button>
      </form>
    </>
  );
}
