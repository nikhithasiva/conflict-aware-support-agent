/** The view is kept in the URL hash, which works under any base path on a static host. */
export type TabName = "overview" | "answers" | "actions" | "results" | "live";

export interface Route {
  tab: TabName;
  item?: string;
}

export const HOME: Route = { tab: "overview" };

export function formatHash({ tab, item }: Route): string {
  return item === undefined ? `#${tab}` : `#${tab}/${encodeURIComponent(item)}`;
}

function decoded(text: string): string | undefined {
  try {
    return decodeURIComponent(text);
  } catch {
    return undefined;
  }
}

export function parseHash(hash: string, available: TabName[]): Route {
  const [name, item] = hash.replace(/^#/, "").split("/");
  const tab = available.find((candidate) => candidate === name);
  if (tab === undefined) return HOME;
  const chosen = item ? decoded(item) : undefined;
  return chosen === undefined ? { tab } : { tab, item: chosen };
}
