import { leadingSentences } from "../lib/text";

/** A recorded reply: its opening, with anything longer folded away. */
export function ReplyBubble({ reply }: { reply: string }) {
  const { lead, rest } = leadingSentences(reply);
  return (
    <div className="bubble bubble-agent">
      <p>{lead}</p>
      {rest && (
        <details>
          <summary>Show full reply</summary>
          <p>{rest}</p>
        </details>
      )}
    </div>
  );
}
