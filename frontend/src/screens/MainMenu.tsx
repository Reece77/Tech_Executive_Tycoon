import { Button, Container, Group } from '@mantine/core';
import { Link } from 'react-router';
import { PageLayout } from '../components/PageLayout';
import { Panel } from '../components/ScreenState';
import { useSaves } from '../hooks/api';
import { useAchievements } from '../hooks/profile';
import { formatWhen } from '../lib/format';
import { SavesManager } from './SavesScreen';

export function MainMenu() {
  const achievements = useAchievements().data;
  // M29 (42.5): Continue opens the save played last (the API lists them newest first).
  const last = useSaves().data?.find((s) => s.game_state === 'active' && !s.busy);
  return (
    <Container size="xl" py="xl">
      <PageLayout
        title="Tech Startup Tycoon"
        testId="main-menu"
        actions={
          <Group gap="sm">
            <Button
              component={Link}
              to="/achievements"
              variant="default"
              size="md"
              h={44}
              data-testid="achievements-link"
            >
              Achievements{achievements ? ` ${achievements.earned}/${achievements.total}` : ''}
            </Button>
            <Button
              component={Link}
              to="/scenarios"
              variant="default"
              size="md"
              h={44}
              data-testid="scenarios-link"
            >
              Scenarios
            </Button>
            <Button
              component={Link}
              to="/editor"
              variant="default"
              size="md"
              h={44}
              data-testid="scenario-editor-link"
            >
              Scenario editor
            </Button>
            <Button
              component={Link}
              to="/mods"
              variant="default"
              size="md"
              h={44}
              data-testid="data-editor-link"
            >
              Data editor
            </Button>
            <Button
              component={Link}
              to="/new"
              size="md"
              h={44}
              variant={last ? 'default' : 'filled'}
              data-testid="new-game"
            >
              New game
            </Button>
            {last && (
              <Button
                component={Link}
                to={`/game/${last.save_id}`}
                size="md"
                h={44}
                data-testid="continue-last"
                title={`Last played ${formatWhen(last.last_played)}`}
              >
                Continue {last.display_name}
              </Button>
            )}
          </Group>
        }
      >
        <Panel title="Saves">
          <SavesManager />
        </Panel>
      </PageLayout>
    </Container>
  );
}
