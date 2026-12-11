import { Navigate, useLocation, useParams } from 'react-router';
import { useUnlockedKeys } from '../hooks/onboarding';
import { DESTINATIONS, FINANCE_TAB_HOMES, fillPattern, openTabs, tabsOf } from '../lib/nav';

// M66 (docs/ui/navigation.md): the old paths' live redirects. Each keeps the route's parameters,
// the query string and the hash, so an inbox link written into a save before M66, a bookmark or
// a flow lands on the same screen at the map's path. Display only: no game logic.

function useTail(): string {
  const { search, hash } = useLocation();
  return `${search}${hash}`;
}

/** An old route: on to `to` (a pattern under /game/<save>/) with the same parameters. */
export function Moved({ to }: { to: string }) {
  const { saveId = '', ...params } = useParams();
  const tail = useTail();
  const clean: Record<string, string> = {};
  for (const [k, v] of Object.entries(params)) if (v !== undefined) clean[k] = v;
  return <Navigate to={`/game/${saveId}/${fillPattern(to, clean)}${tail}`} replace />;
}

/** `finance/<tab>` for a tab key no route names: the statements, as Finance did before. */
export function FinanceTabRedirect() {
  const { saveId = '', tab = '' } = useParams();
  const tail = useTail();
  const home = FINANCE_TAB_HOMES[tab] ?? 'finance/statements';
  return <Navigate to={`/game/${saveId}/${home}${tail}`} replace />;
}

/** A destination's own path (`media`, `chips`...): its first open tab. */
export function DestinationIndex({ destination }: { destination: string }) {
  const { saveId = '' } = useParams();
  const tail = useTail();
  const unlocked = useUnlockedKeys(saveId);
  const d = DESTINATIONS.find((x) => x.key === destination);
  if (!d) return <Navigate to={`/game/${saveId}/inbox`} replace />;
  const first = openTabs(d, unlocked)[0] ?? tabsOf(d)[0];
  return <Navigate to={`/game/${saveId}/${first.path}${tail}`} replace />;
}
