import { useCallback, useEffect, useState } from "react";

import { HOME, formatHash, parseHash } from "./route";
import type { Route, TabName } from "./route";

interface Visit {
  route: Route;
  /** The last item opened on each tab, so switching tabs does not lose the place. */
  items: Partial<Record<TabName, string>>;
}

function visit(previous: Visit, route: Route): Visit {
  const items =
    route.item === undefined ? previous.items : { ...previous.items, [route.tab]: route.item };
  return { route, items };
}

export function useHashRoute(available: TabName[]) {
  const [state, setState] = useState<Visit>({ route: HOME, items: {} });
  const names = available.join(",");

  useEffect(() => {
    const read = () => {
      const route = parseHash(window.location.hash, names.split(",") as TabName[]);
      setState((previous) => visit(previous, route));
    };
    read();
    window.addEventListener("hashchange", read);
    window.addEventListener("popstate", read);
    return () => {
      window.removeEventListener("hashchange", read);
      window.removeEventListener("popstate", read);
    };
  }, [names]);

  /** "push" adds a history entry for a new view; "replace" is for picking within a list. */
  const navigate = useCallback((route: Route, mode: "push" | "replace" = "push") => {
    const write = mode === "push" ? "pushState" : "replaceState";
    window.history[write](null, "", formatHash(route));
    if (mode === "push") document.documentElement.scrollTop = 0;
    setState((previous) => visit(previous, route));
  }, []);

  return { tab: state.route.tab, items: state.items, navigate };
}
