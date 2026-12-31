import type { ArticleMeta, CheckOutput, FlaggedPair } from "../../types/WebBundle";
import { articleTitle, claimsFlaggedFirst, findArticle } from "../../lib/bundle";

interface EvidenceProps {
  check: CheckOutput;
  flaggedPair: FlaggedPair | null;
  articles: ArticleMeta[];
}

export function Evidence({ check, flaggedPair, articles }: EvidenceProps) {
  const conflict = check.conflict;
  if (!conflict) return null;
  const claims = claimsFlaggedFirst(check, flaggedPair);
  return (
    <section className="evidence" aria-labelledby="evidence-heading">
      <h3 id="evidence-heading">The two help articles disagree</h3>
      <p>{conflict.explanation}</p>
      <div className="claims">
        {claims.map((claim, index) => {
          const article = findArticle(articles, claim.article_id);
          return (
            <figure className="claim" key={`${claim.article_id}-${index}`}>
              <figcaption>
                <strong>{articleTitle(articles, claim.article_id)}</strong>
                {article && <span className="muted small">Last updated {article.updated}</span>}
              </figcaption>
              <blockquote>{claim.quote}</blockquote>
              <p className="small">What it says: {claim.claim}</p>
            </figure>
          );
        })}
      </div>
      {conflict.likely_stale && (
        <p className="suggestion">
          Suggestion: <strong>{articleTitle(articles, conflict.likely_stale)}</strong> is likely out
          of date.
        </p>
      )}
      <p className="muted small">Kind of disagreement: {conflict.kind}</p>
    </section>
  );
}
