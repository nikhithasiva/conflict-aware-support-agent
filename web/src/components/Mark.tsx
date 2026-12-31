export type Tone = "pass" | "fail" | "wait" | "neutral";

const ICONS: Record<Tone, string> = { pass: "✓", fail: "✕", wait: "⏳", neutral: "–" };

/** A status is always an icon and words, never colour alone. */
export function Mark({ tone, children }: { tone: Tone; children: string }) {
  return (
    <span className={`mark mark-${tone}`}>
      <span aria-hidden="true">{ICONS[tone]} </span>
      {children}
    </span>
  );
}
