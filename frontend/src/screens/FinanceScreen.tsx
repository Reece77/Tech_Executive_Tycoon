import { NativeSelect } from '@mantine/core';
import { Link, useParams, useSearchParams } from 'react-router';
import { PageLayout } from '../components/PageLayout';
import { useDestinationTabs } from '../hooks/useDestinationTabs';
import { useUnlockedKeys } from '../hooks/onboarding';
import { DESTINATIONS, FINANCE_TAB_HOMES, openTabs } from '../lib/nav';
import { usePublic } from '../hooks/api';
import { useGroup } from '../hooks/group';
import { BoardTab } from './finance/BoardTab';
import { CapTableTab } from './finance/CapTableTab';
import { ConglomerateTab } from './finance/ConglomerateTab';
import { DealsTab } from './finance/DealsTab';
import { DebtTab } from './finance/DebtTab';
import { DivisionsTab } from './finance/DivisionsTab';
import { FundraisingTab } from './finance/FundraisingTab';
import { GroupTab } from './finance/GroupTab';
import { MeetingsTab } from './finance/MeetingsTab';
import { StatementsTab } from './finance/StatementsTab';
import { StockTab } from './finance/StockTab';

const FINANCE_TABS = [
  { key: 'statements', label: 'Statements' },
  { key: 'divisions', label: 'Divisions' },
  { key: 'captable', label: 'Cap table' },
  { key: 'fundraising', label: 'Fundraising' },
  { key: 'debt', label: 'Debt' }, // M10
  { key: 'stock', label: 'Stock' }, // M13: once public
  { key: 'board', label: 'Board' },
  { key: 'meetings', label: 'Meetings' }, // M48: board meetings, earnings calls, investor days
  { key: 'deals', label: 'Deals' }, // M14: acquisitions
  { key: 'group', label: 'Group' }, // M16: the holding company and its subsidiaries
  { key: 'conglomerate', label: 'Conglomerate' }, // M43: the group across its industries
] as const;
// M16 (31.2): the company switcher scopes these tabs to one company of the group
const SCOPED: readonly string[] = ['statements', 'captable', 'board'];
export type TabKey = (typeof FINANCE_TABS)[number]['key'];

// M66: Finance's eleven tabs became four destinations (Accounts, Capital, Board, Group;
// docs/ui/navigation.md), each with its own paths. They are still one screen with one company
// switcher; a link to each sibling destination keeps them a click apart (and keeps the flows'
// `finance-tab-<key>` ids).
const HOME_TAB: Readonly<Record<string, TabKey>> = {
  ...Object.fromEntries(
    Object.entries(FINANCE_TAB_HOMES).map(([key, path]) => [path, key as TabKey]),
  ),
  finance: 'statements',
};

/** Finance (nav key 7, M4b): statements, divisions (M8), the cap table, fundraising, debt
 * (M10), the stock once public (M13), the board, deals (M14) and the group (M16), with a
 * company switcher for the statements, the cap table and the board. */
export function FinanceScreen({ tab }: { tab: TabKey }) {
  const { saveId = '' } = useParams();
  const [search, setSearch] = useSearchParams();
  const listed = Boolean(usePublic(saveId).data?.stock);
  const group = useGroup(saveId).data;
  const unlocked = useUnlockedKeys(saveId);
  const raw = search.get('company');
  const companyId = raw === null ? undefined : Number(raw);
  const current = FINANCE_TABS.find((t) => t.key === tab) ?? FINANCE_TABS[0];
  const testIds = Object.fromEntries(
    Object.entries(HOME_TAB).map(([path, key]) => [path, `finance-tab-${key}`]),
  );
  const { destination, tabs, activeTab } = useDestinationTabs(testIds);
  // The Stock tab shows once public; its route still answers (a short note) before then.
  const shown = tabs.filter((t) => t.key !== 'capital/stock' || listed || tab === 'stock');
  const siblings = DESTINATIONS.filter(
    (d) => d.group === 'finance' && d.key !== destination?.key,
  ).map((d) => {
    const first = openTabs(d, unlocked)[0] ?? openTabs(d, null)[0];
    const key = HOME_TAB[first.path] ?? 'statements';
    return { label: d.label, path: first.path, key };
  });
  const switcher = group && group.entities.length > 1 && SCOPED.includes(current.key) && (
    <NativeSelect
      aria-label="Company"
      data-testid="company-switcher"
      value={String(companyId ?? group.entities[0]?.company_id ?? '')}
      onChange={(e) => setSearch({ company: e.currentTarget.value })}
      data={group.entities.map((e) => ({
        value: String(e.company_id),
        label: `${'  '.repeat(e.depth)}${e.name}${e.depth === 0 && group.entities.length > 1 ? ' (group)' : ''}`,
      }))}
    />
  );
  return (
    <PageLayout
      title={destination?.label ?? 'Finance'}
      subtitle={shown.length === 0 ? current.label : undefined}
      tabs={shown}
      activeTab={activeTab}
      tabsLabel={destination?.label ?? 'Finance'}
      actions={
        <>
          {switcher}
          <nav aria-label="Finance" className="tst-related" data-testid="finance-siblings">
            {siblings.map((d) => (
              <Link
                key={d.path}
                to={`/game/${saveId}/${d.path}`}
                data-testid={`finance-tab-${d.key}`}
              >
                {d.label}
              </Link>
            ))}
          </nav>
        </>
      }
    >
      <TabBody tab={current.key} saveId={saveId} companyId={companyId} />
    </PageLayout>
  );
}

function TabBody({
  tab,
  saveId,
  companyId,
}: {
  tab: TabKey;
  saveId: string;
  companyId: number | undefined;
}) {
  switch (tab) {
    case 'statements':
      return <StatementsTab saveId={saveId} companyId={companyId} />;
    case 'divisions':
      return <DivisionsTab saveId={saveId} />;
    case 'captable':
      return <CapTableTab saveId={saveId} companyId={companyId} />;
    case 'fundraising':
      return <FundraisingTab saveId={saveId} />;
    case 'debt':
      return <DebtTab saveId={saveId} />;
    case 'stock':
      return <StockTab saveId={saveId} />;
    case 'board':
      return <BoardTab saveId={saveId} companyId={companyId} />;
    case 'meetings':
      return <MeetingsTab saveId={saveId} />;
    case 'deals':
      return <DealsTab saveId={saveId} />;
    case 'group':
      return <GroupTab saveId={saveId} />;
    case 'conglomerate':
      return <ConglomerateTab saveId={saveId} />;
  }
}
