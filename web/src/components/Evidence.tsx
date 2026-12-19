import type { ArticleMeta, CheckOutput, FlaggedPair } from "../types/WebBundle";
import { articleTitle, claimsFlaggedFirst, findArticle } from "../lib/bundle";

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
      <h3 id="evidence-heading">Evidence for the agent&apos;s escalation</h3>
      <div className="claims">
        {claims.map((claim, index) => {
          const article = findArticle(articles, claim.article_id);
          return (
            <figure className="claim" key={`${claim.article_id}-${index}`}>
              <figcaption>
                <strong>{articleTitle(articles, claim.article_id)}</strong>
                {article && <span className="muted"> · updated {article.updated}</span>}
              </figcaption>
              <blockquote>{claim.quote}</blockquote>
              <p>Claim: {claim.claim}</p>
            </figure>
          );
        })}
      </div>
      <p>
        <strong>Conflict kind:</strong> {conflict.kind}
      </p>
      <p>{conflict.explanation}</p>
      {conflict.likely_stale && (
        <p className="suggestion">
          Suggestion: <strong>{articleTitle(articles, conflict.likely_stale)}</strong> is likely stale.
        </p>
      )}
    </section>
  );
}
