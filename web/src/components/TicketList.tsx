import type { Ticket } from "../types/WebBundle";
import { GROUP_LABELS, GROUP_ORDER, filterTickets, groupCounts } from "../lib/bundle";
import type { GroupFilter } from "../lib/bundle";

interface TicketListProps {
  tickets: Ticket[];
  filter: GroupFilter;
  selectedId: string | undefined;
  onFilterChange: (filter: GroupFilter) => void;
  onSelect: (ticketId: string) => void;
}

const FILTERS: GroupFilter[] = ["all", ...GROUP_ORDER];

function filterName(filter: GroupFilter): string {
  return filter === "all" ? "All" : GROUP_LABELS[filter];
}

function excerpt(text: string): string {
  return text.length > 70 ? `${text.slice(0, 70)}…` : text;
}

export function TicketList({ tickets, filter, selectedId, onFilterChange, onSelect }: TicketListProps) {
  const counts = groupCounts(tickets);
  const visible = filterTickets(tickets, filter);
  return (
    <section className="panel" aria-labelledby="ticket-list-heading">
      <h2 id="ticket-list-heading">Tickets</h2>
      <div className="filters" role="group" aria-label="Filter tickets by group">
        {FILTERS.map((option) => (
          <button
            key={option}
            type="button"
            className="chip"
            aria-pressed={filter === option}
            onClick={() => onFilterChange(option)}
          >
            {filterName(option)} ({counts[option]})
          </button>
        ))}
      </div>
      {visible.length === 0 ? (
        <p className="empty">No tickets in this group.</p>
      ) : (
        <ul className="ticket-list">
          {visible.map((ticket) => (
            <li key={ticket.id}>
              <button
                type="button"
                className="ticket-item"
                aria-current={ticket.id === selectedId ? "true" : undefined}
                onClick={() => onSelect(ticket.id)}
              >
                <span className="ticket-id">{ticket.id}</span>
                <span className={`group-label group-${ticket.group}`}>{GROUP_LABELS[ticket.group]}</span>
                <span className="ticket-excerpt">{excerpt(ticket.text)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
