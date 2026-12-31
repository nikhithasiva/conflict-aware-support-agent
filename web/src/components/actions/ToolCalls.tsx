import type { JsonValue } from "../../types/ActionsBundle";
import { keyArguments } from "../../lib/actions";
import { toolLabel } from "../../lib/vocabulary";

export interface ShownCall {
  tool: string;
  arguments: Record<string, JsonValue>;
  ok: boolean;
  error_code: string | null;
}

export function ToolCalls({ calls }: { calls: ShownCall[] }) {
  if (calls.length === 0) return <p className="muted small">No tool calls in this turn.</p>;
  return (
    <ol className="tool-calls" aria-label="Tool calls, in order">
      {calls.map((call, position) => (
        <li key={position} className={call.ok ? undefined : "refused"}>
          <span>{toolLabel(call.tool)}</span> <code className="tool-name">{call.tool}</code>{" "}
          {!call.ok && (
            <strong className="warning">
              <span aria-hidden="true">✕ </span>Refused: {call.error_code ?? "unknown"}
            </strong>
          )}
          <span className="tool-arguments">
            {keyArguments(call.arguments).map(({ name, value }) => (
              <span key={name}>
                {name}: {value}
              </span>
            ))}
          </span>
        </li>
      ))}
    </ol>
  );
}
