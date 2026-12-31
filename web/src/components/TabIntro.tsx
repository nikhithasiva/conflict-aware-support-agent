import type { ReactNode } from "react";

export function TabIntro({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="tab-intro">
      <h2>{title}</h2>
      <p>{children}</p>
    </div>
  );
}
