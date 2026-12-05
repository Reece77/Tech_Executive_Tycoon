import { Button, NativeSelect, UnstyledButton } from '@mantine/core';
import { createColumnHelper, useTable } from '@tanstack/react-table';
import { useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router';
import { TalkFlags } from '../components/OneToOnePanel';
import { useOpenTalk, useTalks, type TalkPerson } from '../hooks/talks';
import { AttributeRange } from '../components/AttributeRange';
import { DataTable } from '../components/DataTable';
import { useTableViews } from '../hooks/useTableViews';
import { KpiTile } from '../components/KpiTile';
import { MoraleBar } from '../components/MoraleBar';
import { LeadershipFit } from '../components/LeadershipFit';
import { LeadsChip } from '../components/OrgNode';
import { LoadError, Loading } from '../components/ScreenState';
import { PageLayout } from '../components/PageLayout';
import { useUnlockedKeys } from '../hooks/onboarding';
import { StatusChip } from '../components/StatusChip';
import {
  useNewGameMeta,
  useOverview,
  usePeople,
  type NewGameMeta,
  type Overview,
  type Person,
} from '../hooks/api';
import { byStrength } from '../lib/attr';
import { formatMoneyWhole, formatWhole, humanize } from '../lib/format';
import { statusOf } from '../lib/status';
import { gameTableFeatures, type GameTableFeatures } from '../lib/table';

type View = 'overview' | 'skills';
// M64 (docs/ui/navigation.md): the People destination's tabs
const PEOPLE_TABS = [
  { key: 'roster', label: 'Roster', path: 'people', unlock: null },
  { key: 'family', label: 'Family', path: 'people/family', unlock: 'family' },
] as const;
const helper = createColumnHelper<GameTableFeatures, Person>();
const TOP_SKILLS = 3;

/** A flagged person's badges and the one-to-one action (M49, 61.2). */
function OneToOneCell({ saveId, person }: { saveId: string; person: TalkPerson | undefined }) {
  const open = useOpenTalk(saveId);
  const navigate = useNavigate();
  if (!person) return null;
  const flagged = person.flags.some((f) => f === 'unhappy' || f === 'approached');
  if (!flagged && person.held === '') return null;
  const blocked = person.held !== '' && person.held !== 'open';
  return (
    <span style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
      <TalkFlags person={person} compact />
      {blocked ? (
        <span className="tst-muted" style={{ fontSize: 12 }}>
          talked
        </span>
      ) : (
        <Button
          size="compact-xs"
          variant="light"
          data-testid="people-one-to-one"
          loading={open.isPending}
          onClick={() =>
            open.mutate(
              { kind: 'one_to_one', params: { person_id: person.person_id } },
              {
                onSuccess: (t) =>
                  void navigate(`/game/${saveId}/people/${person.person_id}?talk=${t.talk_id}`),
              },
            )
          }
        >
          {person.held === 'open' ? 'Resume' : 'One-to-one'}
        </Button>
      )}
    </span>
  );
}

function overviewColumns(saveId: string, talkPeople: ReadonlyMap<number, TalkPerson>) {
  return helper.columns([
    helper.accessor('name', {
      header: 'Name',
      sortFn: 'alphanumeric',
      enableHiding: false,
      cell: ({ row }) => (
        <span style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
          <Link
            to={`/game/${saveId}/people/${row.original.person_id}`}
            style={{ fontWeight: 600, textDecoration: 'none' }}
          >
            {row.original.name}
          </Link>
          {row.original.org?.leads_unit_id != null && <LeadsChip />}
          {/* M49 (61.2): unhappy or approached people are flagged, with a one-to-one */}
          <OneToOneCell saveId={saveId} person={talkPeople.get(row.original.person_id)} />
        </span>
      ),
    }),
    helper.accessor((p) => p.role_label ?? '', {
      id: 'role',
      header: 'Role',
      sortFn: 'alphanumeric',
    }),
    helper.accessor((p) => p.org?.unit_name ?? '', {
      id: 'unit',
      header: 'Unit',
      sortFn: 'alphanumeric',
      cell: ({ row }) => (
        <span style={{ color: 'var(--tst-text-2)' }} data-testid="person-unit">
          {row.original.org?.unit_name ?? ''}
        </span>
      ),
    }),
    helper.accessor((p) => p.city_label ?? '', {
      id: 'city',
      header: 'City',
      meta: { term: 'geo.work_city' },
      sortFn: 'alphanumeric',
      cell: ({ getValue }) => (
        <span style={{ color: 'var(--tst-text-2)' }} data-testid="person-city">
          {getValue()}
        </span>
      ),
    }),
    helper.accessor((p) => p.org?.manager_name ?? '', {
      id: 'manager',
      header: 'Manager',
      sortFn: 'alphanumeric',
      cell: ({ row }) => {
        const o = row.original.org;
        if (!o || o.manager_id === null) return <span className="tst-muted">—</span>;
        return (
          <Link to={`/game/${saveId}/people/${o.manager_id}`} data-testid="person-manager">
            {o.manager_name}
          </Link>
        );
      },
    }),
    helper.accessor((p) => p.level ?? '', {
      id: 'level',
      header: 'Level',
      sortFn: 'alphanumeric',
      cell: ({ getValue }) => (
        <span style={{ color: 'var(--tst-text-2)' }}>{humanize(getValue())}</span>
      ),
    }),
    helper.accessor('age', {
      header: 'Age',
      sortFn: 'basic',
      cell: ({ getValue }) => <span className="tst-num">{getValue()}</span>,
    }),
    helper.accessor((p) => (p.is_founder ? undefined : p.employment?.salary_cents), {
      id: 'salary',
      header: 'Salary',
      sortFn: 'basic',
      sortUndefined: 'last',
      cell: ({ row }) => (
        <span className="tst-num">
          {row.original.is_founder || !row.original.employment
            ? '—'
            : formatMoneyWhole(row.original.employment.salary_cents)}
        </span>
      ),
    }),
    helper.accessor((p) => p.morale ?? undefined, {
      id: 'morale',
      header: 'Morale',
      sortFn: 'basic',
      sortUndefined: 'last',
      cell: ({ row }) => <MoraleBar morale={row.original.morale} width={64} />,
    }),
    helper.accessor((p) => p.leadership_fit_high ?? undefined, {
      id: 'leadership_fit',
      header: 'Lead fit',
      sortFn: 'basic',
      sortUndefined: 'last',
      cell: ({ row }) => (
        <LeadershipFit
          low={row.original.leadership_fit_low}
          high={row.original.leadership_fit_high}
        />
      ),
    }),
    helper.display({
      id: 'top',
      header: 'Top skills',
      cell: ({ row }) => (
        // Wraps when space is short, so the whole table fits at 1440 wide (M7c).
        <span style={{ display: 'flex', flexWrap: 'wrap', columnGap: 10, rowGap: 2 }}>
          {[...row.original.skills]
            .sort(byStrength)
            .slice(0, TOP_SKILLS)
            .map((s) => (
              <span key={s.key} style={{ display: 'flex', gap: 6, alignItems: 'baseline' }}>
                <span className="tst-muted" style={{ fontSize: 12 }} title={s.label}>
                  {s.short_label}
                </span>
                <AttributeRange range={s.range} label={s.label} />
              </span>
            ))}
        </span>
      ),
    }),
    helper.accessor((p) => statusOf(p), {
      id: 'status',
      header: 'Status',
      sortFn: 'alphanumeric',
      cell: ({ row }) => <StatusChip status={statusOf(row.original)} />,
    }),
  ]);
}

function skillColumns(saveId: string, meta: NewGameMeta) {
  return helper.columns([
    helper.accessor('name', {
      header: 'Name',
      sortFn: 'alphanumeric',
      enableHiding: false,
      cell: ({ row }) => (
        <Link
          to={`/game/${saveId}/people/${row.original.person_id}`}
          style={{ fontWeight: 600, textDecoration: 'none' }}
        >
          {row.original.name}
        </Link>
      ),
    }),
    helper.accessor((p) => p.role_label ?? '', {
      id: 'role',
      header: 'Role',
      sortFn: 'alphanumeric',
    }),
    ...meta.skills.map((skill) =>
      helper.accessor(
        (p) => {
          const r = p.skills.find((s) => s.key === skill.key)?.range;
          return r ? r.min + r.max : 0; // sort by midpoint (display order only)
        },
        {
          id: skill.key,
          header: skill.label,
          meta: { term: 'skill_range' },
          sortFn: 'basic',
          sortDescFirst: true,
          cell: ({ row }) => {
            const attr = row.original.skills.find((s) => s.key === skill.key);
            return attr ? <AttributeRange range={attr.range} label={attr.label} /> : null;
          },
        },
      ),
    ),
  ]);
}

export function PeopleScreen() {
  const { saveId = '' } = useParams();
  const people = usePeople(saveId);
  const overview = useOverview(saveId);
  const meta = useNewGameMeta();
  const error = people.error ?? overview.error ?? meta.error;
  if (error)
    return (
      <LoadError
        title="Could not load your people"
        error={error}
        onRetry={() => {
          void people.refetch();
          void overview.refetch();
          void meta.refetch();
        }}
      />
    );
  if (!people.data || !overview.data || !meta.data) return <Loading />;
  return (
    <PeopleBody saveId={saveId} people={people.data} meta={meta.data} overview={overview.data} />
  );
}

function PeopleBody({
  saveId,
  people,
  meta,
  overview,
}: {
  saveId: string;
  people: Person[];
  meta: NewGameMeta;
  overview: Overview;
}) {
  const [view, setView] = useState<View>('overview');
  const [unitFilter, setUnitFilter] = useState('');
  const talks = useTalks(saveId); // M49: who is flagged; the roster loads without it
  const talkPeople = useMemo(
    () => new Map((talks.data?.people ?? []).map((p) => [p.person_id, p])),
    [talks.data],
  );
  const unitNames = useMemo(
    () => [...new Set(people.map((p) => p.org?.unit_name ?? ''))].filter(Boolean).sort(),
    [people],
  );
  const columns = useMemo(
    () => (view === 'overview' ? overviewColumns(saveId, talkPeople) : skillColumns(saveId, meta)),
    [view, saveId, meta, talkPeople],
  );
  const data = useMemo(
    () => (unitFilter ? people.filter((p) => (p.org?.unit_name ?? '') === unitFilter) : people),
    [people, unitFilter],
  );
  const views = useTableViews(`people.${view}`);
  const table = useTable({
    features: gameTableFeatures,
    columns,
    data,
    getRowId: (p) => String(p.person_id),
    ...views.tableProps,
  });
  const unlocked = useUnlockedKeys(saveId);
  const tabs = PEOPLE_TABS.filter(
    (t) => t.unlock === null || unlocked === null || unlocked.has(t.unlock),
  );

  const interestLabel = new Map(meta.interests.map((i) => [i.key, i.label]));
  const team = overview.team;
  return (
    <PageLayout
      title="People"
      subtitle={`${team.headcount} staff`}
      tabs={tabs.map((t) => ({ key: t.key, label: t.label, to: `/game/${saveId}/${t.path}` }))}
      activeTab="roster"
      tabsLabel="People"
      summary={
        <>
          <KpiTile
            term="kpi.headcount"
            label="Headcount"
            value={String(team.headcount)}
            note={team.on_notice ? `${team.on_notice} on notice` : 'None on notice'}
            testId="people-headcount"
          />
          <KpiTile
            term="kpi.people_cost"
            label="Monthly people cost"
            value={formatMoneyWhole(team.people_cost_cents)}
            note="Salaries, benefits, office"
            testId="people-cost"
          />
          <KpiTile
            term="kpi.avg_morale"
            label="Average morale"
            value={team.avg_morale === null ? 'n/a' : formatWhole(team.avg_morale)}
            note="Employees only"
            testId="people-morale"
          />
          <KpiTile
            term="kpi.mission"
            label="Company mission"
            small
            value={overview.mission.map((k) => interestLabel.get(k) ?? k).join(' · ') || 'None'}
            note="Shared interests lift morale"
          />
        </>
      }
      testId="people-page"
    >
      <DataTable
        table={table}
        label="Roster"
        rowTestId="person-row"
        empty="No one matches the filter."
        views={views}
        filter={{
          label: 'Filter by name or role',
          placeholder: 'Name or role  ( / )',
          match: (p, words) =>
            words.every(
              (w) =>
                p.name.toLowerCase().includes(w) || (p.role_label ?? '').toLowerCase().includes(w),
            ),
          byColumn: true,
        }}
        toolbar={
          <>
            <div
              role="group"
              aria-label="Column view"
              style={{
                display: 'flex',
                border: '1px solid var(--tst-border)',
                borderRadius: 6,
                overflow: 'hidden',
              }}
            >
              {(['overview', 'skills'] as const).map((v, i) => (
                <UnstyledButton
                  key={v}
                  aria-pressed={view === v}
                  onClick={() => setView(v)}
                  style={{
                    fontSize: 13,
                    padding: '8px 14px',
                    minHeight: 36,
                    color: view === v ? 'var(--tst-text)' : 'var(--tst-text-2)',
                    background: view === v ? 'var(--tst-panel-active)' : 'transparent',
                    borderLeft: i ? '1px solid var(--tst-border)' : 0,
                  }}
                >
                  {humanize(v)}
                </UnstyledButton>
              ))}
            </div>
            <NativeSelect
              w={180}
              aria-label="Filter by unit"
              data-testid="unit-filter"
              value={unitFilter}
              onChange={(e) => setUnitFilter(e.currentTarget.value)}
              data={[{ value: '', label: 'All units' }, ...unitNames]}
            />
          </>
        }
      />
      <p className="tst-muted" style={{ margin: 0, fontSize: 12 }}>
        Skill values are ranges until you know someone well; colors follow the range midpoint: grey
        1–5, white 6–10, green 11–15, gold 16–20.
      </p>
    </PageLayout>
  );
}
