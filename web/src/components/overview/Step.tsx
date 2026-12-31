import type { ReactNode } from "react";

interface StepProps {
  number: number;
  title: string;
  className?: string;
  children?: ReactNode;
}

export function Step({ number, title, className = "", children }: StepProps) {
  return (
    <li className={`step ${className}`}>
      <h3>
        <span className="step-number" aria-hidden="true">
          {number}
        </span>
        {title}
      </h3>
      <div className="step-body">{children}</div>
    </li>
  );
}
