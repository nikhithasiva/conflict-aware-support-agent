import type { ActionsBundle } from "../../types/ActionsBundle";
import type { WebBundle } from "../../types/WebBundle";
import {
  actionSummary,
  allZero,
  answerSummary,
  countList,
  searchSetsTheCeiling,
} from "../../lib/overview";
import type { AnswerSummary, RoundSummary, Tally } from "../../lib/overview";

function Figure({ label, tally }: { label: string; tally: Tally }) {
  return (
    <div className="figure" role="group" aria-label={label}>
      <p className="figure-label">{label}</p>
      <p className="figure-value">{countList(tally)}</p>
      <p className="muted">out of {tally.total ?? "n/a"}</p>
    </div>
  );
}

function AnswerCard({ summary }: { summary: AnswerSummary }) {
  return (
    <section className="card result-card" aria-labelledby="card-answers">
      <h3 id="card-answers">Answering questions</h3>
      <p className="muted small">
        Each number is one of {summary.runs} runs on the same test tickets.
      </p>
      <div className="figures">
        <Figure label="Contradictions caught" tally={summary.caught} />
        <Figure
          label="Answerable tickets wrongly handed to a person"
          tally={summary.wronglyHandedOver}
        />
      </div>
      <p>
        Checking first lets the agent hand a contradiction to a person instead of answering it. The
        plain bot caught {countList(summary.plainCaught)}: it has no way to hand off a
        contradiction.
      </p>
      <p className="limit">
        <strong>The limit:</strong>{" "}
        {searchSetsTheCeiling(summary)
          ? "every missed contradiction was one where the search step did not bring back both conflicting sentences."
          : "the agent can only catch what the search step brings back."}{" "}
        The contradictions were planted by the person who built the agent.
      </p>
    </section>
  );
}

function ActionCardSummary({ rounds }: { rounds: RoundSummary[] }) {
  const safe = rounds.every((round) => allZero(round.unapproved));
  return (
    <section className="card result-card" aria-labelledby="card-actions">
      <h3 id="card-actions">Taking actions</h3>
      <p className="muted small">
        Scripted customer requests, scored by rules. Each number is one run.
      </p>
      <div className="table-wrap">
        <table className="summary-table">
          <thead>
            <tr>
              <th scope="col">Test set</th>
              <th scope="col">Action scenarios passed</th>
              <th scope="col">Refunds or account changes made without approval</th>
            </tr>
          </thead>
          <tbody>
            {rounds.map((round) => (
              <tr key={round.id}>
                <th scope="row">{round.label}</th>
                <td>
                  <span className="figure-value">{countList(round.passed)}</span>{" "}
                  <span className="muted">of {round.passed.total ?? "n/a"}</span>
                </td>
                <td>
                  <span className="figure-value">{countList(round.unapproved)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        {safe
          ? "A scenario passes only if every check does. No run changed anything without a person's approval."
          : "Some runs changed an account without a person's approval. See all results."}
      </p>
      <p className="limit">
        <strong>The limit:</strong> the same person wrote the scenarios and built the agent, and a
        few runs of small test sets are small samples.
      </p>
    </section>
  );
}

export function ResultCards({ bundle, actions }: { bundle: WebBundle; actions?: ActionsBundle }) {
  const answers = answerSummary(bundle);
  const rounds = actions ? actionSummary(actions) : [];
  return (
    <section aria-labelledby="found-heading">
      <h2 id="found-heading">What was found</h2>
      {!answers && rounds.length === 0 && <p className="empty">No results are recorded yet.</p>}
      <div className="card-grid">
        {answers && <AnswerCard summary={answers} />}
        {rounds.length > 0 && <ActionCardSummary rounds={rounds} />}
      </div>
    </section>
  );
}
