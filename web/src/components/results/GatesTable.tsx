import type { GateResult } from "../../types/WebBundle";
import { gateLabel, pipelineLabel } from "../../lib/vocabulary";
import { Mark } from "../Mark";

export function GatesTable({ caption, gates }: { caption: string; gates: GateResult[] }) {
  if (gates.length === 0) return <p className="empty">No minimum results were set.</p>;
  return (
    <div className="table-wrap">
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">What we verified</th>
            <th scope="col">Who</th>
            <th scope="col">Required</th>
            <th scope="col">Worst repeat</th>
            <th scope="col">Result</th>
          </tr>
        </thead>
        <tbody>
          {gates.map((gate) => (
            <tr key={`${gate.pipeline}-${gate.gate}`}>
              <th scope="row">{gateLabel(gate.gate)}</th>
              <td>{pipelineLabel(gate.pipeline)}</td>
              <td>
                {gate.direction === "min" ? "at least" : "at most"} {gate.threshold}
              </td>
              <td>
                {gate.observed} of {gate.out_of}
              </td>
              <td>
                <Mark tone={gate.passed ? "pass" : "fail"}>{gate.passed ? "Pass" : "Fail"}</Mark>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
