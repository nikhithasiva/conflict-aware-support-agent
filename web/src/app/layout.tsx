import type { ReactNode } from "react";

import "./globals.css";

export const metadata = {
  title: "Conflict-aware support agent",
  description:
    "A support bot that notices when help articles contradict each other, shown with recorded results.",
  icons: { icon: "data:," },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" data-theme="ink">
      <body>{children}</body>
    </html>
  );
}
