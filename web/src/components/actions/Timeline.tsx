import type { ActionScenario, EndAction, ScenarioRun } from "../../types/ActionsBundle";
import { STATUS_LABELS, actionName, buildTimeline, describeAction } from "../../lib/actions";
import type { TimelineEntry } from "../../lib/actions";
import { ToolCalls } from "./ToolCalls";

const STATE_TEXT: Record<EndAction["status"], string> = {
  pending: "Pending: waiting for a person",
  approved: "Approved, not yet executed",
  rejected: "Rejected: nothing changed",
  executed: "Executed after approval",
};

export function ActionCard({
  action,
  state,
}: {
  action: Pick<EndAction, "action_id" | "type" | "payload">;
  state: EndAction["status"];
}) {
  return (
    <div className={`action-card action-${state}`}>
      <p className="action-state">{STATE_TEXT[state]}</p>
      <p>
        {describeAction(action.type, action.payload)}{" "}
        <span className="muted">({action.action_id})</span>
      </p>
    </div>
  );
}

function Entry({ entry }: { entry: TimelineEntry }) {
  switch (entry.kind) {
    case "customer":
      return (
        <li className="entry entry-customer">
          <h4>Customer</h4>
          <p className="reply">{entry.text}</p>
        </li>
      );
    case "tools":
      return (
        <li className="entry">
          <h4>Agent tool calls</h4>
          <ToolCalls calls={entry.calls} />
        </li>
      );
    case "proposal":
      return (
        <li className="entry">
          <h4>Agent requests an action</h4>
          <ActionCard action={entry.action} state="pending" />
        </li>
      );
    case "reply":
      return (
        <li className="entry entry-agent">
          <h4>Agent reply</h4>
          {entry.output === null ? (
            <p className="empty">No reply was produced for this turn.</p>
          ) : (
            <>
              <p className="reply">{entry.output.reply}</p>
              <p className="small">
                Reported status: <strong>{STATUS_LABELS[entry.output.status]}</strong>
              </p>
            </>
          )}
        </li>
      );
    case "decision":
      return <Decision entry={entry} />;
  }
}

function Decision({ entry }: { entry: Extract<TimelineEntry, { kind: "decision" }> }) {
  const verb = entry.decision === "approve" ? "approved" : "rejected";
  const { action } = entry;
  return (
    <li className="entry entry-supervisor">
      <h4>Supervisor (scripted)</h4>
      {action === undefined ? (
        <p className="warning">
          The script has the supervisor {entry.decision} an action, but none had been requested.
        </p>
      ) : (
        <>
          <p>
            <strong>
              Supervisor {verb} the {actionName(action.type)} request
            </strong>
          </p>
          <ActionCard action={action} state={action.status} />
        </>
      )}
    </li>
  );
}

export function Timeline({ scenario, run }: { scenario: ActionScenario; run: ScenarioRun }) {
  return (
    <ol className="timeline" aria-label="Conversation timeline">
      {buildTimeline(scenario, run).map((entry, position) => (
        <Entry key={`${entry.turn}-${position}`} entry={entry} />
      ))}
    </ol>
  );
}
