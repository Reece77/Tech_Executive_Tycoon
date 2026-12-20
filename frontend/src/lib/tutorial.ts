import type { components } from '../api/schema';
import { GUIDES } from './guides';

type Step = components['schemas']['TutorialStepOut'];

/** M71: the route where a tutorial step is done: its own path, else its system's screen. */
export function stepPath(step: Pick<Step, 'path' | 'screen'>): string {
  return step.path ?? GUIDES[step.screen]?.path ?? step.screen;
}
