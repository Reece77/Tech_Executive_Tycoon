// Global search (M64; docs/ui/components.md): the read-only /search route behind the command
// palette. Screens are matched in the browser from lib/nav.ts; everything else comes from here.
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { api, type Schemas } from '../api/client';
import { keys, unwrap } from './api';

export type SearchResult = Schemas['GlobalSearchResultOut'];

export function useSearch(saveId: string, query: string) {
  const q = query.trim();
  return useQuery({
    queryKey: [...keys.save(saveId), 'search', q],
    queryFn: async () =>
      unwrap(
        await api.GET('/api/saves/{save_id}/search', {
          params: { path: { save_id: saveId }, query: { q, limit: 20 } },
        }),
      ),
    enabled: saveId !== '' && q.length > 0,
    staleTime: 30_000,
    placeholderData: keepPreviousData,
  });
}
