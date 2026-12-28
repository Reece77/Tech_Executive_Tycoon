// Telecom (M53, formulas.md 62): subscribers and coverage by region and generation, capacity and
// quality, spectrum holdings, the auctions (bid, results), the networks (towers, radios, fibre,
// subsea cables) with equipment by vendor and bans (rip-and-replace), each region's network
// payback, the operators and your lines' settings. No game values are computed here: figures
// are formatted.
import { Alert, Button, Checkbox, NumberInput, Select, TextInput } from '@mantine/core';
import { createColumnHelper } from '@tanstack/react-table';
import { useGameTable } from '../hooks/useGameTable';
import { useMemo, useState } from 'react';
import { useParams } from 'react-router';
import { DataTable } from '../components/DataTable';
import { Explain } from '../components/Explain';
import { MoneyCell, NumberCell, PercentCell } from '../components/Cells';
import { ScalePreviewPanel } from '../components/ScalePreview';
import { ScreenPage } from '../components/ScreenPage';
import { EmptyState, LoadError, Loading, Panel } from '../components/ScreenState';
import { Term } from '../components/Term';
import {
  useAddRadios,
  useBidSpectrum,
  useBuildCable,
  useBuildFibre,
  useBuildTowers,
  useEndMvno,
  useLeaseCitySpectrum,
  useReplaceRadios,
  useSetTelecomLine,
  useStartMvno,
  useTelecom,
  type Auction,
  type Licence,
  type Operator,
  type Radio,
  type RegionNetwork,
  type Telecom,
  type Vendor,
} from '../hooks/telecom';
import { formatCount, formatMoney, formatMoneyShort, formatPercent } from '../lib/format';
import { type GameTableFeatures } from '../lib/table';

const regionHelper = createColumnHelper<GameTableFeatures, RegionNetwork>();
const radioHelper = createColumnHelper<GameTableFeatures, Radio>();
const licenceHelper = createColumnHelper<GameTableFeatures, Licence>();
const vendorHelper = createColumnHelper<GameTableFeatures, Vendor>();
const operatorHelper = createColumnHelper<GameTableFeatures, Operator>();

/** A generation's label from the API (M71: never rebuilt from its key). */
const generationLabel = (t: Telecom, key: string) =>
  t.generations.find((g) => g.key === key)?.label ?? key;

export function TelecomScreen() {
  const { saveId = '' } = useParams();
  const q = useTelecom(saveId);
  if (q.isPending) return <Loading />;
  if (q.error)
    return (
      <LoadError title="Could not load telecom" error={q.error} onRetry={() => void q.refetch()} />
    );
  return <TelecomBody saveId={saveId} t={q.data} />;
}

function TelecomBody({ saveId, t }: { saveId: string; t: Telecom }) {
  return (
    <ScreenPage
      subtitle={
        <>
          <Term term="telecom.scale">Markets at the game&apos;s scale</Term> · {t.month}
          {t.history ? ' · rivals follow their history to 2025' : ''}
        </>
      }
    >
      <Panel title="Generations" testId="telecom-generations">
        <p style={{ margin: 0 }}>
          {/* M71 (playtest 7 bug 27): separated, so the text never runs "Oct 20014G" */}
          {t.generations.map((g, i) => (
            <span key={g.key} data-testid={`generation-${g.key}`}>
              {i > 0 ? ' · ' : ''}
              <Term term="telecom.generation">{g.label}</Term>:{' '}
              {g.open ? `commercial since ${g.first ?? ''}` : 'not yet commercial'}
            </span>
          ))}
        </p>
      </Panel>
      <Panel title="Subscribers and coverage by region" testId="telecom-regions">
        <RegionTable t={t} />
      </Panel>
      <Panel title="Start small: sell on another operator's network" testId="telecom-mvno">
        <MvnoPanel saveId={saveId} t={t} />
      </Panel>
      <Panel title="Start small: one city" testId="telecom-city">
        <CityPanel saveId={saveId} t={t} />
      </Panel>
      <Panel title="Spectrum auctions" testId="telecom-auctions">
        <Auctions saveId={saveId} t={t} />
      </Panel>
      <Panel title="Spectrum you hold" testId="telecom-licences">
        <LicenceTable t={t} />
      </Panel>
      <Panel title="Networks" testId="telecom-networks">
        <RadioTable saveId={saveId} t={t} />
        <BuildNetwork saveId={saveId} t={t} />
      </Panel>
      <Panel title="Fibre and subsea cables" testId="telecom-fixed">
        <Fixed saveId={saveId} t={t} />
      </Panel>
      <Panel title="Network payback" testId="telecom-payback">
        {t.payback.length === 0 ? (
          <EmptyState title="No network yet" testId="telecom-payback-empty">
            Each region&apos;s payback starts with the first towers you build there.
          </EmptyState>
        ) : (
          <ul style={{ margin: 0 }}>
            {t.payback.map((p) => (
              <li key={p.region} data-testid={`payback-${p.region}`}>
                {p.label}: cumulative cash {formatMoneyShort(p.cash_cents)} on{' '}
                {formatMoneyShort(p.capex_cents)} of capex
                {p.paid_back
                  ? `, paid back in ${p.paid_back}`
                  : p.months_to_payback !== null && p.months_to_payback !== undefined
                    ? `, about ${formatCount(p.months_to_payback)} months to go`
                    : ''}{' '}
                <Explain metric="network_payback" entity={p.region} label="payback" />
              </li>
            ))}
          </ul>
        )}
      </Panel>
      <Panel title="Equipment by vendor" testId="telecom-vendors">
        <VendorTable t={t} />
      </Panel>
      <Panel title="Bans" testId="telecom-bans">
        {t.bans.length === 0 ? (
          <EmptyState title="No vendor bans yet" testId="telecom-bans-empty">
            Governments announce bans on equipment vendors as their history unfolds.
          </EmptyState>
        ) : (
          <ul style={{ margin: 0 }}>
            {t.bans.map((b) => (
              <li key={`${b.label}-${b.area}`} data-testid="ban-row">
                {b.label} ({b.vendor}, {b.area_label}): no new radios from {b.no_new}
                {b.replace_by ? `; replaced by ${b.replace_by}` : '; no removal ordered'}
                {b.scope < 1 ? ` (${formatPercent(b.scope, 0)} of its networks)` : ''}
              </li>
            ))}
          </ul>
        )}
        <p className="tst-muted" style={{ fontSize: 13 }}>
          <Term term="telecom.rip_and_replace">Rip-and-replace</Term>: swap a banned vendor&apos;s
          radios from the Networks table before a ban&apos;s deadline, or its sites go dark.
        </p>
      </Panel>
      <Panel title="Your lines" testId="telecom-lines">
        <Lines saveId={saveId} t={t} />
      </Panel>
      <Panel title="Operators" testId="telecom-operators">
        <OperatorTable t={t} />
      </Panel>
    </ScreenPage>
  );
}

function RegionTable({ t }: { t: Telecom }) {
  const columns = useMemo(
    () =>
      regionHelper.columns([
        regionHelper.accessor('label', { header: 'Region', meta: { term: 'telecom.coverage' } }),
        regionHelper.accessor('mobile_subscribers', {
          header: 'Your mobile',
          meta: { term: 'telecom.arpu' },
          cell: (c) =>
            `${formatCount(c.getValue())} of ${formatCount(c.row.original.mobile_market)}`,
        }),
        regionHelper.accessor('fixed_subscribers', {
          header: 'Your broadband',
          meta: { term: 'telecom.arpu' },
          cell: (c) =>
            `${formatCount(c.getValue())} (${formatCount(c.row.original.homes_passed)} homes passed)`,
        }),
        regionHelper.accessor('coverage', {
          header: 'Coverage',
          meta: { term: 'telecom.coverage' },
          cell: (c) => (
            <span data-testid={`coverage-${c.row.original.region}`}>
              {formatPercent(c.getValue(), 0)}
              {Object.entries(c.row.original.coverage_by_generation)
                .map(([g, v]) => ` · ${generationLabel(t, g)} ${formatPercent(v, 0)}`)
                .join('')}
              {t.mvnos
                .filter((x) => x.host && x.region === c.row.original.region)
                .map((x) => ` · ${formatPercent(x.coverage, 0)} on ${x.host}'s network`)
                .join('')}
            </span>
          ),
        }),
        regionHelper.accessor('sites', {
          header: 'Sites',
          meta: { term: 'telecom.coverage' },
          cell: (c) => <NumberCell value={c.getValue()} />,
        }),
        regionHelper.accessor('quality', {
          header: 'Capacity',
          meta: { term: 'telecom.capacity' },
          cell: (c) =>
            c.row.original.capacity_gb > 0
              ? `${formatPercent(c.getValue(), 0)} of demand met`
              : '—',
        }),
        regionHelper.accessor((r) => r.licensed.mid ?? 0, {
          id: 'spectrum',
          header: 'Spectrum',
          meta: { term: 'telecom.band' },
          cell: (c) =>
            // M71 (playtest 7 bug 26): the MHz your licences hold, not the region's
            // population-weighted share of it (60 MHz in Korea read "2 MHz")
            Object.entries(c.row.original.mhz_held)
              .filter(([, v]) => v > 0)
              .map(([b, v]) => `${b} ${formatCount(v)} MHz held`)
              .join(', ') || 'none',
        }),
        regionHelper.accessor((r) => r.rivals[0]?.name ?? '', {
          id: 'leader',
          header: 'Largest rivals',
          meta: { term: 'telecom.arpu' },
          cell: (c) =>
            c.row.original.rivals.map((r) => `${r.name} ${formatPercent(r.share, 0)}`).join(', ') ||
            '—',
        }),
      ]),
    [t],
  );
  const table = useGameTable('telecom.region-table', {
    columns,
    data: t.regions,
  });
  return <DataTable table={table} label="Regions" rowTestId="telecom-region-row" />;
}

function Auctions({ saveId, t }: { saveId: string; t: Telecom }) {
  if (t.auctions.length === 0) {
    return (
      <EmptyState title="No spectrum auctions" testId="telecom-auctions-empty">
        No auction announced or run in the last three years; regulators announce them a year or more
        ahead.
      </EmptyState>
    );
  }
  return (
    <>
      {t.auctions.map((a) => (
        <AuctionCard key={a.id} saveId={saveId} a={a} />
      ))}
      <p className="tst-muted" style={{ fontSize: 13 }}>
        <Term term="telecom.auction">A clock auction</Term>: register blocks and the most you pay a
        block before its month; rivals&apos; limits are never shown.
      </p>
    </>
  );
}

/** 72.3: a line on a host's network, no spectrum or towers. */
function MvnoPanel({ saveId, t }: { saveId: string; t: Telecom }) {
  const start = useStartMvno(saveId);
  const end = useEndMvno(saveId);
  const [region, setRegion] = useState<string | null>(t.mvnos[0]?.region ?? null);
  const m = t.mvnos.find((x) => x.region === region) ?? t.mvnos[0];
  const [host, setHost] = useState<string | null>(null);
  if (!m)
    return (
      <EmptyState title="Nobody sells access" testId="telecom-mvno-empty">
        An operator with a network must be there to host your line.
      </EmptyState>
    );
  const hostId = m.hosts.find((x) => String(x.company_id) === host) ?? m.hosts[0];
  const yours = t.mvnos.filter((x) => x.host);
  return (
    <>
      {yours.length > 0 && (
        <ul style={{ margin: '0 0 8px' }}>
          {yours.map((x) => (
            <li key={x.region} data-testid={`mvno-${x.region}`}>
              {x.label}: on {x.host}&apos;s network since {x.since}, reaching{' '}
              {formatPercent(x.coverage, 0)} of people at {formatMoney(x.wholesale_cents)} a line a
              month{' '}
              <Button
                size="compact-xs"
                variant="subtle"
                disabled={end.isPending}
                onClick={() => end.mutate(x.region)}
              >
                End
              </Button>
            </li>
          ))}
        </ul>
      )}
      <div style={{ display: 'flex', gap: 6, alignItems: 'end', flexWrap: 'wrap' }}>
        <Select
          allowDeselect={false}
          label="Region"
          size="xs"
          data={t.mvnos.map((x) => ({ value: x.region, label: x.label }))}
          value={m.region}
          onChange={(v) => {
            setRegion(v);
            setHost(null);
          }}
          data-testid="mvno-region"
        />
        <Select
          allowDeselect={false}
          label="Host network"
          size="xs"
          data={m.hosts.map((x) => ({
            value: String(x.company_id),
            label: `${x.name} (${formatCount(x.subscribers)} customers)`,
          }))}
          value={hostId ? String(hostId.company_id) : null}
          onChange={setHost}
          data-testid="mvno-host"
        />
        <Button
          size="compact-sm"
          disabled={!hostId || !m.has_line || m.host !== null || start.isPending}
          data-testid="mvno-start"
          onClick={() => hostId && start.mutate({ region: m.region, hostId: hostId.company_id })}
        >
          Start an <Term term="telecom.mvno">MVNO</Term>
        </Button>
        <span className="tst-muted" style={{ fontSize: 13 }}>
          {formatMoneyShort(m.setup_cents)} to start and {formatMoneyShort(m.monthly_cents)} a
          month; the host charges {formatPercent(m.wholesale_share, 0)} of the usual price
          {m.has_line ? '' : '. You need a mobile line first (make one from Products)'}
        </span>
      </div>
      {hostId && m.host === null && (
        <ScalePreviewPanel
          saveId={saveId}
          order={{ kind: 'mvno', region: m.region, host_id: hostId.company_id }}
          testId="mvno-scale"
        />
      )}
      {(start.error ?? end.error) && (
        <Alert color="red">{String((start.error ?? end.error)?.message)}</Alert>
      )}
    </>
  );
}

/** 72.4: spectrum leased over one city, and the towers that cover it. */
function CityPanel({ saveId, t }: { saveId: string; t: Telecom }) {
  const lease = useLeaseCitySpectrum(saveId);
  const [city, setCity] = useState<string | null>(t.cities[0]?.city ?? null);
  const [band, setBand] = useState<string | null>(null);
  const c = t.cities.find((x) => x.city === city);
  const b = c?.bands.find((x) => x.band === band) ?? c?.bands[0];
  if (!c || !b) return <EmptyState title="No city to build in yet" testId="telecom-city-empty" />;
  return (
    <>
      <div style={{ display: 'flex', gap: 6, alignItems: 'end', flexWrap: 'wrap' }}>
        <Select
          allowDeselect={false}
          searchable
          label="City"
          size="xs"
          data={t.cities.map((x) => ({
            value: x.city,
            label: `${x.label} (${x.region_label})`,
          }))}
          value={city}
          onChange={setCity}
          data-testid="city-pick"
        />
        <Select
          allowDeselect={false}
          label="Band"
          size="xs"
          data={c.bands.map((x) => ({ value: x.band, label: x.band }))}
          value={b.band}
          onChange={setBand}
          data-testid="city-band"
        />
        <Button
          size="compact-sm"
          disabled={b.problem !== null || lease.isPending}
          title={b.problem ?? undefined}
          data-testid="city-lease"
          onClick={() => lease.mutate({ city: c.city, band: b.band })}
        >
          Lease {formatCount(c.mhz)} MHz for {c.years} years ({formatMoneyShort(b.price_cents)})
        </Button>
        <span className="tst-muted" style={{ fontSize: 13 }}>
          {b.problem ??
            `${formatCount(b.sites)} sites in ${c.region_label} cover it: build them under Networks. ${formatCount(c.people)} customers live there`}
        </span>
      </div>
      <ScalePreviewPanel
        saveId={saveId}
        order={{ kind: 'city', city: c.city, band: b.band }}
        testId="city-scale"
      />
      {lease.error && <Alert color="red">{String(lease.error.message)}</Alert>}
    </>
  );
}

function AuctionCard({ saveId, a }: { saveId: string; a: Auction }) {
  const bid = useBidSpectrum(saveId);
  const [blocks, setBlocks] = useState<number | string>(a.my_blocks || 1);
  const [limit, setLimit] = useState<number | string>(
    (a.my_limit_cents || a.suggested_limit_cents) / 100,
  );
  return (
    <div data-testid={`auction-${a.id}`} style={{ marginBottom: 10 }}>
      <strong>{a.label}</strong> · {a.area_label} · {a.band} band, {formatCount(a.mhz)} MHz in{' '}
      {a.blocks} blocks · reserve {formatMoneyShort(a.reserve_cents)} a block · {a.month} ·{' '}
      {a.term_years}-year licences
      {a.obligation > 0 ? (
        <>
          {' '}
          · <Term term="telecom.coverage_obligation">obligation</Term>{' '}
          {formatPercent(a.obligation, 0)} in {a.obligation_years} years
        </>
      ) : null}
      {a.status === 'closed' ? (
        <div data-testid={`auction-result-${a.id}`}>
          Closed after {a.rounds} rounds at {formatMoneyShort(a.price_cents)} a block:{' '}
          {a.awards.map((w) => `${w.yours ? 'you' : w.bidder} ${w.blocks}`).join(', ') || 'unsold'}
        </div>
      ) : a.biddable ? (
        <div style={{ display: 'flex', gap: 6, alignItems: 'end', marginTop: 4 }}>
          <NumberInput
            label="Blocks"
            size="xs"
            min={0}
            max={a.blocks}
            value={blocks}
            onChange={setBlocks}
            data-testid={`bid-blocks-${a.id}`}
          />
          <NumberInput
            label="Limit a block ($)"
            size="xs"
            min={0}
            value={limit}
            onChange={setLimit}
            data-testid={`bid-limit-${a.id}`}
          />
          <Button
            size="compact-sm"
            disabled={bid.isPending}
            data-testid={`bid-submit-${a.id}`}
            onClick={() =>
              bid.mutate({
                auctionId: a.id,
                body: { blocks: Number(blocks), limit_cents: Math.round(Number(limit) * 100) },
              })
            }
          >
            {a.my_blocks ? 'Change bid' : 'Register a bid'}
          </Button>
          {a.my_blocks > 0 && (
            <span data-testid={`bid-registered-${a.id}`}>
              Registered: {a.my_blocks} blocks up to {formatMoneyShort(a.my_limit_cents)}
            </span>
          )}
        </div>
      ) : (
        <div className="tst-muted">Spectrum here is assigned administratively.</div>
      )}
      {a.biddable && a.status !== 'closed' && Number(blocks) > 0 && (
        <ScalePreviewPanel
          saveId={saveId}
          order={{
            kind: 'spectrum',
            auction_id: a.id,
            blocks: Number(blocks),
            limit_cents: Math.round(Number(limit) * 100),
          }}
          testId={`bid-scale-${a.id}`}
        />
      )}
      {bid.error && <Alert color="red">{String(bid.error.message)}</Alert>}
    </div>
  );
}

function LicenceTable({ t }: { t: Telecom }) {
  const columns = useMemo(
    () =>
      licenceHelper.columns([
        licenceHelper.accessor('area_label', {
          header: 'Area',
          meta: { term: 'telecom.spectrum' },
        }),
        licenceHelper.accessor('band', { header: 'Band', meta: { term: 'telecom.band' } }),
        licenceHelper.accessor('mhz', {
          header: 'MHz',
          meta: { term: 'telecom.band' },
          cell: (c) => <NumberCell value={c.getValue()} />,
        }),
        licenceHelper.accessor('book_cents', {
          header: 'Book value',
          meta: { term: 'account.6760_spectrum_amortization' },
          cell: (c) =>
            `${formatMoneyShort(c.getValue())} of ${formatMoneyShort(c.row.original.paid_cents)}`,
        }),
        licenceHelper.accessor('expires', {
          header: 'Term',
          meta: { term: 'telecom.spectrum' },
          cell: (c) => `${c.row.original.since} to ${c.getValue()} (${c.row.original.status})`,
        }),
        licenceHelper.accessor('obligation', {
          header: 'Obligation',
          meta: { term: 'telecom.coverage_obligation' },
          cell: (c) =>
            c.getValue() > 0
              ? `${formatPercent(c.getValue(), 0)} by ${c.row.original.obligation_due ?? ''}${
                  c.row.original.fines ? `, missed ${c.row.original.fines}x` : ''
                }`
              : '—',
        }),
      ]),
    [],
  );
  const table = useGameTable('telecom.licence-table', {
    columns,
    data: t.licences,
  });
  return t.licences.length === 0 ? (
    <EmptyState title="No spectrum yet" testId="telecom-licences-empty">
      A mobile network carries nothing without it: bid in an auction above.
    </EmptyState>
  ) : (
    <DataTable table={table} label="Licences" rowTestId="licence-row" />
  );
}

function RadioTable({ saveId, t }: { saveId: string; t: Telecom }) {
  const replace = useReplaceRadios(saveId);
  const columns = useMemo(
    () =>
      radioHelper.columns([
        radioHelper.accessor('region_label', {
          id: 'region',
          header: 'Region',
          meta: { term: 'telecom.coverage' },
        }),
        radioHelper.accessor('generation', {
          header: 'Radios',
          meta: { term: 'telecom.generation' },
          cell: (c) =>
            `${c.getValue().replace('g', '')}G, ${c.row.original.vendor_label}${
              c.row.original.overlay ? ' (on existing sites)' : ''
            }`,
        }),
        radioHelper.accessor('sites', {
          header: 'Sites',
          meta: { term: 'telecom.coverage' },
          cell: (c) =>
            `${formatCount(c.row.original.live_sites)} live of ${formatCount(c.getValue())} (${c.row.original.status}, ready ${c.row.original.ready})`,
        }),
        radioHelper.accessor('owed', {
          header: 'Bans',
          meta: { term: 'telecom.rip_and_replace' },
          cell: (c) => {
            const r = c.row.original;
            if (r.at_risk === 0) return '—';
            return (
              <span data-testid={`radio-ban-${r.facility_id}`}>
                {formatCount(r.at_risk)} to replace, {formatCount(r.replaced)} done
                {r.dark > 0 ? `, ${formatCount(r.dark)} dark` : ''}{' '}
                <Button
                  size="compact-xs"
                  data-testid={`replace-${r.facility_id}`}
                  disabled={replace.isPending}
                  onClick={() => {
                    const vendor = t.vendors.find(
                      (v) => v.key !== r.vendor && !v.refused_in.includes(r.region),
                    );
                    const sizes = t.sizes.radio ?? [];
                    const want = Math.max(0, r.at_risk - r.replaced);
                    const size = sizes.find((s) => s >= want) ?? sizes[sizes.length - 1];
                    if (vendor && size) {
                      replace.mutate({
                        facilityId: r.facility_id,
                        body: { vendor: vendor.key, sites: Math.min(size, r.sites - r.replaced) },
                      });
                    }
                  }}
                >
                  Rip and replace
                </Button>
              </span>
            );
          },
        }),
        radioHelper.accessor('capex_cents', {
          header: 'Capex',
          meta: { term: 'telecom.coverage' },
          cell: (c) => <MoneyCell cents={c.getValue()} form="short" />,
        }),
      ]),
    [replace, t.vendors, t.sizes],
  );
  const table = useGameTable('telecom.radio-table', {
    columns,
    data: t.radios,
  });
  return (
    <>
      {t.radios.length === 0 ? (
        <EmptyState title="No towers yet" testId="telecom-radios-empty">
          Build towers below in a region where you hold spectrum.
        </EmptyState>
      ) : (
        <DataTable table={table} label="Networks" rowTestId="radio-row" />
      )}
      {replace.error && <Alert color="red">{String(replace.error.message)}</Alert>}
    </>
  );
}

function BuildNetwork({ saveId, t }: { saveId: string; t: Telecom }) {
  const towers = useBuildTowers(saveId);
  const radios = useAddRadios(saveId);
  const regions = t.regions.map((r) => ({ value: r.region, label: r.label }));
  const gens = t.generations.filter((g) => g.open).map((g) => ({ value: g.key, label: g.label }));
  const vendors = [
    ...t.vendors.map((v) => ({ value: v.key, label: v.label })),
    ...(t.has_own_equipment ? [{ value: 'own', label: 'Your own' }] : []),
  ];
  const sizes = (t.sizes.tower ?? []).map((s) => ({ value: String(s), label: formatCount(s) }));
  const [region, setRegion] = useState<string | null>(t.regions[0]?.region ?? null);
  const [gen, setGen] = useState<string | null>(gens[gens.length - 1]?.value ?? null);
  const [vendor, setVendor] = useState<string | null>('ericsson');
  const [size, setSize] = useState<string | null>(sizes[0]?.value ?? null);
  const v = t.vendors.find((x) => x.key === vendor);
  const radio = v && gen ? v.radio_cents[gen] : undefined;
  const ready = Boolean(region && gen && vendor && size);
  const body = {
    region: region ?? '',
    sites: Number(size),
    generation: gen ?? '',
    vendor: vendor ?? '',
  };
  return (
    <>
      <div style={{ display: 'flex', gap: 6, alignItems: 'end', flexWrap: 'wrap', marginTop: 8 }}>
        <Select
          allowDeselect={false}
          label="Region"
          size="xs"
          data={regions}
          value={region}
          onChange={setRegion}
          data-testid="build-region"
        />
        <Select
          allowDeselect={false}
          label="Generation"
          size="xs"
          data={gens}
          value={gen}
          onChange={setGen}
          data-testid="build-generation"
        />
        <Select
          allowDeselect={false}
          label="Vendor"
          size="xs"
          data={vendors}
          value={vendor}
          onChange={setVendor}
          data-testid="build-vendor"
        />
        <Select
          allowDeselect={false}
          label="Sites"
          size="xs"
          data={sizes}
          value={size}
          onChange={setSize}
          data-testid="build-sites"
        />
        <Button
          size="compact-sm"
          disabled={!ready || towers.isPending}
          data-testid="build-towers"
          onClick={() => towers.mutate(body)}
        >
          Build towers
        </Button>
        <Button
          size="compact-sm"
          variant="default"
          disabled={!ready || radios.isPending}
          data-testid="add-radios"
          onClick={() => radios.mutate(body)}
        >
          Add radios to your sites
        </Button>
        <span className="tst-muted" style={{ fontSize: 13 }}>
          A site {formatMoneyShort(t.site_civil_cents)}
          {radio !== undefined ? ` + radios ${formatMoneyShort(radio)}` : ''}
        </span>
        {(towers.error ?? radios.error) && (
          <Alert color="red">{String((towers.error ?? radios.error)?.message)}</Alert>
        )}
      </div>
      {ready && (
        <ScalePreviewPanel
          saveId={saveId}
          order={{
            kind: 'towers',
            region: body.region,
            size: body.sites,
            generation: body.generation,
            vendor: body.vendor,
          }}
          testId="towers-scale"
        />
      )}
    </>
  );
}

function Fixed({ saveId, t }: { saveId: string; t: Telecom }) {
  const fibre = useBuildFibre(saveId);
  const cable = useBuildCable(saveId);
  const regions = t.regions.map((r) => ({ value: r.region, label: r.label }));
  const [region, setRegion] = useState<string | null>(t.regions[0]?.region ?? null);
  const homes = (t.sizes.fibre ?? []).map((s) => ({
    value: String(s),
    label: `${formatCount(s)}k homes`,
  }));
  const [size, setSize] = useState<string | null>(homes[0]?.value ?? null);
  const [name, setName] = useState('Atlantic');
  const [to, setTo] = useState<string | null>(t.regions[1]?.region ?? null);
  const [km, setKm] = useState<number | string>(6600);
  const tbps = (t.sizes.subsea_cable ?? []).map((s) => ({ value: String(s), label: `${s} Tbps` }));
  const [cap, setCap] = useState<string | null>(tbps[0]?.value ?? null);
  return (
    <>
      <ul style={{ margin: '0 0 8px' }}>
        {t.fibres.map((f) => (
          <li key={f.facility_id}>
            Fibre in {f.region_label}: {formatCount(f.homes_thousands)}k homes ({f.status}, ready{' '}
            {f.ready}), {formatMoneyShort(f.capex_cents)}
          </li>
        ))}
        {t.cables.map((c) => (
          <li key={c.facility_id}>
            {c.name}: {c.region_labels.join(' to ')}, {formatCount(c.km)} km, {c.tbps} Tbps (
            {c.status}, ready {c.ready}), {formatMoneyShort(c.capex_cents)}
          </li>
        ))}
      </ul>
      <div style={{ display: 'flex', gap: 6, alignItems: 'end', flexWrap: 'wrap' }}>
        <Select
          allowDeselect={false}
          label="Region"
          size="xs"
          data={regions}
          value={region}
          onChange={setRegion}
        />
        <Select
          allowDeselect={false}
          label="Homes passed"
          size="xs"
          data={homes}
          value={size}
          onChange={setSize}
        />
        <Button
          size="compact-sm"
          disabled={!region || !size || fibre.isPending}
          onClick={() => region && size && fibre.mutate({ region, homes: Number(size) })}
        >
          Build fibre ({formatMoney(Math.round(t.fibre_home_cents))} a home)
        </Button>
      </div>
      <ScalePreviewPanel
        saveId={saveId}
        order={region && size ? { kind: 'fibre', region, size: Number(size) } : null}
        testId="fibre-scale"
      />
      <div style={{ display: 'flex', gap: 6, alignItems: 'end', flexWrap: 'wrap', marginTop: 6 }}>
        <TextInput
          label="Cable"
          size="xs"
          value={name}
          onChange={(e) => setName(e.currentTarget.value)}
        />
        <Select
          allowDeselect={false}
          label="From"
          size="xs"
          data={regions}
          value={region}
          onChange={setRegion}
        />
        <Select
          allowDeselect={false}
          label="To"
          size="xs"
          data={regions}
          value={to}
          onChange={setTo}
        />
        <NumberInput label="km" size="xs" value={km} onChange={setKm} />
        <Select
          allowDeselect={false}
          label="Capacity"
          size="xs"
          data={tbps}
          value={cap}
          onChange={setCap}
        />
        <Button
          size="compact-sm"
          disabled={!region || !to || !cap || cable.isPending}
          onClick={() =>
            region &&
            to &&
            cap &&
            cable.mutate({ name, regions: [region, to], km: Number(km), tbps: Number(cap) })
          }
        >
          Lay a subsea cable ({formatMoneyShort(t.cable_km_cents)} a km)
        </Button>
      </div>
      <ScalePreviewPanel
        saveId={saveId}
        order={
          region && to && cap && region !== to
            ? { kind: 'cable', regions: [region, to], km: Number(km), size: Number(cap) }
            : null
        }
        testId="cable-scale"
      />
      {(fibre.error ?? cable.error) && (
        <Alert color="red">{String((fibre.error ?? cable.error)?.message)}</Alert>
      )}
    </>
  );
}

function VendorTable({ t }: { t: Telecom }) {
  const columns = useMemo(
    () =>
      vendorHelper.columns([
        vendorHelper.accessor('label', {
          header: 'Vendor',
          meta: { term: 'telecom.rip_and_replace' },
        }),
        vendorHelper.accessor('world_share', {
          header: 'RAN share',
          meta: { term: 'telecom.generation' },
          cell: (c) => <PercentCell share={c.getValue()} digits={0} />,
        }),
        vendorHelper.accessor('price_mult', {
          header: 'Price',
          meta: { term: 'telecom.generation' },
          cell: (c) =>
            Object.entries(c.row.original.radio_cents)
              .map(([g, v]) => `${generationLabel(t, g)} ${formatMoneyShort(v)}`)
              .join(', '),
        }),
        vendorHelper.accessor((v) => v.refused_in_labels.join(', '), {
          id: 'refused',
          header: 'Refused in',
          meta: { term: 'telecom.rip_and_replace' },
          cell: (c) => c.getValue() || '—',
        }),
      ]),
    [t],
  );
  const table = useGameTable('telecom.vendor-table', {
    columns,
    data: t.vendors,
  });
  return <DataTable table={table} label="Vendors" rowTestId="vendor-row" />;
}

function Lines({ saveId, t }: { saveId: string; t: Telecom }) {
  const set = useSetTelecomLine(saveId);
  if (t.lines.length === 0) {
    return (
      <EmptyState title="No telecom lines yet" testId="telecom-lines-empty">
        Make a Mobile, Fixed broadband or Wholesale line from Products: it sells where your networks
        and spectrum reach.
      </EmptyState>
    );
  }
  return (
    <>
      <ul style={{ margin: 0 }}>
        {t.lines.map((l) => (
          <li key={l.product_id}>
            {l.name} ({l.category.replace('_', ' ')})
            {l.category === 'mobile' && (
              <>
                {' '}
                <Checkbox
                  label={<Term term="telecom.net_neutrality">Zero-rating</Term>}
                  size="xs"
                  checked={l.zero_rating}
                  onChange={(e) =>
                    set.mutate({
                      productId: l.product_id,
                      body: {
                        zero_rating: e.currentTarget.checked,
                        satellite_partner: l.satellite_partner,
                      },
                    })
                  }
                />
                <Checkbox
                  label="A direct-to-device satellite partner"
                  size="xs"
                  checked={l.satellite_partner}
                  onChange={(e) =>
                    set.mutate({
                      productId: l.product_id,
                      body: {
                        zero_rating: l.zero_rating,
                        satellite_partner: e.currentTarget.checked,
                      },
                    })
                  }
                />
              </>
            )}
          </li>
        ))}
      </ul>
      {set.error && <Alert color="red">{String(set.error.message)}</Alert>}
    </>
  );
}

function OperatorTable({ t }: { t: Telecom }) {
  const labels = useMemo(() => new Map(t.regions.map((r) => [r.region, r.label])), [t.regions]);
  const columns = useMemo(
    () =>
      operatorHelper.columns([
        operatorHelper.accessor('name', { header: 'Operator', meta: { term: 'telecom.arpu' } }),
        operatorHelper.accessor((o) => labels.get(o.region) ?? o.region, {
          id: 'region',
          header: 'Region',
          meta: { term: 'telecom.coverage' },
        }),
        operatorHelper.accessor('mobile', {
          header: 'Mobile (real, millions)',
          meta: { term: 'telecom.scale' },
          cell: (c) => <NumberCell value={c.getValue()} digits={1} />,
        }),
        operatorHelper.accessor('fixed', {
          header: 'Broadband (real, millions)',
          meta: { term: 'telecom.scale' },
          cell: (c) => <NumberCell value={c.getValue()} digits={1} />,
        }),
        operatorHelper.accessor((o) => o.supplier ?? '', {
          id: 'supplier',
          header: 'Main vendor',
          meta: { term: 'telecom.rip_and_replace' },
        }),
      ]),
    [labels],
  );
  const table = useGameTable('telecom.operator-table', {
    columns,
    data: t.operators,
  });
  return (
    <DataTable
      table={table}
      label="Operators"
      rowTestId="operator-row"
      filter={{ placeholder: 'Operator or region  ( / )' }}
    />
  );
}
