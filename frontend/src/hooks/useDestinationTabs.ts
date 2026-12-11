import { useLocation, useParams } from 'react-router';
import type { PageTab } from '../components/PageLayout';
import { destinationOf, openTabs, screenOf, type Destination } from '../lib/nav';
import { useUnlockedKeys } from './onboarding';

// M66: the destination on screen and its open tabs (docs/ui/navigation.md), as PageLayout tabs.

export interface DestinationTabs {
  destination: Destination | undefined;
  tabs: PageTab[];
  activeTab: string | undefined;
}

/** The destination on screen and its open tabs as PageLayout tabs. `testIds` keeps a flow's
 * older test id for a tab (by the tab's path); `keep` shows a tab even while it is closed (a
 * screen whose own route answers before its system opens). */
export function useDestinationTabs(
  testIds: Readonly<Record<string, string>> = {},
  keep: readonly string[] = [],
): DestinationTabs {
  const { saveId = '' } = useParams();
  const { pathname } = useLocation();
  const here = pathname.replace(`/game/${saveId}/`, '');
  const unlocked = useUnlockedKeys(saveId);
  const destination = destinationOf(here);
  const screen = screenOf(here)?.path;
  if (!destination) return { destination, tabs: [], activeTab: undefined };
  const open = new Set(openTabs(destination, unlocked).map((t) => t.path));
  const shown = openTabs(destination, null).filter(
    (t) => open.has(t.path) || keep.includes(t.path) || t.path === screen,
  );
  const tabs = shown.map((t) => ({
    key: t.path,
    label: t.label,
    to: `/game/${saveId}/${t.path}`,
    testId: testIds[t.path] ?? `page-tab-${t.path.replace(/\//g, '-')}`,
  }));
  const active =
    shown.find((t) => t.path === screen)?.path ??
    (screen === 'finance/statements' || screen === 'history/timeline' ? shown[0]?.path : undefined);
  return { destination, tabs: shown.length > 1 ? tabs : [], activeTab: active };
}
