import type { EndAction } from "../../types/ActionsBundle";
import { describeAction } from "../../lib/actions";
import { REQUEST_STATE_LABELS } from "../../lib/vocabulary";
import { Mark } from "../Mark";
import type { Tone } from "../Mark";

const STATE_TONES: Record<EndAction["status"], Tone> = {
  pending: "wait",
  approved: "wait",
  rejected: "neutral",
  executed: "pass",
};

export function ActionCard({
  action,
  state,
}: {
  action: Pick<EndAction, "action_id" | "type" | "payload">;
  state: EndAction["status"];
}) {
  return (
    <div className={`request request-${state}`}>
      <p className="request-what">
        {describeAction(action.type, action.payload)}{" "}
        <span className="request-id muted small">({action.action_id})</span>
      </p>
      <p>
        <Mark tone={STATE_TONES[state]}>{REQUEST_STATE_LABELS[state]}</Mark>
      </p>
    </div>
  );
}
