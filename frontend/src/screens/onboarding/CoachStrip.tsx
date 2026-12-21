import { Link } from 'react-router';
import { useSaveTutorial } from '../../hooks/tutorial';
import { stepPath } from '../../lib/tutorial';

// M71 (playtest 7, card 1): the coach on every screen, not only Overview. On the screen where
// the chapter's next step is done it says the coach's line there; elsewhere it names the step
// and links to where it is done. Overview keeps the full panel (CoachPanel).

export function CoachStrip({ saveId, here }: { saveId: string; here: string }) {
  const t = useSaveTutorial(saveId).data;
  if (!t?.in_tutorial || !t.chapter || t.result !== null || here === 'overview') return null;
  const next = t.chapter.steps.find((s) => !s.done);
  if (!next) return null;
  const path = stepPath(next);
  const there = here === path || here.startsWith(`${path}/`);
  return (
    <div
      className="tst-panel"
      data-testid="coach-strip"
      data-here={there ? 'true' : 'false'}
      style={{ margin: '0 0 12px', padding: '8px 12px', fontSize: 13 }}
    >
      <strong>Tutorial · next step:</strong> {next.text}.{' '}
      {there ? (
        t.coach && <span data-testid="coach-strip-line">{t.coach}</span>
      ) : (
        <Link to={`/game/${saveId}/${path}`} data-testid="coach-strip-go">
          Go there
        </Link>
      )}
    </div>
  );
}
