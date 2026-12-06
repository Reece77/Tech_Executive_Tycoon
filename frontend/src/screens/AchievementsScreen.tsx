import { Button, Container } from '@mantine/core';
import { createColumnHelper } from '@tanstack/react-table';
import { useGameTable } from '../hooks/useGameTable';
import { useMemo } from 'react';
import { Link } from 'react-router';
import { DataTable } from '../components/DataTable';
import { PageLayout } from '../components/PageLayout';
import { LoadError, Loading, Panel } from '../components/ScreenState';
import { useAchievements, type Achievement } from '../hooks/profile';
import { type GameTableFeatures } from '../lib/table';

// Achievements (M25 section 2): earned, locked, and hidden ones as "???", across every game
// in this profile. Sandbox and modded games earn none.

const helper = createColumnHelper<GameTableFeatures, Achievement>();

export function AchievementsScreen() {
  const { data, error, isPending, refetch } = useAchievements();
  const columns = useMemo(
    () =>
      helper.columns([
        helper.accessor('earned', {
          header: 'Status',
          meta: { term: 'achievement.status' },
          cell: ({ row }) =>
            row.original.earned ? (
              <strong>Earned</strong>
            ) : (
              <span className="tst-muted">{row.original.hidden ? 'Hidden' : 'Locked'}</span>
            ),
        }),
        helper.accessor('title', {
          header: 'Achievement',
          meta: { term: 'achievement.title' },
          cell: ({ row }) => <span style={{ fontWeight: 600 }}>{row.original.title}</span>,
        }),
        helper.accessor('description', {
          header: 'How',
          meta: { term: 'achievement.description' },
        }),
        helper.accessor((a) => a.date_label ?? '', {
          id: 'earned_in',
          header: 'Earned in',
          meta: { term: 'achievement.earned_in' },
          cell: ({ row }) =>
            row.original.earned
              ? `${row.original.company ?? ''} · ${row.original.date_label ?? ''}`
              : '—',
        }),
      ]),
    [],
  );
  const table = useGameTable('achievements.achievements-screen', {
    columns,
    data: data?.achievements ?? [],
    getRowId: (a) => a.key,
  });
  return (
    <Container size="xl" py="xl">
      <PageLayout
        title="Achievements"
        actions={
          <Button component={Link} to="/" variant="default">
            Main menu
          </Button>
        }
      >
        {isPending ? (
          <Loading />
        ) : error || !data ? (
          <LoadError
            title="Could not load achievements"
            error={error}
            onRetry={() => void refetch()}
          />
        ) : (
          <>
            <p
              className="tst-muted"
              style={{ margin: 0, fontSize: 13 }}
              data-testid="achievements-rules"
            >
              {data.earned} of {data.total} earned in profile “{data.profile}”. Achievements count
              across every game; Sandbox and modded games earn none, and scenario wins count only in
              scenario mode.
            </p>
            <Panel title="All achievements" testId="achievements">
              <DataTable table={table} label="Achievements" rowTestId="achievement-row" />
            </Panel>
          </>
        )}
      </PageLayout>
    </Container>
  );
}
