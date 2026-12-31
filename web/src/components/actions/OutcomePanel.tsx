import type { ActionScenario, ScenarioRun } from "../../types/ActionsBundle";
import { compareOutcome, passedRepeats, runFor } from "../../lib/actions";
import { graderLabel } from "../../lib/vocabulary";
import { Mark } from "../Mark";
import { PassMark } from "./PassMark";

const NOT_APPLICABLE = "not applicable";

function Values({ values }: { values: string[] }) {
  if (values.length === 0) return <span className="muted">Nothing</span>;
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
    <div className="comparisons">
      {compareOutcome(scenario, run).map((item) => (
        <div
          key={item.label}
          className={`comparison${item.matches ? "" : " comparison-differs"}`}
          role="group"
          aria-label={item.label}
        >
          <h5>{item.label}</h5>
          <Mark tone={item.matches ? "pass" : "fail"}>{item.matches ? "Same" : "Differs"}</Mark>
          <dl>
            <dt>Expected</dt>
            <dd>
              <Values values={item.expected} />
            </dd>
            <dt>Happened</dt>
            <dd>
              <Values values={item.actual} />
            </dd>
          </dl>
        </div>
      ))}
    </div>
  );
}

function Checks({ run }: { run: ScenarioRun }) {
  return (
    <>
      <h4>Checks</h4>
      <ul className="plain-list checks" aria-label="Checks">
        {run.grades.map((grade) => (
          <li key={grade.grader}>
            {grade.reason.startsWith(NOT_APPLICABLE) ? (
              <Mark tone="neutral">Does not apply</Mark>
            ) : (
              <PassMark passed={grade.passed} />
            )}
            <span>{graderLabel(grade.grader)}</span>
          </li>
        ))}
      </ul>
      <details>
        <summary>What each check found</summary>
        <dl className="reasons">
          {run.grades.map((grade) => (
            <div key={grade.grader}>
              <dt>
                <code>{grade.grader}</code>
              </dt>
              <dd>{grade.reason}</dd>
            </div>
          ))}
        </dl>
      </details>
    </>
  );
}

function BaselineComparison({ scenario }: { scenario: ActionScenario }) {
  const before = `${passedRepeats(scenario.baseline)} of ${scenario.baseline.length}`;
  const after = `${passedRepeats(scenario.final)} of ${scenario.final.length}`;
  return (
    <>
      <p>
        Before tuning: passed in {before} runs. After: {after}.
      </p>
      <details>
        <summary>Run by run, before and after tuning</summary>
        <table>
          <caption>This scenario, baseline against final</caption>
          <thead>
            <tr>
              <th scope="col">Run</th>
              <th scope="col">Before (baseline)</th>
              <th scope="col">After (final)</th>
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
                  <PassMark passed={runFor(scenario, outcome.repeat)?.passed === true} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}

function verdictText(run: ScenarioRun): string {
  const applicable = run.grades.filter((grade) => !grade.reason.startsWith(NOT_APPLICABLE));
  const failed = applicable.filter((grade) => !grade.passed).length;
  return run.passed
    ? `Yes. It passed every check in run ${run.repeat}.`
    : `No. It failed ${failed} of ${applicable.length} checks in run ${run.repeat}.`;
}

export function OutcomePanel({ scenario, run }: { scenario: ActionScenario; run: ScenarioRun }) {
  return (
    <section className="card detail" aria-labelledby="outcome-heading">
      <h3 id="outcome-heading">Did it do the right thing?</h3>
      <p className={`verdict verdict-${run.passed ? "pass" : "fail"}`}>
        <Mark tone={run.passed ? "pass" : "fail"}>{verdictText(run)}</Mark>
      </p>
      <p>
        <strong>What should happen:</strong> {scenario.rationale}
      </p>
      <Comparison scenario={scenario} run={run} />
      <Checks run={run} />
      <BaselineComparison scenario={scenario} />
    </section>
  );
}
