import { Badge, Button, Group, Select, Switch } from '@mantine/core';
import { useState } from 'react';
import { usePeople } from '../hooks/api';
import { useAssignMentor, useCareer, useEndMentoring, type Career } from '../hooks/careers';
import { OpenNegotiation } from './NegotiationPanel';
import { Panel } from './ScreenState';
import { formatMoney, formatPercentValue, formatSigned } from '../lib/format';

// People depth on a person's profile (M63, formulas.md 68): what they have said they want,
// promises with their deadlines, their mentor and mentees, why their morale moved, and their
// contract with the talks open now. Everything here is what 68.10 lets the API show: never
// their true ambitions, a reservation or a relationship's value.

const OCCASION_LABEL: Record<string, string> = {
  renewal: 'Renew contract',
  raise: 'Talk about the raise',
  counter: 'Counter the rival’s offer',
};

const STATUS_COLOR: Record<string, string> = { open: 'blue', kept: 'green', broken: 'red' };

export function CareerPanel({ saveId, personId }: { saveId: string; personId: number }) {
  const q = useCareer(saveId, personId);
  if (!q.data) return null; // the profile loads without it
  return <CareerBody saveId={saveId} c={q.data} />;
}

function Reasons({
  title,
  items,
  testId,
}: {
  title: string;
  items: Career['reasons_now'];
  testId: string;
}) {
  return (
    <div data-testid={testId}>
      <div className="tst-muted" style={{ fontSize: 12 }}>
        {title}
      </div>
      {items.length === 0 ? (
        <div className="tst-muted">Nothing stands out</div>
      ) : (
        <ul style={{ margin: '2px 0 0', paddingLeft: 18 }}>
          {items.map((r) => (
            <li key={r.key} data-testid="morale-reason">
              <span className={r.points < 0 ? 'tst-negative' : 'tst-positive'}>
                {formatSigned(r.points, 1)}
              </span>{' '}
              {r.words}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function CareerBody({ saveId, c }: { saveId: string; c: Career }) {
  const end = useEndMentoring(saveId, c.person_id);
  return (
    <Panel title="Career" label="Career" testId="career-panel">
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
        <div>
          <div className="tst-muted" style={{ fontSize: 12 }}>
            They have said they want
          </div>
          <div data-testid="career-stated">
            {c.stated.length > 0 ? c.stated.join(' and ') : 'They have not said yet'}
          </div>
          <div className="tst-muted" style={{ fontSize: 12, marginTop: 8 }}>
            Mentor
          </div>
          <div data-testid="career-mentor">
            {c.mentor ? (
              <Group gap={6}>
                <span>
                  {c.mentor.name} since {c.mentor.since} · helps: {c.mentor.effect}
                </span>
                <Button
                  size="compact-xs"
                  variant="subtle"
                  loading={end.isPending}
                  onClick={() => end.mutate()}
                >
                  End
                </Button>
              </Group>
            ) : (
              <AssignMentor saveId={saveId} menteeId={c.person_id} />
            )}
          </div>
          {c.mentees.length > 0 && (
            <div data-testid="career-mentees">
              Mentoring {c.mentees.map((m) => `${m.name} (${m.effect})`).join(', ')}
            </div>
          )}
          {end.error && <div className="tst-negative">{end.error.message}</div>}
        </div>
        <div>
          <Reasons title="Morale this month" items={c.reasons_now} testId="reasons-now" />
          <Reasons title="Morale over the year" items={c.reasons_year} testId="reasons-year" />
        </div>
      </div>
      {c.promises.length > 0 && (
        <div style={{ marginTop: 10 }} data-testid="career-promises">
          <div className="tst-muted" style={{ fontSize: 12 }}>
            Promises
          </div>
          {c.promises.map((p) => (
            <div key={p.id} data-testid="career-promise">
              <Badge size="xs" variant="light" color={STATUS_COLOR[p.status] ?? 'gray'}>
                {p.status}
              </Badge>{' '}
              {p.words} (by {p.deadline})
            </div>
          ))}
        </div>
      )}
      <ContractTalks saveId={saveId} c={c} />
    </Panel>
  );
}

interface Clauses {
  release_pct: number;
  bonus_pct: number;
  noncompete: number;
  notice: number;
  vesting: number;
}

const NO_CLAUSES: Clauses = {
  release_pct: 0,
  bonus_pct: 0,
  noncompete: 0,
  notice: 1,
  vesting: 0,
};

/** The clauses in force (M77, formulas.md 71.4): agreed, so known to both sides. */
function AgreedClauses({ k }: { k: NonNullable<Career['clauses']> }) {
  const parts = [
    k.release_cents > 0 && `a rival must pay ${formatMoney(k.release_cents)} to release them`,
    k.bonus_cents > 0 &&
      `a loyalty bonus of ${formatMoney(k.bonus_cents)} ${k.bonus_paid ? 'was paid' : `is due in ${k.bonus_label}`}`,
    k.noncompete_months > 0 &&
      (k.noncompete_holds > 0
        ? `a ${k.noncompete_holds}-month non-compete`
        : 'a non-compete the law does not enforce where they work'),
    k.notice_months > 1 && `${k.notice_months} months’ notice`,
    k.vesting_months > 0 &&
      `options vest over ${k.vesting_months} months, from month ${k.cliff_months}`,
  ].filter(Boolean);
  if (parts.length === 0) return null;
  return (
    <div data-testid="agreed-clauses" style={{ fontSize: 13 }}>
      Clauses: {parts.join('; ')}.
    </div>
  );
}

function ClauseChoices({
  choices,
  value,
  onChange,
  withOptions,
}: {
  choices: Career['clause_choices'];
  value: Clauses;
  onChange: (v: Clauses) => void;
  withOptions: boolean;
}) {
  const none = (n: number, text: string) => (n === 0 ? 'None' : text);
  const pick = (
    key: keyof Clauses,
    label: string,
    data: { value: string; label: string }[],
    disabled = false,
  ) => (
    <Select
      size="xs"
      label={label}
      data={data}
      value={String(value[key])}
      onChange={(v) => onChange({ ...value, [key]: Number(v ?? 0) })}
      allowDeselect={false}
      disabled={disabled}
      w={150}
      data-testid={`clause-${key}`}
    />
  );
  return (
    <div data-testid="clause-choices">
      <Group gap={8} mt={6} align="end">
        {pick(
          'release_pct',
          'Release fee',
          choices.release_pct.map((n) => ({
            value: String(n),
            label: none(n, `${formatPercentValue(n, 0)} of salary`),
          })),
        )}
        {pick(
          'bonus_pct',
          'Loyalty bonus',
          choices.bonus_pct.map((n) => ({
            value: String(n),
            label: none(n, `${formatPercentValue(n, 0)} of salary`),
          })),
        )}
        {pick(
          'noncompete',
          'Non-compete',
          choices.noncompete_months.map((n) => ({
            value: String(n),
            label: none(n, `${n} months`),
          })),
          choices.noncompete_allowed === 0,
        )}
        {pick(
          'notice',
          'Notice',
          choices.notice_months.map((n) => ({
            value: String(n),
            label: n === 1 ? '1 month' : `${n} months`,
          })),
        )}
        {pick(
          'vesting',
          'Vesting',
          choices.vesting.map((v, i) => ({
            value: String(i),
            label: `${v.vesting_months} months, cliff ${v.cliff_months}`,
          })),
          !withOptions,
        )}
      </Group>
      <div className="tst-muted" style={{ fontSize: 12, marginTop: 4 }}>
        Ties make them ask for more pay; a loyalty bonus makes them ask for less.{' '}
        {choices.noncompete_allowed === 0
          ? 'A non-compete is void where they work.'
          : `The law where they work allows a non-compete of up to ${choices.noncompete_allowed} months.`}
      </div>
    </div>
  );
}

function ContractTalks({ saveId, c }: { saveId: string; c: Career }) {
  // M66 (review 11 #33): the steps and terms come from the API (balance careers.contract)
  const [equity, setEquity] = useState<string>(String(c.equity_options_bp[0] ?? 0));
  const [title, setTitle] = useState(false);
  const [term, setTerm] = useState<string>(String(c.default_term));
  const [clauses, setClauses] = useState<Clauses>(NO_CLAUSES);
  return (
    <div style={{ marginTop: 10 }} data-testid="career-contract">
      <div className="tst-muted" style={{ fontSize: 12 }}>
        Contract
      </div>
      <div>
        {c.contract_ends ? `Runs to ${c.contract_ends}` : '—'}
        {c.renewal_due && (
          <Badge size="xs" color="yellow" variant="light" ml={6} data-testid="renewal-due">
            Up for renewal
          </Badge>
        )}
        {c.raise_asked_turn !== null && (
          <Badge size="xs" color="orange" variant="light" ml={6}>
            Asked for a raise
          </Badge>
        )}
      </div>
      {c.clauses && <AgreedClauses k={c.clauses} />}
      {c.occasions.length > 0 && (
        <>
          <Group gap={8} mt={6} align="end">
            <Select
              size="xs"
              label="Options"
              data={c.equity_options_bp.map((bp) => ({
                value: String(bp),
                label: formatPercentValue(bp / 100, 2),
              }))}
              value={equity}
              onChange={(v) => setEquity(v ?? '0')}
              w={90}
            />
            <Switch
              size="xs"
              label="With a promotion"
              checked={title}
              onChange={(e) => setTitle(e.currentTarget.checked)}
            />
            <Select
              size="xs"
              label="Term (months)"
              data={c.term_options.map((m) => ({ value: String(m), label: String(m) }))}
              value={term}
              onChange={(v) => setTerm(v ?? String(c.default_term))}
              allowDeselect={false}
              w={110}
              data-testid="contract-term"
            />
          </Group>
          <ClauseChoices
            choices={c.clause_choices}
            value={clauses}
            onChange={setClauses}
            withOptions={Number(equity) > 0}
          />
          <Group gap={8} mt={6}>
            {c.occasions.map((o) => (
              <OpenNegotiation
                key={o}
                saveId={saveId}
                kind="contract"
                label={OCCASION_LABEL[o] ?? o}
                params={{
                  occasion: o,
                  person_id: c.person_id,
                  ...(o === 'counter' && c.approach_id !== null
                    ? { approach_id: c.approach_id }
                    : {}),
                  equity_bp: Number(equity),
                  title,
                  term: Number(term),
                  ...clauses,
                  vesting: Number(equity) > 0 ? clauses.vesting : 0,
                }}
              />
            ))}
          </Group>
        </>
      )}
    </div>
  );
}

/** Pick a colleague to mentor them; the engine checks the pair (68.4) and says why not. */
function AssignMentor({ saveId, menteeId }: { saveId: string; menteeId: number }) {
  const people = usePeople(saveId);
  const assign = useAssignMentor(saveId, menteeId);
  const options = (people.data ?? [])
    .filter((p) => p.person_id !== menteeId && !p.is_founder && p.employment)
    .map((p) => ({
      value: String(p.person_id),
      label: `${p.name} (${p.level ?? ''} ${p.role_label ?? ''})`,
    }));
  return (
    <Group gap={6}>
      <span>None</span>
      <Select
        size="xs"
        placeholder="Assign a mentor"
        aria-label="Assign a mentor"
        data={options}
        searchable
        w={240}
        onChange={(v) => v && assign.mutate(Number(v))}
        data-testid="assign-mentor"
      />
      {assign.error && <span className="tst-negative">{assign.error.message}</span>}
    </Group>
  );
}
