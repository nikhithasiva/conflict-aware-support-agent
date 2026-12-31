export function PassMark({ passed }: { passed: boolean | undefined }) {
  if (passed === undefined) return <span className="muted">Not run</span>;
  return <span className={passed ? "pass" : "fail"}>{passed ? "✓ Pass" : "✗ Fail"}</span>;
}
