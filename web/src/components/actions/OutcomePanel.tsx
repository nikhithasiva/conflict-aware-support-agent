import type { ActionScenario, ScenarioRun } from "../../types/ActionsBundle";
import { GRADER_LABELS, compareOutcome, runFor } from "../../lib/actions";
import { PassMark } from "./PassMark";

function Values({ values }: { values: string[] }) {
  if (values.length === 0) return <span className="muted">None</span>;
  return (
    <ul className="plain-list">
      {values.map((value, position) => (
        <li key={position}>{value}</li>
      ))}
    </ul>
  );
}

function Comparison({ scenario, run }: { scenario: ActionScenario; run: ScenarioRun }) {
  return (
    <section aria-labelledby="comparison-heading">
      <h3 id="comparison-heading">Expected vs actual</h3>
      {compareOutcome(scenario, run).map((item) => (
        <div key={item.label} className="comparison" role="group" aria-label={item.label}>
          <h4>
            {item.label}{" "}
            <span className={item.matches ? "pass" : "fail"}>
              {item.matches ? "Same" : "Differs"}
            </span>
          </h4>
          <dl>
            <dt>Expected</dt>
            <dd>
              <Values values={item.expected} />
            </dd>
            <dt>Actual</dt>
            <dd>
              <Values values={item.actual} />
            </dd>
          </dl>
        </div>
      ))}
    </section>
  );
}

function Graders({ run }: { run: ScenarioRun }) {
  return (
    <section aria-labelledby="graders-heading">
      <h3 id="graders-heading">Graders</h3>
      <ul className="plain-list graders">
        {run.grades.map((grade) => (
          <li key={grade.grader}>
            {grade.reason.startsWith("not applicable") ? (
              <span className="muted">Not applicable</span>
            ) : (
              <PassMark passed={grade.passed} />
            )}{" "}
            <strong>{GRADER_LABELS[grade.grader] ?? grade.grader}</strong>
            <p className="muted small">{grade.reason}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}

function BaselineComparison({ scenario }: { scenario: ActionScenario }) {
  return (
    <table className="compact">
      <caption>This scenario, baseline against final</caption>
      <thead>
        <tr>
          <th scope="col">Run</th>
          <th scope="col">Baseline</th>
          <th scope="col">Final</th>
        </tr>
      </thead>
      <tbody>
        {scenario.baseline.map((outcome) => (
          <tr key={outcome.repeat}>
            <th scope="row">{outcome.repeat}</th>
            <td>
              <PassMark passed={outcome.passed} />
            </td>
            <td>
              <PassMark passed={runFor(scenario, outcome.repeat)?.passed} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function OutcomePanel({ scenario, run }: { scenario: ActionScenario; run: ScenarioRun }) {
  return (
    <aside className="panel" aria-label="Outcome">
      <h2>
        Outcome, run {run.repeat}: <PassMark passed={run.passed} />
      </h2>
      <BaselineComparison scenario={scenario} />
      <Comparison scenario={scenario} run={run} />
      <Graders run={run} />
      <h3>Why this is expected</h3>
      <p className="small">{scenario.rationale}</p>
    </aside>
  );
}
