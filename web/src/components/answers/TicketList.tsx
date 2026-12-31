import type { Ticket } from "../../types/WebBundle";
import { GROUP_ORDER, filterTickets, groupCounts } from "../../lib/bundle";
import type { GroupFilter } from "../../lib/bundle";
import { GROUP_WORDING, firstWords, ticketCategoryLabel } from "../../lib/vocabulary";
import { SidePanel } from "../SidePanel";

interface TicketListProps {
  tickets: Ticket[];
  filter: GroupFilter;
  selectedId: string | undefined;
  onFilterChange: (filter: GroupFilter) => void;
  onSelect: (ticketId: string) => void;
}

const FILTERS: GroupFilter[] = ["all", ...GROUP_ORDER];

function filterName(filter: GroupFilter): string {
  return filter === "all" ? "All tickets" : GROUP_WORDING[filter].label;
}

function TicketItem(props: { ticket: Ticket; current: boolean; onSelect: (id: string) => void }) {
  const { ticket, current, onSelect } = props;
  return (
    <li>
      <button
        type="button"
        className="item"
        aria-current={current ? "true" : undefined}
        onClick={() => onSelect(ticket.id)}
      >
        <span className="item-title">
          {ticketCategoryLabel(ticket.category)}: {firstWords(ticket.text)}
        </span>
        <span className="item-meta">
          <span>{GROUP_WORDING[ticket.group].label}</span>
          <span className="item-id">{ticket.id}</span>
        </span>
      </button>
    </li>
  );
}

export function TicketList(props: TicketListProps) {
  const { tickets, filter, selectedId } = props;
  const counts = groupCounts(tickets);
  const visible = filterTickets(tickets, filter);
  return (
    <SidePanel
      title="Tickets"
      headingId="ticket-list-heading"
      toggleLabel={`Choose another ticket (${tickets.length})`}
      selection={selectedId}
    >
      <label className="field">
        Show
        <select
          value={filter}
          onChange={(event) => props.onFilterChange(event.target.value as GroupFilter)}
        >
          {FILTERS.map((option) => (
            <option key={option} value={option}>
              {filterName(option)} ({counts[option]})
            </option>
          ))}
        </select>
      </label>
      {filter !== "all" && (
        <p className="muted small">
          {GROUP_WORDING[filter].help} Project term: {GROUP_WORDING[filter].term}.
        </p>
      )}
      {visible.length === 0 ? (
        <p className="empty">No tickets in this group.</p>
      ) : (
        <ul className="item-list" aria-label="Tickets">
          {visible.map((ticket) => (
            <TicketItem
              key={ticket.id}
              ticket={ticket}
              current={ticket.id === selectedId}
              onSelect={props.onSelect}
            />
          ))}
        </ul>
      )}
    </SidePanel>
  );
}
