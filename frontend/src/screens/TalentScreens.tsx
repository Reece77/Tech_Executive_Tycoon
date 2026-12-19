// The Talent screens (M70, formulas.md 69): Scouting (scouts, their assignments and reports),
// Shortlist (the pool with your ranges beside each scout's report; watch and approach),
// Universities (partnerships, interns, graduate places, the intake and employer reputation) and
// Training (courses, budgets and training centres). Everything shown is a range, a word or a
// count from the API (69.9); nothing is computed here.
import { Alert, Button, NumberInput, Select } from '@mantine/core';
import { createColumnHelper } from '@tanstack/react-table';
import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router';
import { AttributeRange } from '../components/AttributeRange';
import { MoneyCell, NumberCell } from '../components/Cells';
import { DataTable } from '../components/DataTable';
import { Explain } from '../components/Explain';
import { ScreenPage } from '../components/ScreenPage';
import { EmptyState, LoadError, Loading, Panel } from '../components/ScreenState';
import { Term } from '../components/Term';
import { useGameTable } from '../hooks/useGameTable';
import {
  useTalent,
  useTalentAction,
  type Budget,
  type Course,
  type Prospect,
  type Scout,
  type Talent,
  type University,
} from '../hooks/talent';
import { type Range } from '../lib/attr';
import { formatMoney, formatMoneyShort } from '../lib/format';
import { type GameTableFeatures } from '../lib/table';

const scoutHelper = createColumnHelper<GameTableFeatures, Scout>();
const prospectHelper = createColumnHelper<GameTableFeatures, Prospect>();
const universityHelper = createColumnHelper<GameTableFeatures, University>();
const courseHelper = createColumnHelper<GameTableFeatures, Course>();
const budgetHelper = createColumnHelper<GameTableFeatures, Budget>();

/** One line of a prospect's comparison: an attribute, your range and each report's. */
interface CompareRow {
  key: string;
  label: string;
  own: Range;
  reports: (Range | null)[];
}
const compareHelper = createColumnHelper<GameTableFeatures, CompareRow>();

const SOURCE: Record<Prospect['source'], string> = {
  rival: 'At a rival',
  freelancer: 'Freelance',
  graduate: 'Graduate',
  student: 'Student',
};

function useScreen(title: string, body: (saveId: string, t: Talent) => React.ReactNode) {
  const { saveId = '' } = useParams();
  const q = useTalent(saveId);
  if (q.isPending) return <Loading />;
  if (q.error)
    return (
      <LoadError
        title={`Could not load ${title}`}
        error={q.error}
        onRetry={() => void q.refetch()}
      />
    );
  return <ScreenPage subtitle={q.data.month}>{body(saveId, q.data)}</ScreenPage>;
}

function ActionError({ error }: { error: Error | null }) {
  return error ? (
    <Alert color="red" data-testid="talent-error">
      {error.message}
    </Alert>
  ) : null;
}

const label = (key: string) => key.charAt(0).toUpperCase() + key.slice(1).replace(/_/g, ' ');

// --- Scouting -------------------------------------------------------------------------------

export function ScoutingScreen() {
  return useScreen('Scouting', (saveId, t) => <ScoutingBody saveId={saveId} t={t} />);
}

function ScoutingBody({ saveId, t }: { saveId: string; t: Talent }) {
  const act = useTalentAction(saveId);
  const [scout, setScout] = useState<string | null>(
    t.scouts[0] ? String(t.scouts[0].person_id) : null,
  );
  const [region, setRegion] = useState<string>(t.regions[0]?.region ?? '');
  const [family, setFamily] = useState<string>('any');
  const columns = useMemo(
    () =>
      scoutHelper.columns([
        scoutHelper.accessor('name', { header: 'Scout', meta: { term: 'talent.scout' } }),
        scoutHelper.accessor((s) => s.region_label ?? '', {
          id: 'talent.assignment',
          header: 'Region',
          cell: (c) => c.getValue() || 'Not assigned',
        }),
        scoutHelper.accessor((s) => s.family ?? '', {
          id: 'talent.family',
          header: 'Looks for',
          cell: (c) => (c.row.original.region ? label(c.getValue() || 'any family') : '—'),
        }),
        scoutHelper.accessor((s) => s.specialism ?? '', {
          id: 'talent.specialism',
          header: 'Reads best',
          cell: (c) => (c.getValue() ? label(c.getValue()) : '—'),
        }),
        scoutHelper.accessor('watching', {
          header: 'Watching',
          meta: { term: 'talent.watching' },
          cell: (c) => `${c.getValue()} of ${c.row.original.watch_limit}`,
        }),
        scoutHelper.accessor('travel_cents', {
          header: 'Travel a month',
          meta: { term: 'talent.travel' },
          cell: (c) => <MoneyCell cents={c.getValue()} form="short" />,
        }),
        scoutHelper.display({
          id: 'end',
          header: '',
          cell: (c) =>
            c.row.original.region ? (
              <Button
                size="compact-xs"
                variant="default"
                data-testid={`scout-end-${c.row.original.person_id}`}
                onClick={() =>
                  act.mutate({ kind: 'end_scout', scout_id: c.row.original.person_id })
                }
              >
                Recall
              </Button>
            ) : null,
        }),
      ]),
    [act],
  );
  const table = useGameTable('talent.scouts', { columns, data: t.scouts });
  const reports = t.prospects.flatMap((p) => p.reports.map((r) => ({ p, r })));
  return (
    <>
      <Panel title="Your scouts" testId="scouts">
        {t.scouts.length === 0 ? (
          <EmptyState title="No talent scouts yet" testId="scouts-empty">
            Hire someone in the talent scout role on{' '}
            <Link to={`/game/${saveId}/recruitment`}>Recruitment</Link>, then assign them here.
          </EmptyState>
        ) : (
          <>
            <DataTable table={table} label="Scouts" rowTestId="scout-row" />
            <div
              style={{ display: 'flex', gap: 8, alignItems: 'end', flexWrap: 'wrap', marginTop: 8 }}
            >
              <Select
                size="xs"
                label="Scout"
                data={t.scouts.map((s) => ({ value: String(s.person_id), label: s.name }))}
                value={scout}
                onChange={setScout}
                data-testid="scout-pick"
                allowDeselect={false}
              />
              <Select
                size="xs"
                label="Region"
                data={t.regions.map((r) => ({ value: r.region, label: r.region_label }))}
                value={region}
                onChange={(v) => setRegion(v ?? region)}
                data-testid="scout-region"
                allowDeselect={false}
              />
              <Select
                size="xs"
                label="Family"
                data={[
                  { value: 'any', label: 'Any family' },
                  ...t.families.map((f) => ({ value: f, label: label(f) })),
                ]}
                value={family}
                onChange={(v) => setFamily(v ?? 'any')}
                data-testid="scout-family"
                allowDeselect={false}
              />
              <Button
                size="compact-sm"
                disabled={scout === null || act.isPending}
                data-testid="scout-assign"
                onClick={() =>
                  act.mutate({
                    kind: 'assign_scout',
                    scout_id: Number(scout),
                    region,
                    family: family === 'any' ? null : family,
                  })
                }
              >
                Assign
              </Button>
            </div>
          </>
        )}
        <ActionError error={act.error} />
      </Panel>
      <Panel title="Reports" testId="reports">
        {reports.length === 0 ? (
          <EmptyState title="No reports yet">
            Set a scout to watch someone on the Shortlist: each month watched writes a report.
          </EmptyState>
        ) : (
          <ul style={{ margin: 0 }}>
            {reports.map(({ p, r }) => (
              <li key={`${r.scout_id}-${p.person_id}`} data-testid="report">
                {r.scout_name} on {p.name}: potential{' '}
                <AttributeRange range={r.potential} label="Potential" />, {r.months} months watched,{' '}
                <Term term="talent.confidence">confidence</Term> {r.confidence}% ·{' '}
                {r.recommendation}
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </>
  );
}

// --- Shortlist ------------------------------------------------------------------------------

export function ShortlistScreen() {
  return useScreen('Shortlist', (saveId, t) => <ShortlistBody saveId={saveId} t={t} />);
}

function ShortlistBody({ saveId, t }: { saveId: string; t: Talent }) {
  const act = useTalentAction(saveId);
  const [selected, setSelected] = useState<number | null>(null);
  const [watcher, setWatcher] = useState<string | null>(null);
  const scouts = t.scouts.filter((s) => s.region);
  const columns = useMemo(
    () =>
      prospectHelper.columns([
        prospectHelper.accessor('name', {
          header: 'Name',
          meta: { term: 'talent.pool' },
          cell: (c) => (
            <button
              type="button"
              className="tst-link"
              data-testid={`prospect-open-${c.row.original.person_id}`}
              onClick={() => setSelected(c.row.original.person_id)}
            >
              {c.getValue()}
            </button>
          ),
        }),
        prospectHelper.accessor('age', { header: 'Age', meta: { term: 'age' } }),
        prospectHelper.accessor((p) => p.role_label ?? '', { id: 'role', header: 'Role' }),
        prospectHelper.accessor((p) => SOURCE[p.source], {
          id: 'talent.source',
          header: 'Found',
          cell: (c) =>
            `${c.getValue()}${c.row.original.employer ? ` (${c.row.original.employer})` : ''}${
              c.row.original.university_name ? ` (${c.row.original.university_name})` : ''
            }`,
        }),
        prospectHelper.accessor('region_label', {
          header: 'Region',
          meta: { term: 'talent.region' },
        }),
        prospectHelper.accessor((p) => p.potential.min + p.potential.max, {
          id: 'talent.potential',
          header: 'Potential',
          cell: (c) => (
            <span data-testid={`prospect-potential-${c.row.original.person_id}`}>
              <AttributeRange range={c.row.original.potential} label="Potential" />
            </span>
          ),
        }),
        prospectHelper.accessor((p) => p.reports.at(-1)?.recommendation ?? '', {
          id: 'talent.recommendation',
          header: 'Latest report',
        }),
        prospectHelper.accessor((p) => (p.shortlisted ? 1 : 0), {
          id: 'talent.shortlist',
          header: 'Shortlist',
          cell: (c) => (
            <Button
              size="compact-xs"
              variant={c.row.original.shortlisted ? 'filled' : 'default'}
              data-testid={`prospect-shortlist-${c.row.original.person_id}`}
              onClick={() =>
                act.mutate({
                  kind: 'shortlist',
                  person_id: c.row.original.person_id,
                  on: !c.row.original.shortlisted,
                })
              }
            >
              {c.row.original.shortlisted ? 'Listed' : 'Add'}
            </Button>
          ),
        }),
      ]),
    [act],
  );
  const table = useGameTable('talent.pool', { columns, data: t.prospects });
  const p = t.prospects.find((x) => x.person_id === selected) ?? null;
  return (
    <>
      <Panel title={`Talent pool (${t.prospects.length} of ${t.pool_cap})`} testId="pool">
        {t.prospects.length === 0 ? (
          <EmptyState title="Nobody found yet" testId="pool-empty">
            Assign a scout on Scouting, or sign a careers partnership on Universities.
          </EmptyState>
        ) : (
          <DataTable table={table} label="Talent pool" rowTestId="prospect-row" />
        )}
        <ActionError error={act.error} />
      </Panel>
      {p && (
        <Panel title={p.name} testId="prospect-detail">
          <p style={{ margin: 0 }}>
            {SOURCE[p.source]} · {p.region_label} · found {p.found}
            {p.candidate ? ' · an open candidate' : ''}
            {p.approached ? ' · approached' : ''}
          </p>
          <CompareTable prospect={p} />
          <div
            style={{ display: 'flex', gap: 8, alignItems: 'end', flexWrap: 'wrap', marginTop: 8 }}
          >
            {p.watcher_id === null || p.watcher_id === undefined ? (
              <>
                <Select
                  size="xs"
                  label="Scout to watch them"
                  data={scouts.map((s) => ({ value: String(s.person_id), label: s.name }))}
                  value={watcher}
                  onChange={setWatcher}
                  data-testid="watch-scout"
                />
                <Button
                  size="compact-sm"
                  disabled={watcher === null}
                  data-testid="watch"
                  onClick={() =>
                    act.mutate({ kind: 'watch', scout_id: Number(watcher), person_id: p.person_id })
                  }
                >
                  Watch
                </Button>
              </>
            ) : (
              <Button
                size="compact-sm"
                variant="default"
                data-testid="stop-watching"
                onClick={() => act.mutate({ kind: 'stop_watching', person_id: p.person_id })}
              >
                Stop watching
              </Button>
            )}
            <Button
              size="compact-sm"
              disabled={p.approached || p.candidate}
              data-testid="approach"
              onClick={() => act.mutate({ kind: 'approach_prospect', person_id: p.person_id })}
            >
              Approach
            </Button>
            <Button
              size="compact-sm"
              variant="default"
              color="red"
              data-testid="dismiss"
              onClick={() => {
                act.mutate({ kind: 'dismiss_prospect', person_id: p.person_id });
                setSelected(null);
              }}
            >
              Dismiss
            </Button>
            {p.candidate && (
              <Link to={`/game/${saveId}/recruitment`}>Make an offer on Recruitment</Link>
            )}
          </div>
        </Panel>
      )}
    </>
  );
}

/** A prospect's ranges beside each scout's report: they may disagree, and a report may be
 * confidently wrong. */
function CompareTable({ prospect: p }: { prospect: Prospect }) {
  const rows = useMemo<CompareRow[]>(
    () => [
      {
        key: 'potential',
        label: 'Potential',
        own: p.potential,
        reports: p.reports.map((r) => r.potential),
      },
      ...p.skills.map((s, i) => ({
        key: s.key,
        label: s.label,
        own: s.range,
        reports: p.reports.map((r) => r.skills[i]?.range ?? null),
      })),
    ],
    [p],
  );
  const columns = useMemo(
    () =>
      compareHelper.columns([
        compareHelper.accessor('label', {
          header: 'Attribute',
          meta: { term: 'talent.attribute' },
        }),
        compareHelper.accessor((r) => r.own.min + r.own.max, {
          id: 'talent.own_range',
          header: 'Your range',
          cell: (c) => (
            <span data-testid={`compare-own-${c.row.original.key}`}>
              <AttributeRange range={c.row.original.own} label={c.row.original.label} />
            </span>
          ),
        }),
        ...p.reports.map((r, i) =>
          compareHelper.accessor((row) => (row.reports[i] ? row.reports[i].min : 0), {
            id: `report-${r.scout_id}`,
            header: `${r.scout_name} (${r.months} months, ${r.confidence}%)`,
            meta: { term: 'talent.report' },
            cell: (c) => {
              const range = c.row.original.reports[i];
              return range ? (
                <span data-testid={`compare-report-${r.scout_id}-${c.row.original.key}`}>
                  <AttributeRange range={range} label={c.row.original.label} />
                </span>
              ) : null;
            },
          }),
        ),
      ]),
    [p.reports],
  );
  const table = useGameTable('talent.compare', { columns, data: rows });
  return <DataTable table={table} label="Ranges and reports" rowTestId="compare-row" />;
}

// --- Universities ---------------------------------------------------------------------------

export function UniversitiesScreen() {
  return useScreen('Universities', (saveId, t) => <UniversitiesBody saveId={saveId} t={t} />);
}

function UniversitiesBody({ saveId, t }: { saveId: string; t: Talent }) {
  const act = useTalentAction(saveId);
  const columns = useMemo(
    () =>
      universityHelper.columns([
        universityHelper.accessor('name', {
          header: 'University',
          meta: { term: 'talent.university' },
        }),
        universityHelper.accessor('region_label', {
          header: 'Region',
          meta: { term: 'talent.region' },
        }),
        universityHelper.accessor('prestige', {
          header: 'Prestige',
          meta: { term: 'talent.prestige' },
          cell: (c) => <NumberCell value={c.getValue()} />,
        }),
        universityHelper.accessor(
          (u) =>
            Object.entries(u.strengths)
              .sort((a, b) => b[1] - a[1])
              .slice(0, 2)
              .map(([k]) => label(k))
              .join(', '),
          { id: 'talent.strengths', header: 'Strongest in' },
        ),
        universityHelper.accessor('class_size', {
          header: 'Class',
          meta: { term: 'talent.class' },
          cell: (c) => <NumberCell value={c.getValue()} />,
        }),
        universityHelper.accessor('goodwill', {
          header: 'Goodwill',
          meta: { term: 'talent.goodwill' },
        }),
        universityHelper.accessor('careers_fee_cents', {
          header: 'Careers',
          meta: { term: 'talent.careers' },
          cell: (c) => {
            const u = c.row.original;
            return (
              <Button
                size="compact-xs"
                variant={u.careers ? 'filled' : 'default'}
                data-testid={`careers-${u.key}`}
                onClick={() =>
                  act.mutate({
                    kind: u.careers ? 'end_partnership' : 'sign_partnership',
                    university: u.key,
                    partnership: 'careers',
                  })
                }
              >
                {u.careers ? 'Signed' : `Sign ${formatMoneyShort(c.getValue())}/yr`}
              </Button>
            );
          },
        }),
        universityHelper.accessor('research_fee_cents', {
          header: 'Research grant',
          meta: { term: 'talent.research_grant' },
          cell: (c) => {
            const u = c.row.original;
            return (
              <Button
                size="compact-xs"
                variant={u.research ? 'filled' : 'default'}
                data-testid={`research-${u.key}`}
                onClick={() =>
                  act.mutate({
                    kind: u.research ? 'end_partnership' : 'sign_partnership',
                    university: u.key,
                    partnership: 'research',
                  })
                }
              >
                {u.research ? 'Granted' : `Grant ${formatMoneyShort(c.getValue())}/yr`}
              </Button>
            );
          },
        }),
      ]),
    [act],
  );
  const table = useGameTable('talent.universities', { columns, data: t.universities });
  const students = t.prospects.filter((p) => p.source === 'student' || p.source === 'graduate');
  const interns = new Set(t.interns.map((i) => i.person_id));
  const placed = new Set(t.places.map((p) => p.person_id));
  return (
    <>
      <Panel title="Employer reputation" testId="reputation">
        <p style={{ margin: 0 }}>
          <Term term="talent.reputation">Reputation</Term> by region:{' '}
          {t.regions.map((r) => `${r.region_label} ${r.word}`).join(' · ')}
        </p>
      </Panel>
      <Panel
        title={`Students and graduates (interns ${t.interns_this_summer} of ${t.intern_cap} this summer)`}
        testId="students"
      >
        {students.length === 0 ? (
          <EmptyState title="No class seen yet" testId="students-empty">
            A careers partnership shows you each April&apos;s graduating class.
          </EmptyState>
        ) : (
          <ul style={{ margin: 0 }}>
            {students.map((s) => (
              <li key={s.person_id} data-testid={`student-${s.person_id}`}>
                {s.name}, {s.university_name ?? 'no university'} ({SOURCE[s.source].toLowerCase()}),
                potential <AttributeRange range={s.potential} label="Potential" />{' '}
                {s.source === 'student' && !interns.has(s.person_id) && (
                  <Button
                    size="compact-xs"
                    variant="default"
                    data-testid={`take-intern-${s.person_id}`}
                    onClick={() => act.mutate({ kind: 'take_intern', person_id: s.person_id })}
                  >
                    Take as intern
                  </Button>
                )}{' '}
                {s.source === 'graduate' && !placed.has(s.person_id) && (
                  <Button
                    size="compact-xs"
                    variant="default"
                    data-testid={`offer-place-${s.person_id}`}
                    onClick={() => act.mutate({ kind: 'offer_place', person_id: s.person_id })}
                  >
                    Offer a graduate place
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
        <ActionError error={act.error} />
      </Panel>
      <Panel title="Interns" testId="interns">
        {t.interns.length === 0 ? (
          <EmptyState title="No interns">
            Take interns in April or May; they work the summer.
          </EmptyState>
        ) : (
          <ul style={{ margin: 0 }}>
            {t.interns.map((i) => (
              <li key={i.person_id} data-testid={`intern-${i.person_id}`}>
                {i.name} ({i.university_name ?? 'no university'}) until {i.until}
                {i.working ? '' : ' (not started)'}{' '}
                {!placed.has(i.person_id) && (
                  <Button
                    size="compact-xs"
                    variant="default"
                    data-testid={`offer-place-${i.person_id}`}
                    onClick={() => act.mutate({ kind: 'offer_place', person_id: i.person_id })}
                  >
                    Offer a graduate place
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Panel>
      <Panel title="Graduate places and the intake" testId="places">
        {t.places.length === 0 && t.graduates.length === 0 ? (
          <EmptyState title="No places offered yet" />
        ) : (
          <ul style={{ margin: 0 }}>
            {t.places.map((p) => (
              <li key={p.person_id} data-testid={`place-${p.person_id}`}>
                {p.name}: {p.status === 'pending' ? 'offered, awaiting an answer' : 'accepted'},
                joins {p.joins}
              </li>
            ))}
            {t.graduates.map((g) => (
              <li key={g.person_id} data-testid={`graduate-${g.person_id}`}>
                <Link to={`/game/${saveId}/people/${g.person_id}`}>{g.name}</Link>, own graduate
                since {g.joined}
              </li>
            ))}
          </ul>
        )}
      </Panel>
      <Panel title="Universities" testId="universities">
        <DataTable table={table} label="Universities" rowTestId="university-row" />
      </Panel>
    </>
  );
}

// --- Training -------------------------------------------------------------------------------

export function TrainingScreen() {
  return useScreen('Training', (saveId, t) => <TrainingBody saveId={saveId} t={t} />);
}

function TrainingBody({ saveId, t }: { saveId: string; t: Talent }) {
  const act = useTalentAction(saveId);
  const free = t.staff.filter((s) => !s.on_course);
  const [person, setPerson] = useState<string | null>(free[0] ? String(free[0].person_id) : null);
  const [family, setFamily] = useState<string>(t.families[0] ?? '');
  const [level, setLevel] = useState<string>(t.course_levels[0]?.key ?? '');
  const [unit, setUnit] = useState<string | null>(t.units[0] ? String(t.units[0].unit_id) : null);
  const [dollars, setDollars] = useState<string | number>(20_000);
  const [region, setRegion] = useState<string>(t.regions[0]?.region ?? '');
  const [size, setSize] = useState<string>(String(t.centre_sizes[0] ?? ''));
  const courseColumns = useMemo(
    () =>
      courseHelper.columns([
        courseHelper.accessor('name', { header: 'Person', meta: { term: 'talent.course' } }),
        courseHelper.accessor('family', {
          header: 'Family',
          meta: { term: 'talent.family' },
          cell: (c) => label(c.getValue()),
        }),
        courseHelper.accessor('level', {
          header: 'Level',
          meta: { term: 'talent.course_level' },
          cell: (c) => label(c.getValue()),
        }),
        courseHelper.accessor('until', { header: 'Until', meta: { term: 'talent.course' } }),
        courseHelper.accessor('cost_cents', {
          header: 'Fee',
          meta: { term: 'talent.course_fee' },
          cell: (c) => <MoneyCell cents={c.getValue()} form="short" />,
        }),
      ]),
    [],
  );
  const budgetColumns = useMemo(
    () =>
      budgetHelper.columns([
        budgetHelper.accessor('unit_name', {
          header: 'Department',
          meta: { term: 'talent.budget' },
        }),
        budgetHelper.accessor('cents_year', {
          header: 'A year',
          meta: { term: 'talent.budget' },
          cell: (c) => <MoneyCell cents={c.getValue()} form="short" />,
        }),
        budgetHelper.accessor('spent_cents', {
          header: 'Spent',
          meta: { term: 'talent.budget' },
          cell: (c) => <MoneyCell cents={c.getValue()} form="short" />,
        }),
        budgetHelper.accessor((b) => b.owner ?? 'You', {
          id: 'talent.budget_owner',
          header: 'Spent by',
        }),
      ]),
    [],
  );
  const courses = useGameTable('talent.courses', { columns: courseColumns, data: t.courses });
  const budgets = useGameTable('talent.budgets', { columns: budgetColumns, data: t.budgets });
  const chosen = t.course_levels.find((l) => l.key === level);
  return (
    <>
      <Panel
        title="Book a course"
        testId="book"
        action={<Explain metric="training_spend" label="training spend" />}
      >
        <div style={{ display: 'flex', gap: 8, alignItems: 'end', flexWrap: 'wrap' }}>
          <Select
            size="xs"
            label="Person"
            searchable
            data={free.map((s) => ({
              value: String(s.person_id),
              label: `${s.name}${s.role_label ? `, ${s.role_label}` : ''}`,
            }))}
            value={person}
            onChange={setPerson}
            data-testid="course-person"
          />
          <Select
            size="xs"
            label="Family"
            data={t.families.map((f) => ({ value: f, label: label(f) }))}
            value={family}
            onChange={(v) => setFamily(v ?? family)}
            data-testid="course-family"
            allowDeselect={false}
          />
          <Select
            size="xs"
            label="Level"
            data={t.course_levels.map((l) => ({ value: l.key, label: label(l.key) }))}
            value={level}
            onChange={(v) => setLevel(v ?? level)}
            data-testid="course-level"
            allowDeselect={false}
          />
          <Button
            size="compact-sm"
            disabled={person === null || act.isPending}
            data-testid="course-book"
            onClick={() =>
              act.mutate({ kind: 'book_course', person_id: Number(person), family, level })
            }
          >
            Book
          </Button>
          {chosen && (
            <span className="tst-muted" style={{ fontSize: 13 }}>
              {chosen.months} months, {formatMoney(chosen.cost_cents)}
            </span>
          )}
        </div>
        <ActionError error={act.error} />
      </Panel>
      <Panel title="On courses" testId="courses">
        <DataTable
          table={courses}
          label="Courses"
          rowTestId="course-row"
          empty="Nobody is on a course."
        />
      </Panel>
      <Panel title="Training budgets" testId="budgets">
        <DataTable
          table={budgets}
          label="Training budgets"
          rowTestId="budget-row"
          empty="No budgets set."
        />
        <div style={{ display: 'flex', gap: 8, alignItems: 'end', flexWrap: 'wrap', marginTop: 8 }}>
          <Select
            size="xs"
            label="Department"
            data={t.units.map((u) => ({ value: String(u.unit_id), label: u.name }))}
            value={unit}
            onChange={setUnit}
            data-testid="budget-unit"
          />
          <NumberInput
            size="xs"
            label="A year ($)"
            min={0}
            step={5_000}
            value={dollars}
            onChange={setDollars}
            data-testid="budget-amount"
          />
          <Button
            size="compact-sm"
            disabled={unit === null}
            data-testid="budget-set"
            onClick={() =>
              act.mutate({
                kind: 'set_training_budget',
                unit_id: Number(unit),
                cents_year: Math.round(Number(dollars) * 100),
              })
            }
          >
            Set budget
          </Button>
        </div>
      </Panel>
      <Panel title="Training centres" testId="centres">
        <p className="tst-muted" style={{ margin: 0, fontSize: 13 }}>
          A <Term term="talent.centre">training centre</Term> lowers every course&apos;s fee and
          raises its effect for the whole group.
        </p>
        {t.centres.length > 0 && (
          <ul style={{ margin: 0 }}>
            {t.centres.map((c) => (
              <li key={c.facility_id}>
                {c.region_label}, {c.places} places, {c.status}
                {c.status === 'building' ? ` until ${c.ready}` : ''}
              </li>
            ))}
          </ul>
        )}
        <div style={{ display: 'flex', gap: 8, alignItems: 'end', flexWrap: 'wrap' }}>
          <Select
            size="xs"
            label="Region"
            data={t.regions.map((r) => ({ value: r.region, label: r.region_label }))}
            value={region}
            onChange={(v) => setRegion(v ?? region)}
            data-testid="centre-region"
            allowDeselect={false}
          />
          <Select
            size="xs"
            label="Size"
            data={t.centre_sizes.map((s) => ({ value: String(s), label: String(s) }))}
            value={size}
            onChange={(v) => setSize(v ?? size)}
            data-testid="centre-size"
            allowDeselect={false}
          />
          <Button
            size="compact-sm"
            variant="default"
            data-testid="centre-build"
            onClick={() =>
              act.mutate({ kind: 'build_training_centre', region, places: Number(size) })
            }
          >
            Order a training centre
          </Button>
        </div>
      </Panel>
    </>
  );
}
