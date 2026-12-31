import type { ActionScenario, ScenarioRun } from "../../types/ActionsBundle";
import { compareOutcome, passedRepeats, runFor } from "../../lib/actions";
import { VERSION_NAMES, graderLabel } from "../../lib/vocabulary";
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
      <h4>What we verified</h4>
      <ul className="plain-list checks" aria-label="What we verified">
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
        <summary>Why each one passed or failed</summary>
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

function passedTimes(passed: number, repeats: number): string {
  return `passed ${passed} of ${repeats} times`;
}

function VersionSentence({ scenario }: { scenario: ActionScenario }) {
  const { baseline, final } = scenario;
  return (
    <p>
      {VERSION_NAMES.baseline.label}: {passedTimes(passedRepeats(baseline), baseline.length)}.{" "}
      {VERSION_NAMES.final.label}: {passedTimes(passedRepeats(final), final.length)}.
    </p>
  );
}

function VersionTable({ scenario }: { scenario: ActionScenario }) {
  return (
    <table>
      <caption>This test case, first version against improved version</caption>
      <thead>
        <tr>
          <th scope="col">Repeat</th>
          <th scope="col">{VERSION_NAMES.baseline.label}</th>
          <th scope="col">{VERSION_NAMES.final.label}</th>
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
  );
}

function verdictText(run: ScenarioRun): string {
  if (run.passed) return "Yes. Everything we verified passed.";
  const applicable = run.grades.filter((grade) => !grade.reason.startsWith(NOT_APPLICABLE));
  const failed = applicable.filter((grade) => !grade.passed).length;
  return `No. ${failed} of the ${applicable.length} things we verified failed.`;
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
      <VersionSentence scenario={scenario} />
      <details>
        <summary>Show what we verified</summary>
        <Comparison scenario={scenario} run={run} />
        <Checks run={run} />
        <VersionTable scenario={scenario} />
      </details>
    </section>
  );
}
