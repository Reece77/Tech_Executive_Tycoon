// TanStack Query hooks for people depth (M63, formulas.md 68): a person's career page, the
// team's chemistry and mentor pairs. The engine decides every effect; these only read what
// 68.10 shows and send the player's choices. No game values are computed here.
import { useMutation, useQuery } from '@tanstack/react-query';
import { api, type Schemas } from '../api/client';
import { unwrap, useInvalidateSave } from './api';

export type Career = Schemas['CareerOut'];
export type UnitChemistry = Schemas['UnitChemistryOut'];

export const careerKeys = {
  person: (saveId: string, personId: number) => ['saves', saveId, 'career', personId] as const,
  chemistry: (saveId: string) => ['saves', saveId, 'chemistry'] as const,
};

export function useCareer(saveId: string, personId: number) {
  return useQuery({
    queryKey: careerKeys.person(saveId, personId),
    queryFn: async () =>
      unwrap(
        await api.GET('/api/saves/{save_id}/people/{person_id}/career', {
          params: { path: { save_id: saveId, person_id: personId } },
        }),
      ),
    enabled: saveId !== '',
  });
}

export function useChemistry(saveId: string) {
  return useQuery({
    queryKey: careerKeys.chemistry(saveId),
    queryFn: async () =>
      unwrap(
        await api.GET('/api/saves/{save_id}/org/chemistry', {
          params: { path: { save_id: saveId } },
        }),
      ),
    enabled: saveId !== '',
  });
}

/** M77 (71.5): what hiring or moving a person into a unit does to chemistry. */
export function useChemistryMove(saveId: string, personId: number | null, unitId: number | null) {
  return useQuery({
    queryKey: [...careerKeys.chemistry(saveId), 'move', personId, unitId],
    queryFn: async () =>
      unwrap(
        await api.GET('/api/saves/{save_id}/org/chemistry/move', {
          params: {
            path: { save_id: saveId },
            query: { person_id: personId ?? 0, ...(unitId === null ? {} : { unit_id: unitId }) },
          },
        }),
      ),
    enabled: saveId !== '' && personId !== null,
  });
}

export function useAssignMentor(saveId: string, menteeId: number) {
  const invalidate = useInvalidateSave(saveId);
  return useMutation({
    mutationFn: async (mentorId: number) =>
      unwrap(
        await api.POST('/api/saves/{save_id}/people/{person_id}/mentor', {
          params: { path: { save_id: saveId, person_id: menteeId } },
          body: { mentor_id: mentorId },
        }),
      ),
    onSuccess: () => void invalidate(),
  });
}

export function useEndMentoring(saveId: string, menteeId: number) {
  const invalidate = useInvalidateSave(saveId);
  return useMutation({
    mutationFn: async () =>
      unwrap(
        await api.DELETE('/api/saves/{save_id}/people/{person_id}/mentor', {
          params: { path: { save_id: saveId, person_id: menteeId } },
        }),
      ),
    onSuccess: () => void invalidate(),
  });
}
