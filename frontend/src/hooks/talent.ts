// TanStack Query hooks for the talent pipeline (M70, formulas.md 69): the Scouting, Shortlist,
// Universities and Training screens read one view and act through one route. No game values are
// computed here.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, type Schemas } from '../api/client';
import { unwrap, useInvalidateSave } from './api';

export type Talent = Schemas['TalentScreenOut'];
export type Scout = Schemas['TalentScoutOut'];
export type Prospect = Schemas['ProspectOut'];
export type Report = Schemas['ScoutReportOut'];
export type University = Schemas['UniversityOut'];
export type Course = Schemas['CourseOut'];
export type Budget = Schemas['BudgetOut'];
export type TalentAction = Schemas['TalentActionIn'];

const path = (saveId: string) => ({ params: { path: { save_id: saveId } } });

export function useTalent(saveId: string) {
  return useQuery({
    queryKey: ['saves', saveId, 'talent'],
    queryFn: async () => unwrap(await api.GET('/api/saves/{save_id}/talent', path(saveId))),
    enabled: saveId !== '',
  });
}

export function useTalentAction(saveId: string) {
  const client = useQueryClient();
  const invalidate = useInvalidateSave(saveId);
  return useMutation({
    mutationFn: async (body: TalentAction) =>
      unwrap(await api.POST('/api/saves/{save_id}/talent/actions', { ...path(saveId), body })),
    onSuccess: (data) => {
      client.setQueryData(['saves', saveId, 'talent'], data);
      void invalidate();
    },
  });
}
