// The scale preview (M78, formulas.md 72.2): before a capital-heavy order, what breaks even, how
// long it takes, the cash it needs in all and how that compares with yours, with a plain verdict
// and the smaller ways in. One panel for every order screen; the figures are the API's.
import { useInViewport } from '@mantine/hooks';
import { useState } from 'react';
import { formatMoneyShort, formatMonths } from '../lib/format';
import { useScalePreview, type ScaleOrder, type ScalePreview } from '../hooks/scaleview';
import { Term } from './Term';

const TONE: Record<ScalePreview['verdict'], string> = {
  affordable: 'good',
  borrow: 'warn',
  raise: 'warn',
  beyond: 'bad',
  loses: 'bad',
  never: 'bad',
};

function Row({
  label,
  children,
  testId,
}: {
  label: React.ReactNode;
  children: React.ReactNode;
  testId: string;
}) {
  return (
    <div className="tst-scale-row">
      <dt className="tst-muted">{label}</dt>
      <dd data-testid={testId}>{children}</dd>
    </div>
  );
}

export function ScalePreviewPanel({
  saveId,
  order,
  testId = 'scale-preview',
}: {
  saveId: string;
  /** The order as the form has it; null while it is not complete. */
  order: ScaleOrder | null;
  testId?: string;
}) {
  const { ref, inViewport } = useInViewport();
  const [seen, setSeen] = useState(false);
  if (inViewport && !seen) setSeen(true);
  const q = useScalePreview(saveId, order, seen);
  if (order === null) return null;
  if (q.error)
    return (
      <p className="tst-muted" data-testid={`${testId}-problem`}>
        No scale to show: {q.error.message}
      </p>
    );
  const v = q.data;
  if (!v)
    return (
      <p className="tst-muted" aria-busy="true" ref={ref} data-testid={`${testId}-wait`}>
        Working out the scale this needs…
      </p>
    );
  return (
    <section
      className="tst-scale"
      aria-label={`Scale needed: ${v.title}`}
      aria-busy={!q.settled}
      data-testid={testId}
      data-verdict={v.verdict}
    >
      <strong>{v.title}</strong>
      <p
        className={`tst-scale-verdict tst-scale-${TONE[v.verdict]}`}
        data-testid={`${testId}-verdict`}
      >
        {v.text}
      </p>
      <dl>
        <Row label={<Term term="scale.break_even">Breaks even at</Term>} testId={`${testId}-scale`}>
          {v.scale_text}
          {v.limit_text ? `, of ${v.limit_text}` : ''}
          {v.expected_text ? `; you would win about ${v.expected_text}` : ''}
        </Row>
        <Row label={<Term term="scale.time">Pays its own way</Term>} testId={`${testId}-time`}>
          {v.months === null
            ? 'not within the years this looks at'
            : `after ${formatMonths(v.months)}`}
        </Row>
        <Row label={<Term term="scale.cash">Cash needed</Term>} testId={`${testId}-cash`}>
          {formatMoneyShort(v.need_cents)}: {formatMoneyShort(v.capex_cents)} to build and{' '}
          {formatMoneyShort(v.losses_cents)} of losses until then
        </Row>
        <Row label="You have" testId={`${testId}-have`}>
          {formatMoneyShort(v.cash_cents)}, and lenders would add {formatMoneyShort(v.credit_cents)}
        </Row>
      </dl>
      {v.smaller.length > 0 && (
        <div data-testid={`${testId}-smaller`}>
          <strong>Smaller ways in</strong>
          <ul>
            {v.smaller.map((s) => (
              <li key={s.key}>
                {s.label}. <span className="tst-muted">{s.text}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <details>
        <summary>What this assumes</summary>
        <ul className="tst-muted">
          {v.assumptions.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
      </details>
    </section>
  );
}
