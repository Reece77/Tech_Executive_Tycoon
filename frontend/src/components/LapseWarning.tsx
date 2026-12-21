import { Button, Group, Modal } from '@mantine/core';
import { Link } from 'react-router';
import { offerHref, type Offer } from '../lib/offers';

/** M71 (playtest 7, P1): offers that lapse at this Continue, asked about before it plays. */
export function LapseWarning({
  saveId,
  offers,
  onContinue,
  onClose,
}: {
  saveId: string;
  offers: Offer[];
  onContinue: () => void;
  onClose: () => void;
}) {
  const n = offers.length;
  return (
    <Modal
      opened
      onClose={onClose}
      title={`${n} offer${n === 1 ? '' : 's'} lapse${n === 1 ? 's' : ''} if you continue`}
      centered
    >
      <div data-testid="lapse-warning">
        <p>Unanswered, these lapse at this Continue:</p>
        <ul>
          {offers.map((o) => (
            <li key={`${o.kind}-${o.link_id ?? 0}`}>
              <Link to={offerHref(saveId, o)} onClick={onClose}>
                {o.text}
              </Link>
            </li>
          ))}
        </ul>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>
            Answer first
          </Button>
          <Button color="red" onClick={onContinue} data-testid="lapse-continue">
            Let {n === 1 ? 'it' : 'them'} lapse and continue
          </Button>
        </Group>
      </div>
    </Modal>
  );
}
