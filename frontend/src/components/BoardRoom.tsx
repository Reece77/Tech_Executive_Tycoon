import { Alert, Badge, Button, Group } from '@mantine/core';
import { Fragment } from 'react';
import { useAnswerBoardRequest, useAskBoard, type Board } from '../hooks/api';
import { formatWhole } from '../lib/format';
import { Panel } from './ScreenState';
import { Term } from './Term';

// The board's year (M77, formulas.md 71): what it expects and how far along you are, the
// confidence each decision needs, what it asks of you, and what you can ask it. Everything here
// is what 71.6 lets the API show; the API decides every answer and writes every reason.

const STATUS: Record<string, { text: string; color: string }> = {
  met: { text: 'Met', color: 'green' },
  close: { text: 'Close', color: 'yellow' },
  open: { text: 'To do', color: 'gray' },
  behind: { text: 'Behind', color: 'red' },
  clear: { text: 'Clear', color: 'green' },
  near: { text: 'Close to the line', color: 'yellow' },
  under: { text: 'Under the line', color: 'red' },
};

const REQUEST_STATUS: Record<string, string> = {
  accepted: 'agreed',
  dropped: 'dropped',
  refused: 'refused',
  lapsed: 'never answered',
  kept: 'done',
  missed: 'not done in time',
};

function StatusBadge({ status }: { status: string }) {
  const s = STATUS[status] ?? { text: status, color: 'gray' };
  return (
    <Badge size="xs" variant="light" color={s.color}>
      {s.text}
    </Badge>
  );
}

function sentence(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function Year({ year }: { year: NonNullable<Board['year']> }) {
  return (
    <Panel title={`What the board expects of ${year.year}`} testId="board-year">
      <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'grid', gap: 8 }}>
        {year.expectations.map((e) => (
          <li key={e.key} data-testid={`expectation-${e.key}`}>
            <Group gap={8}>
              <StatusBadge status={e.status} />
              <strong>{sentence(e.label)}</strong>
              <span className="tst-muted">now: {e.now}</span>
            </Group>
            {e.status !== 'met' && (
              <div className="tst-muted" style={{ fontSize: 12 }}>
                {e.status === 'behind' ? 'What would change its mind' : 'To meet it'}: {e.fix}
              </div>
            )}
          </li>
        ))}
      </ul>
      {year.met_last_year !== null && year.count_last_year !== null && (
        <p className="tst-muted" style={{ margin: '8px 0 0', fontSize: 12 }}>
          Last year you met {year.met_last_year} of {year.count_last_year}.
        </p>
      )}
    </Panel>
  );
}

function Lines({ lines }: { lines: Board['lines'] }) {
  return (
    <Panel title="What its confidence allows" testId="board-lines">
      <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'grid', gap: 8 }}>
        {lines.map((l) => (
          <li key={l.key} data-testid={`board-line-${l.key}`}>
            <Group gap={8}>
              <StatusBadge status={l.status} />
              <span>
                {sentence(l.label)}: needs{' '}
                <Term term="board.line">{formatWhole(l.confidence_needed)} confidence</Term>
              </span>
            </Group>
            {l.reason && (
              <div style={{ fontSize: 13, color: 'var(--tst-warn)' }}>{sentence(l.reason)}.</div>
            )}
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Request({ saveId, board }: { saveId: string; board: Board }) {
  const answer = useAnswerBoardRequest(saveId);
  const r = board.request;
  if (!r && board.past_requests.length === 0) return null;
  return (
    <Panel title="The board's requests" testId="board-requests">
      {r && (
        <div data-testid="board-request">
          <div>
            The board asks you to {r.words}.{' '}
            <span className="tst-muted">
              Asked in {r.made_label}
              {r.answer_by ? `; answer by ${r.answer_by}` : ''}.
            </span>
          </div>
          <Group gap={8} mt={6}>
            <Button
              size="xs"
              loading={answer.isPending}
              onClick={() => answer.mutate({ answer: 'accept' })}
              data-testid="request-accept"
            >
              Accept
            </Button>
            {r.moves.map((m) => (
              <Button
                key={m.key}
                size="xs"
                variant="light"
                loading={answer.isPending}
                onClick={() => answer.mutate({ answer: 'negotiate', move: m.key })}
                data-testid={`request-${m.key}`}
              >
                {m.label}
              </Button>
            ))}
            <Button
              size="xs"
              variant="subtle"
              color="red"
              loading={answer.isPending}
              onClick={() => answer.mutate({ answer: 'refuse' })}
              data-testid="request-refuse"
            >
              Refuse
            </Button>
          </Group>
          <div className="tst-muted" style={{ fontSize: 12, marginTop: 4 }}>
            Each answer moves its confidence; it remembers a refusal, and a promise not kept.
          </div>
        </div>
      )}
      {answer.error && (
        <Alert color="red" mt={8}>
          {answer.error.message}
        </Alert>
      )}
      {board.past_requests.length > 0 && (
        <ul style={{ margin: '8px 0 0', paddingLeft: 18, fontSize: 13 }}>
          {board.past_requests.map((p) => (
            <li key={`${p.kind}-${p.made_label}`} data-testid="past-request">
              {p.made_label}: {p.words} ({REQUEST_STATUS[p.status] ?? p.status}
              {p.due ? `, due ${p.due}` : ''})
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Asks({ saveId, board }: { saveId: string; board: Board }) {
  const ask = useAskBoard(saveId);
  if (board.asks.length === 0) return null;
  return (
    <Panel title="Ask the board" testId="board-asks">
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'auto 1fr',
          gap: '8px 12px',
          alignItems: 'center',
        }}
      >
        {board.asks.map((a) => (
          <Fragment key={a.key}>
            <Button
              size="xs"
              variant="light"
              disabled={a.problem !== null}
              loading={ask.isPending}
              onClick={() => ask.mutate(a.key)}
              data-testid={`ask-${a.key}`}
            >
              {sentence(a.label)} · {board.ask_energy} energy
            </Button>
            <span style={{ fontSize: 13 }} data-testid={`ask-${a.key}-answer`}>
              {a.granted === null || a.granted === undefined ? (
                <span className="tst-muted">Not asked yet</span>
              ) : (
                <>
                  <strong>{a.granted ? `Yes, to ${a.until_label}` : 'No'}</strong> ({a.asked_label}
                  ): {a.reason}
                </>
              )}
              {a.problem && <span className="tst-muted"> · {sentence(a.problem)}</span>}
            </span>
          </Fragment>
        ))}
      </div>
      {ask.error && (
        <Alert color="red" mt={8}>
          {ask.error.message}
        </Alert>
      )}
    </Panel>
  );
}

export function BoardRoom({ saveId, board }: { saveId: string; board: Board }) {
  return (
    <>
      {board.year && <Year year={board.year} />}
      {board.lines.length > 0 && <Lines lines={board.lines} />}
      <Request saveId={saveId} board={board} />
      <Asks saveId={saveId} board={board} />
    </>
  );
}
