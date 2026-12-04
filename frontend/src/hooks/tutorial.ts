// TanStack Query hooks for M65: the tutorial's chapters, a save's chapter and coach, the
// first-unlock cards and the save's help level. Everything shown comes from the API.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, type Schemas } from '../api/client';
import { keys, unwrap } from './api';

export type Tutorial = Schemas['TutorialOut'];
export type Chapter = Schemas['ChapterOut'];
export type SaveTutorial = Schemas['TutorialSaveOut'];
export type Card = Schemas['CardOut'];
export type Cards = Schemas['CardsOut'];
export type HelpLevel = Schemas['HelpLevelIO']['level'];

const path = (saveId: string) => ({ params: { path: { save_id: saveId } } });

export function useTutorial() {
  return useQuery({
    queryKey: ['tutorial'],
    queryFn: async () => unwrap(await api.GET('/api/tutorial')),
  });
}

export function useSaveTutorial(saveId: string) {
  return useQuery({
    queryKey: [...keys.save(saveId), 'tutorial'],
    queryFn: async () => unwrap(await api.GET('/api/saves/{save_id}/tutorial', path(saveId))),
    enabled: saveId !== '',
  });
}

export function useCards(saveId: string) {
  return useQuery({
    queryKey: [...keys.save(saveId), 'cards'],
    queryFn: async () => unwrap(await api.GET('/api/saves/{save_id}/cards', path(saveId))),
    enabled: saveId !== '',
  });
}

export function useMarkCardsSeen(saveId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (cardKeys: string[]) =>
      unwrap(
        await api.POST('/api/saves/{save_id}/cards/seen', {
          ...path(saveId),
          body: { keys: cardKeys },
        }),
      ),
    onSuccess: (out) => client.setQueryData([...keys.save(saveId), 'cards'], out),
  });
}

export function useHelpLevel(saveId: string) {
  return useQuery({
    queryKey: [...keys.save(saveId), 'help-level'],
    queryFn: async () =>
      unwrap(await api.GET('/api/saves/{save_id}/help-level', path(saveId))).level,
    enabled: saveId !== '',
  });
}

export function useSetHelpLevel(saveId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (level: HelpLevel) =>
      unwrap(
        await api.PUT('/api/saves/{save_id}/help-level', { ...path(saveId), body: { level } }),
      ),
    // the level decides cards, Getting started and the coach: refetch the save's views
    onSuccess: () => client.invalidateQueries({ queryKey: keys.save(saveId) }),
  });
}
