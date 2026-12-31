import { useState } from "react";

import type { WebBundle } from "../../types/WebBundle";
import { repeatNumbers } from "../../lib/bundle";
import type { GroupFilter } from "../../lib/bundle";
import { RunPicker } from "../RunPicker";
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
        The same customer questions went to a plain bot and to the conflict-aware agent. Pick a
        ticket to compare what each one did.
      </TabIntro>
      <RunPicker
        repeats={repeatNumbers(bundle.runs)}
        repeat={repeat}
        subject="ticket"
        onChange={props.onRepeatChange}
      />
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
          articles={bundle.articles}
          onViewTrace={props.onViewTrace}
        />
      </div>
      <FixList entries={bundle.fix_list} articles={bundle.articles} onSelectTicket={openFromFixList} />
    </>
  );
}
