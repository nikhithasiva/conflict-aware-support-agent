"use client";

import { useRef, useState } from "react";

import type { ActionsBundle } from "../types/ActionsBundle";
import type { WebBundle } from "../types/WebBundle";
import { isFixtureData, repeatNumbers } from "../lib/bundle";
import { defaultAnswerTicketId } from "../lib/examples";
import type { Route, TabName } from "../lib/route";
import { useHashRoute } from "../lib/useHashRoute";
import { ActionsTab } from "./actions/ActionsTab";
import { AnswersTab } from "./answers/AnswersTab";
import { FixtureBanner } from "./FixtureBanner";
import { LiveTab } from "./live/LiveTab";
import { OverviewTab } from "./overview/OverviewTab";
import { ResultsTab } from "./results/ResultsTab";
import { TabIntro } from "./TabIntro";
import { TabNav } from "./TabNav";
import { TraceDrawer } from "./TraceDrawer";

interface DemoAppProps {
  bundle: WebBundle;
  actions?: ActionsBundle;
}

function availableTabs(hasActions: boolean, hasLive: boolean): TabName[] {
  const tabs: TabName[] = ["overview", "answers"];
  if (hasActions) tabs.push("actions");
  tabs.push("results");
  if (hasLive) tabs.push("live");
  return tabs;
}

export function DemoApp({ bundle, actions }: DemoAppProps) {
  const liveApi = process.env.NEXT_PUBLIC_LIVE_API;
  const tabs = availableTabs(actions !== undefined, Boolean(liveApi));
  const { tab, items, navigate } = useHashRoute(tabs);
  const repeats = repeatNumbers(bundle.runs);
  const [repeat, setRepeat] = useState(repeats[0] ?? 1);
  const [traceId, setTraceId] = useState<string | undefined>(undefined);
  const mainRef = useRef<HTMLElement>(null);

  const requested = bundle.tickets.find((ticket) => ticket.id === items.answers);
  const ticketId = requested?.id ?? defaultAnswerTicketId(bundle);

  function openExample(route: Route) {
    setRepeat(repeats[0] ?? 1);
    navigate(route);
    mainRef.current?.focus({ preventScroll: true });
  }

  return (
    <div className="app">
      {isFixtureData(bundle) && <FixtureBanner />}
      <header className="app-header">
        <p className="brand">
          <strong>{bundle.product_name}</strong>
          <span>Support AI demo</span>
        </p>
        <TabNav tabs={tabs} current={tab} onOpen={(next) => navigate({ tab: next })} />
      </header>
      <main ref={mainRef} tabIndex={-1}>
        {tab === "overview" && (
          <OverviewTab bundle={bundle} actions={actions} onOpen={openExample} />
        )}
        {tab === "answers" && (
          <AnswersTab
            bundle={bundle}
            ticketId={ticketId}
            repeat={repeat}
            onRepeatChange={setRepeat}
            onSelect={(item) => navigate({ tab: "answers", item }, "replace")}
            onViewTrace={setTraceId}
          />
        )}
        {tab === "actions" && actions && (
          <ActionsTab
            bundle={actions}
            scenarioId={items.actions}
            onSelect={(item) => navigate({ tab: "actions", item }, "replace")}
          />
        )}
        {tab === "results" && (
          <ResultsTab bundle={bundle} actions={actions} onOpen={openExample} />
        )}
        {tab === "live" && liveApi && (
          <>
            <TabIntro title="Live">
              Live mode on this machine: send a message as the customer, then approve or reject what
              the agent asks for. Every message runs the agent and costs an API call.
            </TabIntro>
            <LiveTab baseUrl={liveApi} />
          </>
        )}
      </main>
      {traceId !== undefined && (
        <TraceDrawer
          traceId={traceId}
          events={bundle.traces[traceId]}
          onClose={() => setTraceId(undefined)}
        />
      )}
    </div>
  );
}
