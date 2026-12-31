import { useState } from "react";

import type { WebBundle } from "../../types/WebBundle";
import { repeatNumbers } from "../../lib/bundle";
import type { GroupFilter } from "../../lib/bundle";
import { TabIntro } from "../TabIntro";
import { FixList } from "./FixList";
import { TicketDetail } from "./TicketDetail";
import { TicketList } from "./TicketList";

interface AnswersTabProps {
  bundle: WebBundle;
  ticketId: string | undefined;
  repeat: number;
  onRepeatChange: (repeat: number) => void;
  onSelect: (ticketId: string) => void;
  onViewTrace: (traceId: string) => void;
}

export function AnswersTab(props: AnswersTabProps) {
  const { bundle, ticketId, repeat, onSelect } = props;
  const [filter, setFilter] = useState<GroupFilter>("all");
  const ticket = bundle.tickets.find((candidate) => candidate.id === ticketId);

  function openFromFixList(next: string) {
    setFilter("all");
    onSelect(next);
    document.documentElement.scrollTop = 0;
  }

  return (
    <>
      <TabIntro title="Answering questions">
        The same customer question, put to an ordinary bot and to this agent.
      </TabIntro>
      <div className="browser">
        <TicketList
          tickets={bundle.tickets}
          filter={filter}
          selectedId={ticketId}
          onFilterChange={setFilter}
          onSelect={onSelect}
        />
        <TicketDetail
          ticket={ticket}
          runs={bundle.runs}
          repeat={repeat}
          onRepeatChange={props.onRepeatChange}
          articles={bundle.articles}
          onViewTrace={props.onViewTrace}
        />
      </div>
      <FixList entries={bundle.fix_list} articles={bundle.articles} onSelectTicket={openFromFixList} />
    </>
  );
}
