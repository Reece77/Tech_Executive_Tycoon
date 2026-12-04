import { Button, Modal } from '@mantine/core';
import { useState } from 'react';
import { Link } from 'react-router';
import { Explain } from '../../components/Explain';
import { useCards, useMarkCardsSeen, type Card } from '../../hooks/tutorial';
import { GUIDES } from '../../lib/guides';

// First-unlock cards (M65): in a guided game, the first time a system opens (or the first
// conversation happens) one screen says what it is, why it matters now and the first sensible
// step, with links to its Guide entry and an Explain. Shown once; Guides replays any of them.
// Every word comes from the API (backend/data/unlock_cards.yaml).

/** The card's body: shared by the modal and the Guides replay. */
export function CardBody({ saveId, card }: { saveId: string; card: Card }) {
  const guide = card.guide ? GUIDES[card.guide] : undefined;
  return (
    <div style={{ display: 'grid', gap: 10 }} data-testid={`card-${card.key}`}>
      <p style={{ margin: 0 }}>{card.what}</p>
      <div>
        <h3 className="tst-ptitle" style={{ margin: '0 0 4px' }}>
          Why it matters now
        </h3>
        <p style={{ margin: 0 }}>{card.why}</p>
        {card.reason && (
          <p className="tst-muted" style={{ margin: '4px 0 0', fontSize: 13 }}>
            It opened because {card.reason}.
          </p>
        )}
      </div>
      <div>
        <h3 className="tst-ptitle" style={{ margin: '0 0 4px' }}>
          A first step
        </h3>
        <p style={{ margin: 0 }}>{card.first_step}</p>
      </div>
      <p className="tst-muted" style={{ margin: 0, fontSize: 13 }}>
        {card.explain && (
          <>
            <Explain metric={card.explain} label={card.explain_where} />{' '}
          </>
        )}
        {card.explain_where}
      </p>
      <p style={{ margin: 0, fontSize: 13 }}>
        {card.guide && (
          <Link to={`/game/${saveId}/guide/${card.guide}`} data-testid="card-guide">
            Read the guide
          </Link>
        )}
        {guide && card.unlocked && (
          <>
            {' · '}
            <Link to={`/game/${saveId}/${guide.path}`} data-testid="card-open">
              Open {guide.title}
            </Link>
          </>
        )}
      </p>
    </div>
  );
}

/** Shows the pending cards one at a time; each is marked seen when closed. */
export function FirstUnlockCards({ saveId }: { saveId: string }) {
  const cards = useCards(saveId);
  const markSeen = useMarkCardsSeen(saveId);
  const [closed, setClosed] = useState<Set<string>>(new Set());
  const card = cards.data?.pending.find((c) => !closed.has(c.key));
  if (!card) return null;
  const close = () => {
    setClosed((cur) => new Set(cur).add(card.key));
    markSeen.mutate([card.key]);
  };
  return (
    <Modal
      opened
      onClose={close}
      title={`${card.label} is open`}
      centered
      size="lg"
      data-testid="first-unlock-card"
    >
      <CardBody saveId={saveId} card={card} />
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 16 }}>
        <Button onClick={close} data-testid="card-close">
          Got it
        </Button>
      </div>
    </Modal>
  );
}

/** Guides' replay: every card whose system is open, read again on demand. */
export function CardReplay({ saveId, cardKey }: { saveId: string; cardKey?: string }) {
  const cards = useCards(saveId);
  const [open, setOpen] = useState<string | null>(null);
  const list = (cards.data?.cards ?? []).filter(
    (c) => c.unlocked && (cardKey === undefined || c.key === cardKey),
  );
  const shown = list.find((c) => c.key === open);
  if (list.length === 0) return null;
  return (
    <>
      {cardKey === undefined ? (
        <p style={{ margin: '8px 0 0', fontSize: 13 }} data-testid="card-replays">
          <span className="tst-muted">First-unlock cards: </span>
          {list.map((c, i) => (
            <span key={c.key}>
              {i > 0 && ' · '}
              <Button
                variant="subtle"
                size="compact-xs"
                onClick={() => setOpen(c.key)}
                data-testid={`card-replay-${c.key}`}
              >
                {c.label}
              </Button>
            </span>
          ))}
        </p>
      ) : (
        <Button
          variant="subtle"
          size="compact-sm"
          onClick={() => setOpen(cardKey)}
          data-testid={`card-replay-${cardKey}`}
        >
          Show its first-unlock card again
        </Button>
      )}
      {shown && (
        <Modal opened onClose={() => setOpen(null)} title={shown.label} centered size="lg">
          <CardBody saveId={saveId} card={shown} />
        </Modal>
      )}
    </>
  );
}
