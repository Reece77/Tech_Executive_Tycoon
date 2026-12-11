import type { ReactNode } from 'react';
import { Link, useLocation, useParams } from 'react-router';
import { PageLayout } from './PageLayout';
import { EmptyState } from './ScreenState';

// M66 (review 11 #14): an in-game "not found" for a path no screen serves, and for a detail
// route whose id is not a number, instead of throwing the player to the main menu or loading
// for ever. Display only.

/** The game's not-found page, under the top bar and side bar. */
export function NotFound() {
  const { saveId = '' } = useParams();
  const { pathname } = useLocation();
  const shown = pathname.replace(`/game/${saveId}/`, '');
  return (
    <PageLayout title="Not found" testId="not-found">
      <EmptyState
        title="No screen here"
        action={<Link to={`/game/${saveId}/inbox`}>Go to the inbox</Link>}
        testId="not-found-empty"
      >
        Nothing in the game lives at <code>{shown}</code>. Search (Ctrl K) finds any screen.
      </EmptyState>
    </PageLayout>
  );
}

/** A detail route's id parameters must be whole numbers; anything else is not found. */
export function NumericIds({ params, children }: { params: string[]; children: ReactNode }) {
  const values = useParams();
  const bad = params.some((p) => {
    const v = values[p];
    return v !== undefined && !/^\d+$/.test(v);
  });
  return bad ? <NotFound /> : <>{children}</>;
}
