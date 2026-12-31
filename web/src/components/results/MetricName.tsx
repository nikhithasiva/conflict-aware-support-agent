import { metricWording } from "../../lib/vocabulary";

export function MetricName({ metric }: { metric: string }) {
  const { label, term } = metricWording(metric);
  return (
    <>
      {label}
      {term && <span className="term">{term}</span>}
    </>
  );
}
