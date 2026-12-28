// TanStack Query hooks for honest scale (M78, formulas.md 72): what a capital-heavy order needs
// before it is placed, and a company's runway beside the businesses it owns with its options. No
// game values are computed here.
import { useMutation, useQuery } from '@tanstack/react-query';
import { useDebouncedValue } from '@mantine/hooks';
import { api, type Schemas } from '../api/client';
import { unwrap, useInvalidateSave } from './api';

export type ScaleOrder = Partial<Schemas['ScalePreviewIn']> &
  Pick<Schemas['ScalePreviewIn'], 'kind'>;
export type ScalePreview = Schemas['ScalePreviewOut'];
export type Runway = Schemas['RunwayOut'];
export type OwnedUnit = Schemas['OwnedUnitOut'];

const path = (saveId: string) => ({ params: { path: { save_id: saveId } } });
const PREVIEW_DEBOUNCE_MS = 250;

/** The preview of the order as the form has it; `null` while the form is not complete. Asked for
 * only once `seen`: a screen may hold several, and each plays years of a market. */
export function useScalePreview(saveId: string, order: ScaleOrder | null, seen: boolean) {
  const [asked] = useDebouncedValue(order ? JSON.stringify(order) : null, PREVIEW_DEBOUNCE_MS);
  const query = useQuery({
    queryKey: ['saves', saveId, 'scale-preview', asked],
    queryFn: async () =>
      unwrap(
        await api.POST('/api/saves/{save_id}/scale-preview', {
          ...path(saveId),
          body: JSON.parse(asked ?? '{}') as Schemas['ScalePreviewIn'],
        }),
      ),
    enabled: saveId !== '' && asked !== null && seen,
    retry: false,
  });
  return { ...query, settled: asked === (order ? JSON.stringify(order) : null) };
}

export function useRunway(saveId: string) {
  return useQuery({
    queryKey: ['saves', saveId, 'runway'],
    queryFn: async () => unwrap(await api.GET('/api/saves/{save_id}/runway', path(saveId))),
    enabled: saveId !== '',
  });
}

function useAct<B>(saveId: string, send: (body: B) => Promise<unknown>) {
  const invalidate = useInvalidateSave(saveId);
  return useMutation({ mutationFn: send, onSuccess: () => void invalidate() });
}

export function useUnitDividend(saveId: string) {
  return useAct(saveId, async (body: Schemas['UnitDividendIn']) =>
    unwrap(await api.POST('/api/saves/{save_id}/runway/dividend', { ...path(saveId), body })),
  );
}

export function useSellBankStake(saveId: string) {
  return useAct(saveId, async (body: Schemas['BankStakeIn']) =>
    unwrap(await api.POST('/api/saves/{save_id}/runway/bank-stake', { ...path(saveId), body })),
  );
}

export function useSellUnit(saveId: string) {
  return useAct(saveId, async (body: Schemas['SellUnitIn']) =>
    unwrap(await api.POST('/api/saves/{save_id}/runway/sell', { ...path(saveId), body })),
  );
}
