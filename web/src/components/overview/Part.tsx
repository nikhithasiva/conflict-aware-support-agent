import type { ReactNode } from "react";

import type { ResultPair } from "../../lib/sentences";
import { Results } from "./Results";

interface PartProps {
  id: string;
  title: string;
  results: ResultPair | undefined;
  honesty: string;
  onMore: () => void;
  children: ReactNode;
}

export function Part({ id, title, results, honesty, onMore, children }: PartProps) {
  return (
    <section className="part" aria-labelledby={id}>
      <h2 id={id}>{title}</h2>
      {children}
      {results ? (
        <Results pair={results} label={`Result: ${title}`} />
      ) : (
        <p className="empty">No results are recorded yet.</p>
      )}
      <div className="part-end">
        <p className="muted">{honesty}</p>
        <button type="button" className="button button-strong" onClick={onMore}>
          See more examples
        </button>
      </div>
    </section>
  );
}
