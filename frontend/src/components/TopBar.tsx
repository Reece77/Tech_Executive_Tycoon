import { Button, Loader } from '@mantine/core';
import type { ReactNode } from 'react';
import { Link } from 'react-router';
import type { FinanceSummary, Overview } from '../hooks/api';
import { formatMoneyWhole, formatRunway } from '../lib/format';
import { OverviewTip, Term } from './Term';

interface Props {
  overview: Overview | undefined;
  summary?: FinanceSummary;
  advancing: boolean;
  blocking?: number; // open major and critical events: they block Continue (23.1, M10b)
  proposals?: number; // executives' proposals waiting: they block Continue too (24.1, M10c)
  eventsHref?: string; // where they are answered
  away?: boolean; // a holiday is running (M7b)
  onContinue: () => void;
  onContinueUntil?: () => void; // M15b (30.5): months until something needs the player
  untilRunning?: boolean;
  onHoliday?: () => void;
  onCoo?: () => void;
}

const BADGE = {
  fontSize: 12,
  fontWeight: 700,
  color: 'var(--tst-bg)',
  background: 'var(--tst-warn)',
  borderRadius: 4,
  padding: '4px 10px',
  textDecoration: 'none',
} as const;

/** Orange while cash is negative (M4b); links to the bridge offer when one is open. */
function InsolventBadge({ saveId, summary }: { saveId: string; summary?: FinanceSummary }) {
  const bridge = summary?.open_bridge_id != null;
  const months = summary?.insolvent_months ?? 0;
  const title = bridge
    ? 'Cash is below zero. Your investors offer a bridge: open it on Fundraising.'
    : `Cash is below zero${months ? ` at ${months} month end${months === 1 ? '' : 's'} in a row` : ''}. Three in a row is bankruptcy.`;
  return (
    <Link
      to={`/game/${saveId}/finance/fundraising`}
      style={BADGE}
      title={title}
      data-testid="insolvent-badge"
    >
      Insolvent{bridge ? ' · bridge offered' : ''}
    </Link>
  );
}

function Stat({ label, children }: { label: ReactNode; children: ReactNode }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      <span className="tst-ptitle" style={{ margin: 0, fontSize: 11, fontWeight: 400 }}>
        {label}
      </span>
      {children}
    </div>
  );
}

export function EnergyMeter({
  energy,
  max,
  adjustments = [],
}: {
  energy: number;
  max: number;
  adjustments?: { label: string }[];
}) {
  const pct = max > 0 ? Math.round((energy / max) * 100) : 0;
  // Event effects on this month's energy (23.2, M10b), e.g. "-10 from the board dinner".
  const tip = adjustments.length ? adjustments.map((a) => a.label).join('\n') : undefined;
  return (
    <div
      style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 140 }}
      title={tip}
      data-testid="energy-meter"
    >
      <span className="tst-ptitle" style={{ margin: 0, fontSize: 11, fontWeight: 400 }}>
        Founder energy{' '}
        <span className="tst-num" style={{ color: 'var(--tst-text)' }} data-testid="energy">
          {energy} / {max}
        </span>
      </span>
      <div
        role="meter"
        aria-label="Founder energy"
        aria-valuemin={0}
        aria-valuemax={max}
        aria-valuenow={energy}
        style={{ height: 6, background: 'var(--tst-track)', borderRadius: 3 }}
      >
        <div
          style={{
            width: `${pct}%`,
            height: 6,
            background: 'var(--tst-accent)',
            borderRadius: 3,
          }}
        />
      </div>
    </div>
  );
}

type Stress = NonNullable<Overview['stress']>;

/** The founder's stress beside energy (M24, 32.1), with the last six months' causes. */
export function StressMeter({ stress }: { stress: Stress }) {
  const tip = [
    stress.burnout
      ? `Burnt out: energy -${stress.energy_cut_pct}% until stress is below ${stress.recover_below}`
      : `Burnout at ${stress.burnout_at}`,
    ...stress.causes.map(
      (c) => `${c.date_label}: ${c.change > 0 ? '+' : ''}${c.change} ${c.cause}`,
    ),
  ].join('\n');
  const color = stress.burnout
    ? 'var(--tst-warn)'
    : stress.stress >= stress.burnout_at * 0.75
      ? 'var(--tst-warn)'
      : 'var(--tst-accent)';
  return (
    <div
      style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 120 }}
      title={tip}
      data-testid="stress-meter"
      data-burnout={stress.burnout}
    >
      <span className="tst-ptitle" style={{ margin: 0, fontSize: 11, fontWeight: 400 }}>
        <Term term="founder.stress">Stress</Term>{' '}
        <span className="tst-num" style={{ color: 'var(--tst-text)' }} data-testid="stress">
          {Math.round(stress.stress)}
        </span>
        {stress.burnout && (
          <span style={{ color: 'var(--tst-warn)', fontWeight: 700 }} data-testid="burnout-flag">
            {' '}
            · <Term term="founder.burnout">burnt out</Term>
          </span>
        )}
      </span>
      <div
        role="meter"
        aria-label="Founder stress"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={stress.stress}
        style={{ height: 6, background: 'var(--tst-track)', borderRadius: 3 }}
      >
        <div
          style={{
            width: `${Math.min(100, stress.stress)}%`,
            height: 6,
            background: color,
            borderRadius: 3,
          }}
        />
      </div>
    </div>
  );
}

export function TopBar({
  overview,
  summary,
  advancing,
  blocking = 0,
  proposals = 0,
  eventsHref,
  away = false,
  onContinue,
  onContinueUntil,
  untilRunning = false,
  onHoliday,
  onCoo,
}: Props) {
  const ended = overview !== undefined && overview.game_state !== 'active';
  const blocked = blocking + proposals > 0;
  const parts = [
    blocking ? `${blocking} event${blocking === 1 ? '' : 's'}` : '',
    proposals
      ? `${proposals} proposal${proposals === 1 ? '' : 's'} or pitch${proposals === 1 ? '' : 'es'}`
      : '',
  ].filter(Boolean);
  const blockText = `Answer ${parts.join(' and ')} first`;
  return (
    <header
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 24,
        padding: '12px 20px',
        background: 'var(--tst-panel)',
        borderBottom: '1px solid var(--tst-border)',
      }}
    >
      <div style={{ display: 'flex', flexDirection: 'column' }}>
        <Link
          to="/"
          style={{
            color: 'var(--tst-text)',
            textDecoration: 'none',
            fontSize: 16,
            fontWeight: 700,
          }}
          data-testid="company-name"
          title="Back to saved games"
        >
          {overview?.company_name ?? '…'}
        </Link>
        <span className="tst-muted" style={{ fontSize: 12 }} data-testid="stage">
          {overview ? `Stage ${overview.stage} · ${overview.stage_label}` : ' '}
        </span>
      </div>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: 28,
          marginLeft: 'auto',
          alignItems: 'center',
        }}
      >
        <Stat label="Date">
          <span className="tst-num" style={{ fontSize: 15 }} data-testid="game-date">
            {overview?.date_label ?? '…'}
          </span>
        </Stat>
        <Stat label={<Term term="kpi.cash">Cash</Term>}>
          {overview ? (
            <OverviewTip saveId={overview.save_id} which="cash" title="Last month's change in cash">
              <span
                className="tst-num"
                style={{
                  fontSize: 15,
                  color: overview.cash_cents < 0 ? 'var(--tst-warn)' : undefined,
                }}
                data-testid="top-cash"
              >
                {formatMoneyWhole(overview.cash_cents)}
              </span>
            </OverviewTip>
          ) : (
            <span className="tst-num" style={{ fontSize: 15 }} data-testid="top-cash">
              …
            </span>
          )}
        </Stat>
        {overview && !ended && overview.cash_cents < 0 && (
          <InsolventBadge saveId={overview.save_id} summary={summary} />
        )}
        {overview && !ended && (overview.deals_due ?? 0) > 0 && (
          // an M14 follow-up (M15b): a review, closing or blocked deal is one click away
          <Link
            to={`/game/${overview.save_id}/finance/deals`}
            data-testid="top-deals"
            style={{ fontSize: 13 }}
          >
            Deals: {overview.deals_due} due
          </Link>
        )}
        <Stat label={<Term term="kpi.runway">Runway</Term>}>
          {overview ? (
            <OverviewTip saveId={overview.save_id} which="runway" title="Runway">
              <span
                className="tst-num"
                style={{ fontSize: 15, color: overview.runway_low ? 'var(--tst-warn)' : undefined }}
                data-testid="top-runway"
              >
                {formatRunway(overview.runway_months)}
              </span>
            </OverviewTip>
          ) : (
            <span className="tst-num" style={{ fontSize: 15 }} data-testid="top-runway">
              …
            </span>
          )}
        </Stat>
        {overview && !ended && (
          <EnergyMeter
            energy={overview.energy.energy}
            max={overview.energy.max}
            adjustments={overview.energy.adjustments}
          />
        )}
        {overview?.stress && !ended && <StressMeter stress={overview.stress} />}
        {ended && overview && (
          <Link to={`/game/${overview.save_id}/over`} style={BADGE} data-testid="game-over-badge">
            {overview.game_state === 'campaign_end' ? 'Campaign summary' : 'Game over'}
          </Link>
        )}
        {overview && onCoo && (
          <Button variant="default" h={44} onClick={onCoo} data-testid="coo-button">
            Ask COO
          </Button>
        )}
        {overview && (
          <Button
            component={Link}
            to={`/game/${overview.save_id}/settings`}
            variant="default"
            h={44}
            data-testid="settings-button"
          >
            Settings
          </Button>
        )}
        {overview && (
          // M64: Saves and Settings sit in the top bar, out of the side bar (key 0 still jumps)
          <Button
            component={Link}
            to={`/game/${overview.save_id}/saves`}
            variant="default"
            h={44}
            data-testid="saves-button"
          >
            Saves
          </Button>
        )}
        {onHoliday && (
          <Button
            variant="default"
            h={44}
            onClick={onHoliday}
            disabled={!overview || advancing || ended || blocked || away}
            title="Skip quiet months: Continue until something needs you"
            data-testid="holiday-button"
          >
            Holiday <span style={{ fontWeight: 400, opacity: 0.75, marginLeft: 6 }}>· H</span>
          </Button>
        )}
        {onContinueUntil && (
          <Button
            variant="default"
            h={44}
            onClick={onContinueUntil}
            disabled={!overview || advancing || untilRunning || ended || blocked || away}
            title="Play months until something needs you, up to a year"
            leftSection={untilRunning ? <Loader size="xs" /> : undefined}
            data-testid="continue-until"
          >
            <Term term="continue_until">Until needed</Term>
          </Button>
        )}
        <Button
          size="md"
          radius="md"
          h={44}
          px={28}
          onClick={onContinue}
          disabled={!overview || advancing || ended || blocked || away}
          title={blocked ? blockText : undefined}
          leftSection={advancing ? <Loader size="xs" color="dark" /> : undefined}
          data-testid="continue"
        >
          Continue <span style={{ fontWeight: 400, opacity: 0.75, marginLeft: 6 }}>· Space</span>
        </Button>
        {blocked && (
          <span style={{ fontSize: 12, color: 'var(--tst-warn)' }} data-testid="continue-blocked">
            {eventsHref ? <Link to={eventsHref}>{blockText}</Link> : blockText}
          </span>
        )}
      </div>
    </header>
  );
}
