import { describeAction } from "../../lib/actions";
import type { ApprovalItem, Decision, PolicyCheck } from "../../lib/liveApi";
import { Spinner } from "./Spinner";

export interface Deciding {
  actionId: string;
  decision: Decision;
}

interface ApprovalQueueProps {
  items: ApprovalItem[];
  deciding: Deciding | undefined;
  onDecide: (actionId: string, decision: Decision) => void;
}

function Check({ check }: { check: PolicyCheck | null }) {
  if (check === null) {
    return <p className="muted small">No policy check: this kind of request needs none.</p>;
  }
  return (
    <>
      <p className="small">
        Policy check {check.id}: <strong>{check.verdict}</strong>. {check.question}
      </p>
      {check.claims.map((claim, position) => (
        <blockquote key={position}>
          {claim.quote} <span className="muted">({claim.article_id})</span>
        </blockquote>
      ))}
    </>
  );
}

export function ApprovalQueue({ items, deciding, onDecide }: ApprovalQueueProps) {
  return (
    <section className="panel" aria-labelledby="approvals-heading">
      <h2 id="approvals-heading">Approval queue</h2>
      <p className="muted small">
        Nothing happens until a person decides. The buttons act as supervisor.
      </p>
      {items.length === 0 && <p className="empty">Nothing is waiting for approval.</p>}
      {items.map(({ action, customer, ticket, policy_check }) => {
        const busy = deciding?.actionId === action.id;
        const label = (decision: Decision, idle: string, working: string) =>
          busy && deciding?.decision === decision ? (
            <>
              <Spinner /> {working}
            </>
          ) : (
            idle
          );
        return (
          <article key={action.id} className="action-card action-pending approval">
            <p className="action-state">{describeAction(action.type, action.payload)}</p>
            <p className="small">
              {customer.name} ({customer.email}), ticket {ticket.id}, request {action.id}
            </p>
            {typeof action.payload.reason === "string" && (
              <p className="small">Agent&apos;s reason: {action.payload.reason}</p>
            )}
            <Check check={policy_check} />
            <div className="decisions">
              <button
                type="button"
                className="button"
                disabled={deciding !== undefined}
                onClick={() => onDecide(action.id, "approve")}
              >
                {label("approve", "Approve", "Approving…")}
              </button>
              <button
                type="button"
                className="button"
                disabled={deciding !== undefined}
                onClick={() => onDecide(action.id, "reject")}
              >
                {label("reject", "Reject", "Rejecting…")}
              </button>
            </div>
          </article>
        );
      })}
    </section>
  );
}
