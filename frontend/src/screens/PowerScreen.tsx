// Power (M32, formulas.md 46): energy by region (demand, supply mix, cost, emissions), plants,
// contracts, the grid queue, outages that happened and plant types' published costs; ordering a
// plant and signing a PPA. A plant's page shows its quote, payments and last month. No game
// values are computed here: figures are formatted only.
import { Alert, Button, NumberInput, Select } from '@mantine/core';
import { createColumnHelper } from '@tanstack/react-table';
import { useGameTable } from '../hooks/useGameTable';
import { useMemo, useState, type HTMLAttributes } from 'react';
import { Link, useParams } from 'react-router';
import { MoneyCell, NumberCell } from '../components/Cells';
import { OpenNegotiation } from '../components/NegotiationPanel';
import { DataTable } from '../components/DataTable';
import { Explain } from '../components/Explain';
import { EmptyState, LoadError, Loading, Panel } from '../components/ScreenState';
import { ScalePreviewPanel } from '../components/ScalePreview';
import { ScreenPage } from '../components/ScreenPage';
import { Term } from '../components/Term';
import {
  formatMwh,
  useBuildPowerPlant,
  usePlantQuote,
  usePower,
  usePowerPlant,
  usePpaQuote,
  useSignPpa,
  useTerminatePpa,
  type Power,
  type PowerPlant,
  type PlantType,
  type PowerRegion,
  type Ppa,
} from '../hooks/power';
import { formatCount, formatMoneyShort, formatPercent } from '../lib/format';
import { type GameTableFeatures } from '../lib/table';

const regionHelper = createColumnHelper<GameTableFeatures, PowerRegion>();
const plantHelper = createColumnHelper<GameTableFeatures, PowerPlant>();
const ppaHelper = createColumnHelper<GameTableFeatures, Ppa>();
type QueueRow = Power['queue'][number];
const queueHelper = createColumnHelper<GameTableFeatures, QueueRow>();
const typeHelper = createColumnHelper<GameTableFeatures, PlantType>();

/** A source's part of a region's energy, as a whole percentage (a dash with no demand). */
function mixShare(part: number, whole: number): string {
  return whole > 0 ? formatPercent(part / whole, 0) : '—';
}

/** "4–9": a range of months the API sends as two numbers. */
const months = (lo: number, hi: number) => `${formatCount(lo)}–${formatCount(hi)}`;

export function PowerScreen() {
  const { saveId = '' } = useParams();
  const q = usePower(saveId);
  if (q.isPending) return <Loading />;
  if (q.error)
    return (
      <LoadError title="Could not load power" error={q.error} onRetry={() => void q.refetch()} />
    );
  return <PowerBody saveId={saveId} p={q.data} />;
}

export function PowerBody({ saveId, p }: { saveId: string; p: Power }) {
  const waiting = p.queue.filter((q) => q.connected_turn === null);
  return (
    <ScreenPage
      subtitle={
        <>
          Emissions this year: scope 1 {formatCount(p.scope1_year)} t,{' '}
          <Term term="power.scope2">scope 2</Term> {formatCount(p.scope2_year)} t.{' '}
          {p.unlocked ? 'You can own plants.' : `Owned plants unlock at stage ${p.min_stage}.`}
        </>
      }
      testId="power-page"
    >
      <Panel title="Energy by region" testId="power-regions">
        <RegionTable p={p} />
      </Panel>
      <Panel title="Plants" testId="power-plants">
        <PlantTable saveId={saveId} p={p} />
        {p.unlocked && <BuildPlant saveId={saveId} p={p} />}
      </Panel>
      <Panel title="Power contracts" testId="power-ppas">
        <PpaTable saveId={saveId} p={p} />
        <SignPpa saveId={saveId} p={p} />
      </Panel>
      <Panel title="Grid queue" testId="power-queue">
        {waiting.length === 0 ? (
          <EmptyState title="Nothing is waiting for a grid connection" testId="power-queue-empty">
            A plant built on the grid joins its region&apos;s queue; one behind the meter skips it.
          </EmptyState>
        ) : (
          <QueueTable rows={waiting} />
        )}
      </Panel>
      <Panel title="Outages" testId="power-outages">
        {p.outages.length === 0 ? (
          <EmptyState title="No grid outages in the last two years" testId="power-outages-empty">
            An outage in a region stops what runs on its grid; plants behind the meter keep going.
          </EmptyState>
        ) : (
          <ul data-testid="power-outage-list" style={{ margin: 0 }}>
            {p.outages.map((o) => (
              <li key={`${o.turn}-${o.region}`}>
                {o.turn_label}: the {o.region_label} grid went down
              </li>
            ))}
          </ul>
        )}
        <WafersLost p={p} />
      </Panel>
      <Panel title="Plant types" testId="power-types">
        <TypesTable types={p.plant_types} />
      </Panel>
    </ScreenPage>
  );
}

function QueueTable({ rows }: { rows: QueueRow[] }) {
  const columns = useMemo(
    () =>
      queueHelper.columns([
        queueHelper.accessor('name', { header: 'Project', meta: { term: 'power.project' } }),
        queueHelper.accessor('mw', {
          header: 'MW',
          meta: { term: 'power.mw' },
          cell: (c) => <NumberCell value={c.getValue()} />,
        }),
        queueHelper.accessor('joined_label', {
          header: 'Since',
          meta: { term: 'power.since' },
        }),
        queueHelper.accessor('lo_months', {
          header: 'Typical wait',
          meta: { term: 'power.queue' },
          cell: (c) => `${months(c.getValue(), c.row.original.hi_months)} months`,
        }),
      ]),
    [],
  );
  const table = useGameTable('power.queue-table', {
    columns,
    data: rows,
    getRowId: (q) => String(q.id),
  });
  return (
    <DataTable
      table={table}
      label="Grid queue"
      rowProps={(q) =>
        ({ 'data-testid': `queue-${q.facility_id}` }) as HTMLAttributes<HTMLTableRowElement>
      }
    />
  );
}

function TypesTable({ types }: { types: PlantType[] }) {
  const columns = useMemo(
    () =>
      typeHelper.columns([
        typeHelper.accessor('label', {
          header: 'Type',
          meta: { term: 'power.type' },
          cell: (c) => `${c.getValue()}${c.row.original.available ? '' : ' (not yet)'}`,
        }),
        typeHelper.accessor('capex_kw_usd', {
          header: '$/kW',
          cell: (c) => <NumberCell value={c.getValue()} />,
        }),
        typeHelper.accessor('build_months', {
          header: 'Build',
          meta: { term: 'power.build' },
          cell: (c) => `${c.getValue()} months`,
        }),
        typeHelper.accessor('intensity', {
          header: 'tCO2/MWh',
          meta: { term: 'power.intensity' },
          cell: (c) => <NumberCell value={c.getValue()} digits={2} />,
        }),
        typeHelper.accessor((t) => t.levelised['north_america'] ?? 0, {
          id: 'levelised',
          header: '$/MWh (North America, Europe)',
          meta: { term: 'power.levelised' },
          cell: (c) => (
            <span className="tst-num" style={{ display: 'block', textAlign: 'right' }}>
              {formatCount(c.getValue())}, {formatCount(c.row.original.levelised['europe'] ?? 0)}
            </span>
          ),
        }),
      ]),
    [],
  );
  const table = useGameTable('power.types-table', {
    columns,
    data: types,
    getRowId: (t) => t.key,
  });
  return <DataTable table={table} label="Plant types" rowTestId="power-type-row" />;
}

function WafersLost({ p }: { p: Power }) {
  const lost = p.history.filter((h) => h.wafers_lost > 0);
  if (lost.length === 0) return null;
  return (
    <ul data-testid="power-wafers-lost" style={{ margin: '8px 0 0' }}>
      {lost.map((h) => (
        <li key={`${h.turn}-${h.region}`}>
          {h.turn_label}: {formatCount(h.wafers_lost)} wafer starts lost to the outage
        </li>
      ))}
    </ul>
  );
}

function RegionTable({ p }: { p: Power }) {
  const columns = useMemo(
    () =>
      regionHelper.columns([
        regionHelper.accessor('label', { header: 'Region' }),
        regionHelper.accessor('grid_usd_mwh', {
          header: 'Grid $/MWh',
          meta: { term: 'power.grid_price' },
          cell: (c) => <NumberCell value={c.getValue()} digits={1} />,
        }),
        regionHelper.accessor('carbon_usd_t', {
          header: 'Carbon $/t',
          meta: { term: 'power.carbon_price' },
          cell: (c) => <NumberCell value={c.getValue()} />,
        }),
        regionHelper.accessor((r) => `${months(r.queue_lo_months, r.queue_hi_months)} mo`, {
          id: 'queue',
          header: 'Queue',
          meta: { term: 'power.queue' },
        }),
        regionHelper.accessor('outages_a_year', {
          header: 'Outages',
          meta: { term: 'power.outages' },
          cell: (c) => `${formatCount(c.getValue(), 1)} a year`,
        }),
        regionHelper.accessor('demand_mwh', {
          header: 'Energy',
          cell: (c) => (c.getValue() > 0 ? formatMwh(c.getValue()) : '—'),
        }),
        regionHelper.accessor(
          (r) =>
            r.demand_mwh > 0
              ? `own ${mixShare(r.plant_mwh, r.demand_mwh)}, PPA ${mixShare(r.ppa_mwh, r.demand_mwh)}, grid ${mixShare(r.grid_mwh, r.demand_mwh)}`
              : '—',
          { id: 'mix', header: 'Supply' },
        ),
        regionHelper.accessor('net_cents', {
          header: 'Cost',
          cell: (c) => {
            const r = c.row.original;
            if (r.demand_mwh <= 0) return '—';
            return (
              <span data-testid={`power-cost-${r.region}`}>
                {formatMoneyShort(r.net_cents)} (grid {formatMoneyShort(r.grid_cents)}){' '}
                <Explain metric="energy_cost" entity={r.region} label="energy cost" />
              </span>
            );
          },
        }),
        regionHelper.accessor((r) => r.scope1_tonnes + r.scope2_tonnes, {
          id: 'emissions',
          header: 'tCO2',
          meta: { term: 'power.scope2' },
          cell: (c) => <NumberCell value={c.getValue() > 0 ? c.getValue() : null} />,
        }),
      ]),
    [],
  );
  const table = useGameTable('power.region-table', {
    columns,
    data: p.regions,
    getRowId: (r) => r.region,
  });
  return <DataTable table={table} label="Energy by region" rowTestId="power-region-row" />;
}

function PlantTable({ saveId, p }: { saveId: string; p: Power }) {
  const columns = useMemo(
    () =>
      plantHelper.columns([
        plantHelper.accessor('name', {
          header: 'Plant',
          cell: (c) => (
            <Link to={`/game/${saveId}/power/plants/${c.row.original.facility_id}`}>
              {c.getValue()}
            </Link>
          ),
        }),
        plantHelper.accessor((x) => x.site_name ?? 'grid', {
          id: 'site',
          header: 'Supplies',
          meta: { term: 'power.behind_the_meter' },
        }),
        plantHelper.accessor('status', { header: 'Status' }),
        plantHelper.accessor((x) => x.expected_label, {
          id: 'expected',
          header: 'Generating',
        }),
        plantHelper.accessor('paid_cents', {
          header: 'Capex',
          cell: (c) =>
            `${formatMoneyShort(c.getValue())} paid of ${formatMoneyShort(c.row.original.estimate_cents)} quoted`,
        }),
        plantHelper.accessor('levelised_usd_mwh', {
          header: '$/MWh',
          meta: { term: 'power.levelised' },
          cell: (c) => (
            <span>
              {formatCount(c.getValue(), 1)}{' '}
              <Explain
                metric="plant_levelised"
                entity={c.row.original.facility_id}
                label="levelised cost"
              />
            </span>
          ),
        }),
      ]),
    [saveId],
  );
  const table = useGameTable('power.plant-table', {
    columns,
    data: p.plants,
    getRowId: (x) => String(x.facility_id),
  });
  if (p.plants.length === 0)
    return (
      <EmptyState title="No plants yet" testId="power-plants-empty">
        {p.unlocked
          ? 'Order a plant below: behind the meter of a fab or data centre, or on the grid.'
          : `Owned plants unlock at stage ${p.min_stage}; until then, sign a power contract.`}
      </EmptyState>
    );
  return <DataTable table={table} label="Plants" rowTestId="power-plant-row" />;
}

function BuildPlant({ saveId, p }: { saveId: string; p: Power }) {
  const build = useBuildPowerPlant(saveId);
  const types = p.plant_types.filter((t) => t.available);
  const [kind, setKind] = useState(types[0]?.key ?? 'gas');
  const [mw, setMw] = useState<number>(p.sizes_mw[1] ?? p.sizes_mw[0] ?? 100);
  const [region, setRegion] = useState('north_america');
  const [site, setSite] = useState<string>('grid');
  const sites = p.sites.filter((s) => s.region === region);
  const siteId = site === 'grid' ? null : Number(site);
  const quote = usePlantQuote(saveId, kind, mw, region, siteId);
  const q = quote.data;
  return (
    <div data-testid="build-plant-panel" style={{ marginTop: 12 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
        <Select
          aria-label="Plant type"
          data-testid="plant-type"
          size="xs"
          data={types.map((t) => ({ value: t.key, label: t.label }))}
          value={kind}
          onChange={(v) => v && setKind(v)}
          allowDeselect={false}
        />
        <Select
          aria-label="Size"
          data-testid="plant-size"
          size="xs"
          data={p.sizes_mw.map((s) => ({ value: String(s), label: `${s} MW` }))}
          value={String(mw)}
          onChange={(v) => v && setMw(Number(v))}
          allowDeselect={false}
        />
        <Select
          aria-label="Region"
          data-testid="plant-region"
          size="xs"
          data={p.regions.map((r) => ({ value: r.region, label: r.label }))}
          value={region}
          onChange={(v) => {
            if (v) {
              setRegion(v);
              setSite('grid');
            }
          }}
          allowDeselect={false}
        />
        <Select
          aria-label="Site"
          data-testid="plant-site"
          size="xs"
          data={[
            { value: 'grid', label: 'On the grid' },
            ...sites.map((s) => ({
              value: String(s.facility_id),
              label: `Behind the meter: ${s.name} (${formatCount(s.mw)} MW)`,
            })),
          ]}
          value={site}
          onChange={(v) => v && setSite(v)}
          allowDeselect={false}
        />
        <Button
          size="xs"
          data-testid="build-plant"
          disabled={build.isPending || !q?.allowed}
          title={q && !q.allowed ? (q.reason ?? undefined) : undefined}
          onClick={() => build.mutate({ plant_type: kind, mw, region, site_id: siteId })}
        >
          Build
        </Button>
      </div>
      {q && (
        <div data-testid="plant-quote" style={{ fontSize: 13, marginTop: 6 }}>
          {formatMoneyShort(q.capex_cents)} over {q.build_months} months; about{' '}
          {formatMwh(q.mwh_year)} a year (<Term term="power.capacity_factor">capacity factor</Term>{' '}
          {formatPercent(q.capacity_factor, 0)});{' '}
          <Term term="power.levelised">${formatCount(q.levelised_usd_mwh, 1)} a MWh</Term>;{' '}
          {q.behind_meter
            ? 'behind the meter: no queue'
            : `grid queue ${months(q.queue_lo_months ?? 0, q.queue_hi_months ?? 0)} months`}
          {!q.allowed && q.reason && <Alert color="warn">{q.reason}</Alert>}
        </div>
      )}
      <ScalePreviewPanel
        saveId={saveId}
        order={{ kind: 'power_plant', what: kind, size: mw, region, on_site: siteId !== null }}
      />
      {build.error && <Alert color="red">{String(build.error.message ?? build.error)}</Alert>}
    </div>
  );
}

function PpaTable({ saveId, p }: { saveId: string; p: Power }) {
  const terminate = useTerminatePpa(saveId);
  const columns = useMemo(
    () =>
      ppaHelper.columns([
        ppaHelper.accessor('producer_name', { header: 'Generator' }),
        ppaHelper.accessor('region_label', { header: 'Region' }),
        ppaHelper.accessor('mwh_month', {
          header: 'MWh a month',
          cell: (c) => <NumberCell value={c.getValue()} />,
        }),
        ppaHelper.accessor('price_usd_mwh', {
          header: '$/MWh',
          meta: { term: 'power.ppa' },
          cell: (c) => <NumberCell value={c.getValue()} digits={1} />,
        }),
        ppaHelper.accessor((x) => `${x.start_label}–${x.end_label}`, {
          id: 'term',
          header: 'Term',
        }),
        ppaHelper.accessor('status', { header: 'Status' }),
        ppaHelper.accessor('paid_cents', {
          header: 'Last month',
          cell: (c) => <MoneyCell cents={c.getValue()} />,
        }),
        ppaHelper.display({
          id: 'act',
          header: '',
          cell: (c) =>
            c.row.original.status === 'active' ? (
              <Button
                size="xs"
                variant="subtle"
                data-testid={`terminate-ppa-${c.row.original.id}`}
                onClick={() => terminate.mutate(c.row.original.id)}
              >
                Terminate
              </Button>
            ) : null,
        }),
      ]),
    [terminate],
  );
  const table = useGameTable('power.ppa-table', {
    columns,
    data: p.ppas,
    getRowId: (x) => String(x.id),
  });
  if (p.ppas.length === 0)
    return (
      <EmptyState title="No power contracts yet" testId="power-ppas-empty">
        Sign a power purchase agreement below to fix a price for a region&apos;s energy.
      </EmptyState>
    );
  return <DataTable table={table} label="Power contracts" rowTestId="power-ppa-row" />;
}

function SignPpa({ saveId, p }: { saveId: string; p: Power }) {
  const sign = useSignPpa(saveId);
  const [region, setRegion] = useState('north_america');
  const sellers = p.sellers.filter((s) => s.region === region);
  const [producer, setProducer] = useState(sellers[0]?.key ?? '');
  const [mwh, setMwh] = useState<number>(1000);
  const [years, setYears] = useState<number>(10);
  const chosen = sellers.some((s) => s.key === producer) ? producer : (sellers[0]?.key ?? '');
  const quote = usePpaQuote(saveId, region, chosen, mwh, years);
  const q = quote.data;
  return (
    <div data-testid="sign-ppa-panel" style={{ marginTop: 12 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
        <Select
          aria-label="Region"
          data-testid="ppa-region"
          size="xs"
          data={p.regions.map((r) => ({ value: r.region, label: r.label }))}
          value={region}
          onChange={(v) => v && setRegion(v)}
          allowDeselect={false}
        />
        <Select
          aria-label="Generator"
          data-testid="ppa-producer"
          size="xs"
          data={sellers.map((s) => ({ value: s.key, label: s.name }))}
          value={chosen}
          onChange={(v) => v && setProducer(v)}
          allowDeselect={false}
        />
        <NumberInput
          aria-label="MWh a month"
          data-testid="ppa-mwh"
          size="xs"
          min={1}
          step={1000}
          value={mwh}
          onChange={(v) => setMwh(Number(v) || 0)}
          w={130}
        />
        <Select
          aria-label="Years"
          data-testid="ppa-years"
          size="xs"
          data={p.ppa_years.map((y) => ({ value: String(y), label: `${y} years` }))}
          value={String(years)}
          onChange={(v) => v && setYears(Number(v))}
          allowDeselect={false}
        />
        <Button
          size="xs"
          data-testid="sign-ppa"
          disabled={sign.isPending || !chosen || mwh <= 0}
          onClick={() => sign.mutate({ region, producer: chosen, mwh_month: mwh, years })}
        >
          Sign
        </Button>
        {chosen && mwh > 0 && (
          <OpenNegotiation
            saveId={saveId}
            kind="ppa"
            params={{ region, producer: chosen, mwh_month: mwh, years }}
          />
        )}
      </div>
      {q && (
        <div data-testid="ppa-quote" style={{ fontSize: 13, marginTop: 6 }}>
          <Term term="power.ppa">${formatCount(q.price_usd_mwh, 1)} a MWh</Term> against a forward
          of ${formatCount(q.forward_usd_mwh, 1)}: {formatMoneyShort(q.monthly_cents)} a month,{' '}
          {q.start_label} to {q.end_label}; at least {formatMoneyShort(q.minimum_cents)} a month (
          {formatPercent(p.take_or_pay, 0)}
          take-or-pay).
        </div>
      )}
      {sign.error && <Alert color="red">{String(sign.error.message ?? sign.error)}</Alert>}
    </div>
  );
}

export function PowerPlantScreen() {
  const { saveId = '', facilityId = '0' } = useParams();
  const q = usePowerPlant(saveId, Number(facilityId));
  if (q.isPending) return <Loading />;
  if (q.error)
    return (
      <LoadError
        title="Could not load the plant"
        error={q.error}
        onRetry={() => void q.refetch()}
      />
    );
  const x = q.data;
  const m = x.month;
  return (
    <ScreenPage title={x.name} testId="power-plant-page">
      <Panel title="Plant" testId="plant-page">
        <div className="tst-row">
          <span>Status</span>
          <span data-testid="plant-status">{x.status}</span>
        </div>
        <div className="tst-row">
          <span>Supplies</span>
          <span>{x.site_name ? `behind the meter of ${x.site_name}` : 'the grid'}</span>
        </div>
        <div className="tst-row">
          <span>Capex</span>
          <span>
            {formatMoneyShort(x.paid_cents)} paid of {formatMoneyShort(x.estimate_cents)} quoted
          </span>
        </div>
        <div className="tst-row">
          <span>Generating</span>
          <span>{x.expected_label}</span>
        </div>
        {x.queue_lo_months !== null && x.queue_hi_months !== null && (
          <div className="tst-row">
            <span>
              <Term term="power.queue">Grid queue</Term>
            </span>
            <span>
              {x.queued_months ?? 0} months so far; typically{' '}
              {months(x.queue_lo_months, x.queue_hi_months)}
            </span>
          </div>
        )}
        <div className="tst-row">
          <span>
            <Term term="power.capacity_factor">Capacity factor</Term>
          </span>
          <span>
            {formatPercent(x.capacity_factor, 0)} ({formatMwh(x.mwh_year)} a year)
          </span>
        </div>
        <div className="tst-row">
          <span>
            <Term term="power.levelised">Levelised cost</Term>
          </span>
          <span>
            ${formatCount(x.levelised_usd_mwh, 1)} a MWh{' '}
            <Explain metric="plant_levelised" entity={x.facility_id} label="levelised cost" />
          </span>
        </div>
        {x.outage_until !== null && (
          <Alert color="warn">In a forced outage until {x.outage_label}.</Alert>
        )}
      </Panel>
      {m && (
        <Panel title={`Last month (${m.turn_label})`} testId="plant-month">
          <div className="tst-row">
            <span>Generated</span>
            <span>
              {formatMwh(m.output_mwh)}: used {formatMwh(m.used_mwh)}, sold{' '}
              {formatMwh(m.exported_mwh)}, curtailed {formatMwh(m.curtailed_mwh)}
            </span>
          </div>
          <div className="tst-row">
            <span>Costs</span>
            <span>
              fuel {formatMoneyShort(m.fuel_cents)}, operations {formatMoneyShort(m.om_cents)},
              carbon {formatMoneyShort(m.carbon_cents)}, grid charges{' '}
              {formatMoneyShort(m.grid_charge_cents)}
            </span>
          </div>
          <div className="tst-row">
            <span>Grid energy it replaced</span>
            <span>{formatMoneyShort(m.displaced_cents)}</span>
          </div>
          <div className="tst-row">
            <span>Emissions</span>
            <span>{formatCount(m.tonnes)} t CO2</span>
          </div>
        </Panel>
      )}
    </ScreenPage>
  );
}
