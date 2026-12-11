import { Link } from 'react-router';
import { AttributeRange } from '../components/AttributeRange';
import { EmptyState, Panel } from '../components/ScreenState';
import { ScreenPage } from '../components/ScreenPage';

/** 23.6 (M10b): what each kind of entry in 'What they led' is. */
const LED_KINDS: Record<string, string> = {
  unit: 'Led',
  seat: 'Seat',
  product: 'Built',
  storyline: 'Story',
};
import type { FormerProfile } from '../hooks/api';
import { formatMonths, humanize } from '../lib/format';

const GROUPS = [
  ['technical', 'Technical'],
  ['business', 'Business'],
  ['leadership', 'Leadership'],
] as const;

/** A person who has left (M7c): read-only, as the company knew them at departure. */
export function FormerProfileView({ saveId, p }: { saveId: string; p: FormerProfile }) {
  return (
    <ScreenPage
      title={<span data-testid="profile-name">{p.name}</span>}
      subtitle={
        <>
          <span
            data-testid="former-badge"
            style={{
              fontSize: 11,
              fontWeight: 600,
              textTransform: 'uppercase',
              background: 'var(--tst-grey-bg)',
              borderRadius: 4,
              padding: '2px 7px',
            }}
          >
            Former employee
          </span>{' '}
          {p.role_label} · {humanize(p.level)}
          {p.unit_name ? ` · ${p.unit_name}` : ''}
        </>
      }
      testId="former-page"
    >
      <p className="tst-muted" style={{ margin: 0 }} data-testid="former-summary">
        Joined {p.start_date_label} · left {p.end_date_label} after {formatMonths(p.tenure_months)}{' '}
        · {p.reason_label}
        {p.rival_id !== null && (
          <>
            {' '}
            (<Link to={`/game/${saveId}/competitors/${p.rival_id}`}>{p.rival_name}</Link>)
          </>
        )}
      </p>
      <p className="tst-muted" style={{ margin: 0, fontSize: 12 }}>
        What you knew when they left. Read-only.
      </p>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
        <Panel title="Skills" style={{ flex: '2 1 420px' }}>
          {GROUPS.map(([group, label]) => (
            <div key={group}>
              <div className="tst-muted" style={{ fontSize: 12, marginTop: 8 }}>
                {label}
              </div>
              {p.skills
                .filter((s) => s.group === group)
                .map((s) => (
                  <div className="tst-row" key={s.key}>
                    <span>{s.label}</span>
                    <AttributeRange range={s.range} label={s.label} />
                  </div>
                ))}
            </div>
          ))}
        </Panel>
        <Panel title="Personality and potential" style={{ flex: '1 1 300px' }}>
          <div className="tst-row">
            <span>Potential</span>
            <span>{p.potential_phrase}</span>
          </div>
          {p.personality.map((t) => (
            <div className="tst-row" key={t.key}>
              <span>{t.label}</span>
              <AttributeRange range={t.range} label={t.label} />
            </div>
          ))}
          {p.work_style && (
            <div className="tst-row">
              <span>Work style</span>
              <span>{humanize(p.work_style)}</span>
            </div>
          )}
          {p.interests && (
            <div className="tst-row">
              <span>Interests</span>
              <span>{p.interests.map(humanize).join(', ')}</span>
            </div>
          )}
          {p.noticed_tags.map((t) => (
            <div className="tst-row" key={t.key} data-testid="former-tag">
              <span>{t.label}</span>
              <span className="tst-muted">noticed {t.noticed_date_label}</span>
            </div>
          ))}
        </Panel>
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
        <Panel title="Job history" style={{ flex: '2 1 420px' }}>
          {p.job_history.map((j) => (
            <div className="tst-row" key={`${j.from_label}-${j.level}`} data-testid="former-job">
              <span>
                {humanize(j.level)} {j.role_label}
                {j.unit_name ? ` · ${j.unit_name}` : ''}
              </span>
              <span className="tst-muted tst-num" style={{ fontSize: 13 }}>
                {j.from_label} to {j.to_label} · {j.months} month{j.months === 1 ? '' : 's'}
              </span>
            </div>
          ))}
        </Panel>
        <Panel title="What they led" style={{ flex: '1 1 300px' }}>
          {p.led.length === 0 && (
            <EmptyState title="Nothing they led on record" testId="former-led-empty">
              Units, seats, products and stories they led would show here.
            </EmptyState>
          )}
          {p.led.map((x) => (
            <div
              className="tst-row"
              key={`${x.kind}-${x.name}-${x.from_label}`}
              data-testid="former-led"
            >
              <span>
                <span className="tst-muted">{LED_KINDS[x.kind] ?? x.kind}: </span>
                {x.name}
              </span>
              <span className="tst-muted tst-num" style={{ fontSize: 13 }}>
                {x.from_label} to {x.to_label}
              </span>
            </div>
          ))}
        </Panel>
      </div>
      <Panel title="History">
        {p.history.length === 0 && (
          <EmptyState title="Nothing recorded" testId="former-history-empty">
            Their time with the company left no history entries.
          </EmptyState>
        )}
        {p.history.map((h) => (
          <div className="tst-row" key={h.key} data-testid="former-history">
            <span className="tst-muted" style={{ width: 80 }}>
              {h.date_label}
            </span>
            <span style={{ flex: 1 }}>
              {h.title}
              {h.detail ? ` · ${h.detail}` : ''}
            </span>
          </div>
        ))}
      </Panel>
    </ScreenPage>
  );
}
