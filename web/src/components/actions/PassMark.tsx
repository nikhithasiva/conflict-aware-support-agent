import { Mark } from "../Mark";

export function PassMark({ passed }: { passed: boolean }) {
  return <Mark tone={passed ? "pass" : "fail"}>{passed ? "Passed" : "Failed"}</Mark>;
}
