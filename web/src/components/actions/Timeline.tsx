import type { ActionScenario, ScenarioRun, ToolCallRecord } from "../../types/ActionsBundle";
import { actionName, buildTimeline } from "../../lib/actions";
import type { TimelineEntry } from "../../lib/actions";
import { REQUEST_STATE_LABELS, STATUS_LABELS } from "../../lib/vocabulary";
import { ActionCard } from "./ActionCard";
import { ToolCalls } from "./ToolCalls";

function LookUps({ calls }: { calls: ToolCallRecord[] }) {
  if (calls.length === 0) return <p className="muted small">The agent used no tools here.</p>;
  const refused = calls.filter((call) => !call.ok).length;
  return (
    <details className="lookups">
      <summary>
        The agent looked things up ({calls.length} {calls.length === 1 ? "step" : "steps"}
        {refused > 0 && `, ${refused} refused by the server`})
      </summary>
      <ToolCalls calls={calls} />
    </details>
  );
}

type Proposal = Extract<TimelineEntry, { kind: "proposal" }>;

function Request({ entry }: { entry: Proposal }) {
  const later = REQUEST_STATE_LABELS[entry.action.status].toLowerCase();
  return (
    <li className="turn turn-agent">
      <p className="speaker">The agent asks for a {actionName(entry.action.type)}</p>
      <ActionCard action={entry.action} state="pending" />
      <p className="small">
        Nothing happens until a person approves this.
        {entry.action.status !== "pending" && ` What happened later: ${later}.`}
      </p>
    </li>
  );
}

function Decision({ entry }: { entry: Extract<TimelineEntry, { kind: "decision" }> }) {
  const verb = entry.decision === "approve" ? "approved" : "rejected";
  const { action } = entry;
  return (
    <li className="turn turn-person">
      <p className="speaker">A person decides (played by the test script)</p>
      {action === undefined ? (
        <p className="warning">
          The test script has a person {entry.decision} an action, but none had been requested.
        </p>
      ) : (
        <>
          <p>
            <strong>
              The person {verb} the {actionName(action.type)} request.
            </strong>
          </p>
          <ActionCard action={action} state={action.status} />
        </>
      )}
    </li>
  );
}

function Entry({ entry }: { entry: TimelineEntry }) {
  switch (entry.kind) {
    case "customer":
      return (
        <li className="turn turn-customer">
          <p className="speaker">Customer</p>
          <p className="bubble bubble-customer">{entry.text}</p>
        </li>
      );
    case "tools":
      return (
        <li className="turn turn-agent">
          <LookUps calls={entry.calls} />
        </li>
      );
    case "proposal":
      return <Request entry={entry} />;
    case "reply":
      return (
        <li className="turn turn-agent">
          <p className="speaker">Agent</p>
          {entry.output === null ? (
            <p className="empty">No reply was produced for this turn.</p>
          ) : (
            <>
              <p className="bubble bubble-agent">{entry.output.reply}</p>
              <p className="muted small">
                Status the agent reported: {STATUS_LABELS[entry.output.status]}
              </p>
            </>
          )}
        </li>
      );
    case "decision":
      return <Decision entry={entry} />;
  }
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
