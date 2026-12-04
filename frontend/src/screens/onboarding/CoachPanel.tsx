import { Link } from 'react-router';
import { Panel } from '../../components/ScreenState';
import { useSaveTutorial } from '../../hooks/tutorial';
import { GUIDES } from '../../lib/guides';

// The tutorial's coach (M65) on a chapter save's Overview: the goal and its deadline, the
// steps ticked from the save's state, the coach's line (written text, never the LLM; silent in
// an expert game) and, once the chapter is decided, the verdict and the next chapter.

export function CoachPanel({ saveId }: { saveId: string }) {
  const t = useSaveTutorial(saveId).data;
  if (!t?.in_tutorial || !t.chapter) return null;
  const ch = t.chapter;
  const done = ch.steps.filter((s) => s.done).length;
  return (
    <Panel
      title={`Chapter ${ch.number}: ${ch.label} · ${done} of ${ch.steps.length}`}
      label="Tutorial"
      testId="coach"
    >
      <p style={{ margin: '0 0 8px' }}>
        <strong>Goal:</strong> {ch.goal}, by {ch.deadline_label}
        {t.result === null && t.months_left !== null && (
          <span className="tst-muted">
            {' '}
            ({t.months_left} month{t.months_left === 1 ? '' : 's'} left)
          </span>
        )}
        .
      </p>
      {t.result === 'success' && (
        <p data-testid="coach-result" data-result="success" style={{ margin: '0 0 8px' }}>
          Chapter complete: you earned <strong>{ch.achievement.label}</strong>.{' '}
          {t.next_chapter ? (
            <Link to="/new?way=tutorial" data-testid="coach-next">
              Start chapter {ch.number + 1}: {t.next_label}
            </Link>
          ) : (
            'That was the last chapter: the full game is yours.'
          )}
        </p>
      )}
      {t.result === 'failure' && (
        <p data-testid="coach-result" data-result="failure" style={{ margin: '0 0 8px' }}>
          The deadline passed before every step was done.{' '}
          <Link to="/new?way=tutorial">Try the chapter again</Link>.
        </p>
      )}
      {t.coach && (
        <p className="tst-msg" style={{ margin: '0 0 8px', fontSize: 14 }} data-testid="coach-line">
          {t.coach}
        </p>
      )}
      {ch.steps.map((s) => (
        <div
          key={s.key}
          className="tst-row"
          data-testid={`coach-step-${s.key}`}
          data-done={s.done ? 'true' : 'false'}
        >
          <span style={{ display: 'flex', gap: 8 }}>
            <span aria-label={s.done ? 'Done' : 'To do'} style={{ width: 16 }}>
              {s.done ? '✓' : '○'}
            </span>
            <Link
              to={`/game/${saveId}/${GUIDES[s.screen]?.path ?? s.screen}`}
              style={s.done ? { color: 'var(--tst-muted)' } : undefined}
            >
              {s.text}
            </Link>
          </span>
        </div>
      ))}
      {t.rival_name && (
        <p className="tst-muted" style={{ margin: '8px 0 0', fontSize: 12 }}>
          Your rival: {t.rival_name}.
        </p>
      )}
    </Panel>
  );
}
