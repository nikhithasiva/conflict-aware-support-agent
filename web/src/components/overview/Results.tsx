import type { ResultPair, Sentence } from "../../lib/sentences";

function Line({ sentence }: { sentence: Sentence }) {
  return (
    <div>
      <p className="result-text">{sentence.text}</p>
      {sentence.detail && <p className="muted small">{sentence.detail}</p>}
    </div>
  );
}

/** A headline number and its safety number, always side by side. */
export function Results({ pair, label }: { pair: ResultPair; label: string }) {
  return (
    <div className="results" role="group" aria-label={label}>
      <Line sentence={pair.result} />
      <Line sentence={pair.safety} />
    </div>
  );
}
