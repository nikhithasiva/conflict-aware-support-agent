"use client";

import { useState } from "react";

import type { ActionsBundle } from "../types/ActionsBundle";
import type { WebBundle } from "../types/WebBundle";
import { defaultTicketId, isFixtureData, repeatNumbers } from "../lib/bundle";
import type { GroupFilter } from "../lib/bundle";
import { ActionsTab } from "./actions/ActionsTab";
import { FixtureBanner } from "./FixtureBanner";
import { FixList } from "./FixList";
import { Lanes } from "./Lanes";
import { LiveTab } from "./live/LiveTab";
import { ResultsTab } from "./ResultsTab";
import { TicketList } from "./TicketList";
import { TraceDrawer } from "./TraceDrawer";

type TabName = "tickets" | "results" | "actions" | "live";

const SUBTITLES: Record<TabName, string> = {
  tickets:
    "Recorded results: a plain retrieval bot against an agent that escalates when help articles contradict each other.",
  results:
    "Recorded results: a plain retrieval bot against an agent that escalates when help articles contradict each other.",
  actions:
    "Recorded runs: an agent that works a ticket with tools, and proposes refunds and email changes for a person to approve.",
  live: "Live mode on this machine: every message runs the agent and costs an API call.",
};

interface DemoAppProps {
  bundle: WebBundle;
  actions?: ActionsBundle;
}

export function DemoApp({ bundle, actions }: DemoAppProps) {
  const liveApi = process.env.NEXT_PUBLIC_LIVE_API;
  const repeats = repeatNumbers(bundle.runs);
  const [tab, setTab] = useState<TabName>("tickets");
  const [filter, setFilter] = useState<GroupFilter>("all");
  const [selectedId, setSelectedId] = useState(defaultTicketId(bundle.tickets));
  const [repeat, setRepeat] = useState(repeats[0] ?? 1);
  const [traceId, setTraceId] = useState<string | undefined>(undefined);

  const selectedTicket = bundle.tickets.find((ticket) => ticket.id === selectedId);

  function selectTicket(ticketId: string) {
    setSelectedId(ticketId);
    setFilter("all");
    setTab("tickets");
  }

  return (
    <div className="app">
      {isFixtureData(bundle) && <FixtureBanner />}
      <header className="app-header">
        <div>
          <h1>{bundle.product_name}</h1>
          <p className="muted">{SUBTITLES[tab]}</p>
        </div>
        <nav className="tabs" aria-label="Views">
          <button type="button" aria-pressed={tab === "tickets"} onClick={() => setTab("tickets")}>
            Tickets
          </button>
          <button type="button" aria-pressed={tab === "results"} onClick={() => setTab("results")}>
            Results
          </button>
          {actions && (
            <button
              type="button"
              aria-pressed={tab === "actions"}
              onClick={() => setTab("actions")}
            >
              Agent actions
            </button>
          )}
          {liveApi && (
            <button type="button" aria-pressed={tab === "live"} onClick={() => setTab("live")}>
              Live
            </button>
          )}
        </nav>
        {(tab === "tickets" || tab === "results") && (
          <label className="repeat-select">
            Repeat{" "}
            <select value={repeat} onChange={(event) => setRepeat(Number(event.target.value))}>
              {repeats.map((number) => (
                <option key={number} value={number}>
                  Run {number}
                </option>
              ))}
            </select>
          </label>
        )}
      </header>
      {tab === "tickets" && (
        <main className="columns">
          <TicketList
            tickets={bundle.tickets}
            filter={filter}
            selectedId={selectedId}
            onFilterChange={setFilter}
            onSelect={setSelectedId}
          />
          <Lanes
            ticket={selectedTicket}
            runs={bundle.runs}
            repeat={repeat}
            articles={bundle.articles}
            onViewTrace={setTraceId}
          />
          <FixList entries={bundle.fix_list} articles={bundle.articles} onSelectTicket={selectTicket} />
        </main>
      )}
      {tab === "results" && (
        <main>
          <ResultsTab bundle={bundle} actions={actions} />
        </main>
      )}
      {tab === "actions" && actions && <ActionsTab bundle={actions} />}
      {tab === "live" && liveApi && <LiveTab baseUrl={liveApi} />}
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
