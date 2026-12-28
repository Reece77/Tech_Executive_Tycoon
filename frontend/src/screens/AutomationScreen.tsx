import { Alert, Button, Modal, NumberInput, Select, Switch } from '@mantine/core';
import { createColumnHelper } from '@tanstack/react-table';
import { useGameTable } from '../hooks/useGameTable';
import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router';
import { DataTable } from '../components/DataTable';
import { LoadError, Loading, Panel } from '../components/ScreenState';
import { MoneyCell } from '../components/Cells';
import { MoraleBar } from '../components/MoraleBar';
import { ScreenPage } from '../components/ScreenPage';
import {
  useAcceptDeputies,
  useAreaSettings,
  useAutomateEverything,
  useAutomatePlan,
  useAutomation,
  useDigest,
  useSetDeputy,
  useSetAreaOwner,
  useHeadcountTarget,
  useTakeBackArea,
  type Area,
  type AutomatePlan as Plan,
  type Automation,
} from '../hooks/automation';
import { formatMoneyWhole } from '../lib/format';
import { type GameTableFeatures } from '../lib/table';

const helper = createColumnHelper<GameTableFeatures, Area>();
const CENTS = 100;
// M27b (formulas.md 40.7): what each guardrail means, for the settings dialog.
const RAIL_LABELS: Record<string, string> = {
  cover_low_weeks: 'Lowest cover (weeks of demand)',
  cover_high_weeks: 'Highest cover (weeks of demand)',
  order_weeks: 'An order brings cover to (weeks)',
  contract_months: 'An order runs (months)',
  cover_low: 'Lowest 12-month input cover (share)',
  cover_high: 'Highest 12-month input cover (share)',
  min_grade: 'Give up below (x the median grade)',
  projects: 'Live projects a front',
  safety: 'Mine safety (0 low, 1 normal, 2 high)',
  contract_share: 'Share of a mine contracted when the group needs none',
  margin: 'Foundry price at least (share over cost a start)',
  contracted_share: 'Most of a fab under contract (share)',
};

/** Automation (M27a, formulas.md 40.8): who runs each area, under what limit, and what they did. */
export function AutomationScreen() {
  const { saveId = '' } = useParams();
  const [companyId, setCompanyId] = useState<number | null>(null);
  const auto = useAutomation(saveId, companyId);
  if (auto.isPending) return <Loading />;
  if (auto.error)
    return (
      <LoadError
        title="Could not load automation"
        error={auto.error}
        onRetry={() => void auto.refetch()}
      />
    );
  return <Body saveId={saveId} a={auto.data} onCompany={setCompanyId} />;
}

function Body({
  saveId,
  a,
  onCompany,
}: {
  saveId: string;
  a: Automation;
  onCompany: (id: number | null) => void;
}) {
  const [confirming, setConfirming] = useState(false);
  const [editing, setEditing] = useState<Area | null>(null);
  const company = a.subsidiary ? a.company_id : null;
  const setOwner = useSetAreaOwner(saveId);
  const takeBack = useTakeBackArea(saveId, company);
  const setDeputy = useSetDeputy(saveId);
  const accept = useAcceptDeputies(saveId);
  const error = setOwner.error ?? takeBack.error ?? setDeputy.error ?? accept.error;
  const proposed = a.deputies_proposed ?? 0;
  const open = a.areas.filter((x) => x.status === 'manage').length;
  const companies = a.companies ?? [];
  return (
    <ScreenPage
      subtitle={
        <>
          {a.company_name} · default limit {formatMoneyWhole(a.default_limit_cents)} a decision ·
          one-offs always come to you
          {a.stop_for_approvals ? ' and stop a holiday' : ''}
        </>
      }
      actions={
        <>
          {companies.length > 1 && (
            <Select
              size="xs"
              aria-label="Company"
              data-testid="automation-company"
              data={companies.map((c) => ({
                value: String(c.company_id),
                label: c.subsidiary ? `${c.name} (subsidiary)` : c.name,
              }))}
              value={String(a.company_id)}
              allowDeselect={false}
              onChange={(v) => {
                if (!v) return;
                const chosen = companies.find((c) => String(c.company_id) === v);
                onCompany(chosen && chosen.subsidiary ? chosen.company_id : null);
              }}
              comboboxProps={{ withinPortal: true }}
            />
          )}
          {proposed > 0 && (
            <Button
              variant="default"
              loading={accept.isPending}
              onClick={() => accept.mutate()}
              data-testid="accept-deputies"
            >
              Agree to{' '}
              {proposed === 1 ? 'the proposed deputy' : `all ${proposed} proposed deputies`}
            </Button>
          )}
          <Button
            disabled={open === 0}
            onClick={() => setConfirming(true)}
            data-testid="automate-all"
          >
            Automate everything
          </Button>
        </>
      }
    >
      {error && (
        <Alert color="warn" data-testid="automation-error">
          {error.message}
        </Alert>
      )}
      <Panel title="Areas" testId="automation-panel">
        <AreasTable
          areas={a.areas}
          busy={setOwner.isPending || takeBack.isPending || setDeputy.isPending}
          onDeputy={(area, personId) =>
            setDeputy.mutate({ area, person_id: personId, company_id: company })
          }
          onOwner={(area, personId) =>
            setOwner.mutate({ area, person_id: personId, company_id: company })
          }
          onTakeBack={(area) => takeBack.mutate(area)}
          onEdit={setEditing}
        />
        <p className="tst-muted" style={{ fontSize: 12 }}>
          An owner acts under their money limit; at or above it, and for every one-off (buying,
          selling, rounds, loans, facilities, sunsets, big layoffs, appointments), they propose and
          you decide. Each person has a month&apos;s energy: areas past it get no time. Fit comes
          from what you know of them. A deputy takes the area over, on the same terms, the month its
          owner leaves; without one the area waits for you.
          {a.subsidiary
            ? ' Inside a subsidiary its CEO comes first, its mandate is the guardrail, and the decisions are in its own books.'
            : ''}
        </p>
      </Panel>
      <HeadcountPanel saveId={saveId} a={a} company={company} />
      <DigestPanel saveId={saveId} />
      {confirming && (
        <ConfirmAll saveId={saveId} company={company} onClose={() => setConfirming(false)} />
      )}
      {editing && (
        <EditArea
          saveId={saveId}
          area={editing}
          company={company}
          onClose={() => setEditing(null)}
        />
      )}
    </ScreenPage>
  );
}

function AreasTable({
  areas,
  busy,
  onOwner,
  onDeputy,
  onTakeBack,
  onEdit,
}: {
  areas: Area[];
  busy: boolean;
  onOwner: (area: string, personId: number) => void;
  onDeputy: (area: string, personId: number | null) => void;
  onTakeBack: (area: string) => void;
  onEdit: (a: Area) => void;
}) {
  const columns = useMemo(
    () =>
      helper.columns([
        helper.accessor('label', { header: 'Area', meta: { term: 'automation.area' } }),
        helper.display({
          id: 'owner',
          header: 'Owner',
          meta: { term: 'automation.owner' },
          cell: ({ row }) => {
            const x = row.original;
            if (x.status === 'cant') return <span className="tst-muted">—</span>;
            const data = x.candidates.map((c) => ({
              value: String(c.person_id),
              label: `${c.name}${c.role ? ` (${c.role})` : ''}: ${c.fit}`,
            }));
            return (
              <Select
                size="xs"
                aria-label={`Owner of ${x.label}`}
                data-testid={`owner-${x.area}`}
                placeholder="Manage myself"
                data={data}
                value={x.owner ? String(x.owner.person_id) : null}
                disabled={busy}
                allowDeselect={false}
                onChange={(v) => v && onOwner(x.area, Number(v))}
                comboboxProps={{ withinPortal: true }}
              />
            );
          },
        }),
        helper.display({
          id: 'status',
          header: 'Status',
          meta: { term: 'automation.status' },
          cell: ({ row }) => {
            const x = row.original;
            if (x.vacant)
              return (
                <span data-testid={`vacant-${x.area}`} style={{ color: 'var(--tst-warn)' }}>
                  No owner: {x.vacant}
                  {x.reason ? `. To fill it, ${x.reason}` : ''}
                </span>
              );
            if (x.status === 'cant')
              return (
                <span data-testid={`cant-${x.area}`} style={{ color: 'var(--tst-warn)' }}>
                  Can&apos;t automate yet: {x.reason}
                </span>
              );
            if (x.status === 'manage') return 'Manage myself';
            const notes = [
              x.owner ? x.owner.fit : '',
              x.no_time ? 'no time last month' : '',
              x.over_budget ? 'over budget last month' : '',
              x.stalled ? `at a standstill: ${x.stalled}` : '',
            ].filter(Boolean);
            return `Automated${notes.length ? ` (${notes.join(', ')})` : ''}`;
          },
        }),
        helper.display({
          id: 'deputy',
          header: 'Deputy',
          meta: { term: 'automation.deputy' },
          cell: ({ row }) => <DeputyCell area={row.original} busy={busy} onDeputy={onDeputy} />,
        }),
        helper.accessor('owner_morale', {
          header: 'Morale',
          meta: { term: 'automation.morale' },
          cell: ({ row }) => <OwnerMorale area={row.original} />,
        }),
        helper.accessor('limit_cents', {
          header: 'Limit',
          meta: { term: 'automation.limit' },
          cell: ({ getValue }) => {
            const v = getValue();
            return (
              <span className="tst-num">
                {v === null || v === undefined ? '—' : formatMoneyWhole(v)}
              </span>
            );
          },
        }),
        helper.accessor('priority', {
          header: 'Priority',
          meta: { term: 'automation.priority' },
          cell: ({ getValue }) => <span className="tst-num">{getValue() ?? '—'}</span>,
        }),
        helper.accessor('decisions', {
          header: 'Decisions',
          meta: { term: 'automation.decisions' },
          cell: ({ row }) => (
            <span className="tst-num">
              {row.original.decisions}
              {row.original.mistakes ? ` (${row.original.mistakes} missteps)` : ''}
            </span>
          ),
        }),
        helper.accessor('proposals_waiting', {
          header: 'Waiting',
          meta: { term: 'automation.waiting' },
          cell: ({ getValue }) => <span className="tst-num">{getValue()}</span>,
        }),
        helper.accessor('energy', {
          header: 'Energy',
          meta: { term: 'automation.energy' },
          cell: ({ row }) => (
            <span className="tst-num">
              {row.original.energy}
              {row.original.owner ? ` (${row.original.owner.energy_left} left)` : ''}
            </span>
          ),
        }),
        helper.display({
          id: 'actions',
          header: '',
          cell: ({ row }) =>
            row.original.status === 'automated' ? (
              <span style={{ display: 'flex', gap: 4 }}>
                <Button size="xs" variant="subtle" onClick={() => onEdit(row.original)}>
                  Settings
                </Button>
                <Button
                  size="xs"
                  variant="subtle"
                  data-testid={`take-back-${row.original.area}`}
                  disabled={busy}
                  onClick={() => onTakeBack(row.original.area)}
                >
                  Take back
                </Button>
              </span>
            ) : row.original.vacant ? (
              <Button
                size="xs"
                variant="subtle"
                data-testid={`switch-off-${row.original.area}`}
                disabled={busy}
                onClick={() => onTakeBack(row.original.area)}
              >
                Switch off
              </Button>
            ) : null,
        }),
      ]),
    [busy, onOwner, onDeputy, onTakeBack, onEdit],
  );
  const table = useGameTable('automation.areas-table', {
    columns,
    data: areas,
    getRowId: (x) => x.area,
  });
  return <DataTable table={table} label="Areas" rowTestId="area-row" />;
}

/** M76 (70.1): the area's deputy, or the owner's proposal waiting for an answer. */
function DeputyCell({
  area,
  busy,
  onDeputy,
}: {
  area: Area;
  busy: boolean;
  onDeputy: (area: string, personId: number | null) => void;
}) {
  if (area.status !== 'automated') return <span className="tst-muted">—</span>;
  const others = area.candidates.filter((c) => c.person_id !== area.owner?.person_id);
  const deputy = area.deputy ?? null;
  if (deputy?.status === 'proposed')
    return (
      <span
        data-testid={`deputy-proposed-${area.area}`}
        style={{ display: 'flex', gap: 4, alignItems: 'center' }}
      >
        <span>
          {deputy.name}? <span className="tst-muted">{deputy.fit}</span>
        </span>
        <Button
          size="xs"
          variant="subtle"
          disabled={busy}
          data-testid={`deputy-agree-${area.area}`}
          onClick={() => onDeputy(area.area, deputy.person_id)}
        >
          Agree
        </Button>
        <Button
          size="xs"
          variant="subtle"
          disabled={busy}
          data-testid={`deputy-decline-${area.area}`}
          onClick={() => onDeputy(area.area, null)}
        >
          Decline
        </Button>
      </span>
    );
  if (others.length === 0) return <span className="tst-muted">Nobody else can</span>;
  return (
    <Select
      size="xs"
      aria-label={`Deputy for ${area.label}`}
      data-testid={`deputy-${area.area}`}
      placeholder="No deputy"
      data={others.map((c) => ({
        value: String(c.person_id),
        label: `${c.name}${c.role ? ` (${c.role})` : ''}: ${c.fit}`,
      }))}
      value={deputy ? String(deputy.person_id) : null}
      disabled={busy}
      clearable
      onChange={(v) => onDeputy(area.area, v ? Number(v) : null)}
      comboboxProps={{ withinPortal: true }}
    />
  );
}

/** M76 (70.4): the owner's morale, as on People, and where it has gone in three months. */
function OwnerMorale({ area }: { area: Area }) {
  if (!area.owner) return <span className="tst-muted">—</span>;
  const change = area.owner_morale_change ?? 0;
  return (
    <span data-testid={`owner-morale-${area.area}`}>
      <MoraleBar morale={area.owner_morale ?? null} width={60} />
      {change !== 0 && (
        <span
          style={{ fontSize: 12, color: change < 0 ? 'var(--tst-warn)' : undefined }}
          className={change < 0 ? undefined : 'tst-muted'}
        >
          {change < 0 ? `down ${-change}` : `up ${change}`} in 3 months
        </span>
      )}
      {area.at_risk && (
        <span style={{ fontSize: 12, color: 'var(--tst-warn)' }}>
          {change !== 0 ? ' · ' : ''}may leave
        </span>
      )}
    </span>
  );
}

function ConfirmAll({
  saveId,
  company,
  onClose,
}: {
  saveId: string;
  company: number | null;
  onClose: () => void;
}) {
  const plan = useAutomatePlan(saveId, true, company);
  const apply = useAutomateEverything(saveId);
  return (
    <Modal opened onClose={onClose} title="Automate everything" size="lg">
      {plan.isPending ? (
        <Loading />
      ) : plan.error ? (
        <LoadError title="Could not plan" error={plan.error} onRetry={() => void plan.refetch()} />
      ) : (
        <>
          <p style={{ marginTop: 0 }}>
            Each area goes to the person with the best fit you can see, seat holders first, never
            more than their month&apos;s energy covers. Limits start at the default.
          </p>
          <PlanTable rows={plan.data.assignments} />
          {plan.data.left_out.length > 0 && (
            <p className="tst-muted" style={{ fontSize: 12 }}>
              Nobody can run yet: {plan.data.left_out.join(', ')}.
            </p>
          )}
          {apply.error && <Alert color="warn">{apply.error.message}</Alert>}
          <Button
            data-testid="automate-confirm"
            disabled={plan.data.assignments.length === 0}
            loading={apply.isPending}
            onClick={() =>
              apply.mutate(
                plan.data.assignments.map((x) => ({
                  area: x.area,
                  person_id: x.person_id,
                  limit_cents: x.limit_cents,
                  company_id: company,
                })),
                { onSuccess: onClose },
              )
            }
          >
            Hand them over
          </Button>
        </>
      )}
    </Modal>
  );
}

function EditArea({
  saveId,
  area,
  company,
  onClose,
}: {
  saveId: string;
  area: Area;
  company: number | null;
  onClose: () => void;
}) {
  const save = useAreaSettings(saveId);
  const [limit, setLimit] = useState<number>((area.limit_cents ?? 0) / CENTS);
  const [priority, setPriority] = useState<number>(area.priority ?? 0);
  const [events, setEvents] = useState(area.answer_events);
  const [bold, setBold] = useState(area.allow_bold);
  const [budget, setBudget] = useState<number>((area.budget_cents ?? 0) / CENTS);
  const [rails, setRails] = useState<Record<string, number>>(
    Object.fromEntries((area.guardrails ?? []).map((g) => [g.key, g.value])),
  );
  return (
    <Modal opened onClose={onClose} title={area.label}>
      <div style={{ display: 'grid', gap: 12 }}>
        <NumberInput
          label="Money limit a decision ($)"
          value={limit}
          min={0}
          thousandSeparator=","
          onChange={(v) => setLimit(Number(v) || 0)}
          data-testid="limit-input"
        />
        <NumberInput
          label="Priority (lower runs first)"
          value={priority}
          min={0}
          onChange={(v) => setPriority(Number(v) || 0)}
        />
        {area.events && (
          <Switch
            label="Let them answer routine events"
            checked={events}
            onChange={(e) => setEvents(e.currentTarget.checked)}
          />
        )}
        {area.area === 'press' && (
          <Switch
            label="Allow bold claims"
            checked={bold}
            onChange={(e) => setBold(e.currentTarget.checked)}
          />
        )}
        {area.budgeted && (
          <NumberInput
            label="Yearly budget ($; 0 keeps it off)"
            value={budget}
            min={0}
            thousandSeparator=","
            onChange={(v) => setBudget(Number(v) || 0)}
            data-testid="budget-input"
          />
        )}
        {(area.guardrails ?? []).map((g) => (
          <NumberInput
            key={g.key}
            label={`${RAIL_LABELS[g.key] ?? g.key} (default ${g.default})`}
            value={rails[g.key] ?? g.value}
            min={0}
            decimalScale={2}
            onChange={(v) => setRails({ ...rails, [g.key]: Number(v) || 0 })}
            data-testid={`rail-${g.key}`}
          />
        ))}
        {save.error && <Alert color="warn">{save.error.message}</Alert>}
        <Button
          loading={save.isPending}
          data-testid="settings-save"
          onClick={() =>
            save.mutate(
              {
                area: area.area,
                limit_cents: Math.round(limit * CENTS),
                priority,
                answer_events: events,
                allow_bold: bold,
                company_id: company,
                budget_cents: area.budgeted ? Math.round(budget * CENTS) : null,
                guardrails: Object.entries(rails).map(([key, value]) => ({ key, value })),
              },
              { onSuccess: onClose },
            )
          }
        >
          Save
        </Button>
      </div>
    </Modal>
  );
}

/** M27b sub-task 9: headcount targets per unit, which the Hiring owner fills. */
function HeadcountPanel({
  saveId,
  a,
  company,
}: {
  saveId: string;
  a: Automation;
  company: number | null;
}) {
  const set = useHeadcountTarget(saveId);
  const [unit, setUnit] = useState<string | null>(null);
  const [role, setRole] = useState<string>('software_engineer');
  const [target, setTarget] = useState<number>(1);
  const units = a.units ?? [];
  const targets = a.headcount_targets ?? [];
  const hiring = a.areas.find((x) => x.area === 'hiring');
  if (units.length === 0 && targets.length === 0) return null;
  return (
    <Panel title="Headcount targets" testId="headcount-panel">
      <p className="tst-muted" style={{ marginTop: 0, fontSize: 12 }}>
        {hiring?.status === 'automated'
          ? `${hiring.owner?.name ?? 'Hiring'} opens plans to keep each unit at its target.`
          : 'Give Hiring to someone and they open plans to keep each unit at its target.'}
      </p>
      {targets.length > 0 && (
        <TargetsTable
          targets={targets}
          onRemove={(t) =>
            set.mutate({ unit_id: t.unit_id, role: t.role, target: 0, company_id: company })
          }
        />
      )}
      {units.length > 0 && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <Select
            size="xs"
            label="Unit"
            data-testid="headcount-unit"
            data={units.map((u) => ({ value: String(u.unit_id), label: u.name }))}
            value={unit}
            onChange={setUnit}
            comboboxProps={{ withinPortal: true }}
          />
          <Select
            size="xs"
            label="Role"
            searchable
            data={(a.roles ?? []).map((r) => ({ value: r.key, label: r.label }))}
            value={role}
            onChange={(v) => v && setRole(v)}
            comboboxProps={{ withinPortal: true }}
          />
          <NumberInput
            size="xs"
            label="Target"
            min={0}
            value={target}
            onChange={(v) => setTarget(Number(v) || 0)}
          />
          <Button
            size="xs"
            disabled={unit === null}
            loading={set.isPending}
            data-testid="headcount-set"
            onClick={() =>
              unit !== null &&
              set.mutate({ unit_id: Number(unit), role, target, company_id: company })
            }
          >
            Set target
          </Button>
        </div>
      )}
      {set.error && <Alert color="warn">{set.error.message}</Alert>}
    </Panel>
  );
}

/** The last month's digest (40.4): what each owner did and what is worth your attention. */
export function DigestPanel({ saveId, compact = false }: { saveId: string; compact?: boolean }) {
  const digest = useDigest(saveId);
  const d = digest.data;
  if (!d) return null;
  const items = d.items ?? [];
  return (
    <Panel title={`Your month: ${d.month}`} testId="digest-panel">
      {(d.unowned ?? []).length > 0 && (
        <div data-testid="digest-unowned" style={{ color: 'var(--tst-warn)', marginBottom: 8 }}>
          {(d.unowned ?? []).map((line) => (
            <div key={line}>{line}</div>
          ))}
        </div>
      )}
      <p style={{ marginTop: 0 }}>{d.opening}</p>
      {d.attention.length > 0 && (
        <>
          <div style={{ fontWeight: 600, fontSize: 13 }}>Worth your attention</div>
          <ul data-testid="digest-attention" style={{ marginTop: 4 }}>
            {d.attention.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </>
      )}
      {!compact &&
        d.areas.map((x) => (
          <div key={x.area} style={{ marginBottom: 8 }} data-testid="digest-area">
            <div style={{ fontWeight: 600, fontSize: 13 }}>
              {x.label}: {x.owner} · {x.did} decision{x.did === 1 ? '' : 's'} ·{' '}
              {formatMoneyWhole(x.committed_cents)} committed
            </div>
            <ul style={{ margin: '2px 0' }}>
              {x.lines.map((l) => (
                <li key={l}>{l}</li>
              ))}
              {x.mistakes.map((l) => (
                <li key={`m-${l}`} style={{ color: 'var(--tst-warn)' }}>
                  Misstep: {l}
                </li>
              ))}
              {x.kpis.map((k) => (
                <li key={k.key} className="tst-muted">
                  {k.text}
                </li>
              ))}
              {x.notes.map((n) => (
                <li key={n} style={{ color: 'var(--tst-warn)' }}>
                  {n}
                </li>
              ))}
            </ul>
          </div>
        ))}
      {(d.leaving ?? []).length > 0 && (
        <p data-testid="digest-leaving">Gave notice this month: {(d.leaving ?? []).join(', ')}.</p>
      )}
      <div style={{ fontSize: 12 }}>
        {d.inbox_item_id !== null && d.inbox_item_id !== undefined && (
          <Link to={`/game/${saveId}/inbox/${d.inbox_item_id}`} data-testid="digest-open">
            Open the digest
          </Link>
        )}
        {items.length > 0 && (
          <span className="tst-muted">
            {' '}
            · {items.length} message{items.length === 1 ? '' : 's'} from your team are filed with it
          </span>
        )}
        {compact && (
          <>
            {' '}
            · <Link to={`/game/${saveId}/automation`}>Automation</Link>
          </>
        )}
      </div>
    </Panel>
  );
}

type Assignment = Plan['assignments'][number];
type Target = NonNullable<Automation['headcount_targets']>[number];
const planHelper = createColumnHelper<GameTableFeatures, Assignment>();
const targetHelper = createColumnHelper<GameTableFeatures, Target>();

/** M66: the plan in Automate everything, a DataTable like every other. */
function PlanTable({ rows }: { rows: Assignment[] }) {
  const columns = useMemo(
    () =>
      planHelper.columns([
        planHelper.accessor('label', { header: 'Area' }),
        planHelper.accessor('name', { header: 'Owner' }),
        planHelper.accessor('fit', { header: 'Fit' }),
        planHelper.accessor('limit_cents', {
          header: 'Limit',
          cell: (c) => <MoneyCell cents={c.getValue()} />,
        }),
      ]),
    [],
  );
  const table = useGameTable('automation.plan', {
    columns,
    data: rows,
    getRowId: (r) => r.area,
  });
  return (
    <div data-testid="plan-table">
      <DataTable table={table} label="Automate everything" rowTestId="plan-row" />
    </div>
  );
}

/** M66: headcount targets per unit as a DataTable. */
function TargetsTable({ targets, onRemove }: { targets: Target[]; onRemove: (t: Target) => void }) {
  const columns = useMemo(
    () =>
      targetHelper.columns([
        targetHelper.accessor('unit_name', { header: 'Unit' }),
        targetHelper.accessor('role_label', { header: 'Role' }),
        targetHelper.accessor('staff', {
          header: 'Staff',
          cell: ({ row }) => (
            <span className="tst-num">
              {row.original.staff} of {row.original.target}
              {row.original.gap > 0 ? ` (${row.original.gap} to plan)` : ''}
            </span>
          ),
        }),
        targetHelper.display({
          id: 'remove',
          header: '',
          cell: ({ row }) => (
            <Button size="xs" variant="subtle" onClick={() => onRemove(row.original)}>
              Remove
            </Button>
          ),
        }),
      ]),
    [onRemove],
  );
  const table = useGameTable('automation.targets', {
    columns,
    data: targets,
    getRowId: (t) => `${t.unit_id}-${t.role}`,
  });
  return <DataTable table={table} label="Headcount targets" rowTestId="headcount-row" />;
}
