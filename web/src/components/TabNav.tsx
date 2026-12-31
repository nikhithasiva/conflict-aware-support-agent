import type { MouseEvent } from "react";

import { formatHash } from "../lib/route";
import type { TabName } from "../lib/route";

const TAB_LABELS: Record<TabName, string> = {
  overview: "Overview",
  answers: "Answering questions",
  actions: "Taking actions",
  results: "All results",
  live: "Live",
};

interface TabNavProps {
  tabs: TabName[];
  current: TabName;
  onOpen: (tab: TabName) => void;
}

export function TabNav({ tabs, current, onOpen }: TabNavProps) {
  function open(event: MouseEvent, tab: TabName) {
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    onOpen(tab);
  }
  return (
    <nav className="tabs" aria-label="Views">
      {tabs.map((tab) => (
        <a
          key={tab}
          href={formatHash({ tab })}
          aria-current={tab === current ? "page" : undefined}
          onClick={(event) => open(event, tab)}
        >
          {TAB_LABELS[tab]}
        </a>
      ))}
    </nav>
  );
}
