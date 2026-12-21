import { useEffect, useRef } from 'react';

/** M71 (playtest 7, card 1): a form that opens below a long table scrolls itself into view,
 * so pressing Offer or a price does something the player can see. */
export function useScrollIntoView<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => {
    ref.current?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
  }, []);
  return ref;
}
