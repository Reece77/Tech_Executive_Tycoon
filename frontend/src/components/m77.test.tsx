// M77: the board's year, lines, requests and asks, rendered to static markup with the API's
// answers (formulas.md 71).
import { MantineProvider } from '@mantine/core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';
import { type Board } from '../hooks/api';
import { careerKeys, type UnitChemistry } from '../hooks/careers';
import { BoardRoom } from './BoardRoom';
import { ChemistryPanel } from './ChemistryTable';

const SAVE = 's';

function render(node: ReactNode, seed?: (c: QueryClient) => void): string {
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity } } });
  seed?.(client);
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MantineProvider>
        <MemoryRouter>{node}</MemoryRouter>
      </MantineProvider>
    </QueryClientProvider>,
  );
}

const REASON =
  'the board will not approve an IPO below 50 confidence, and it is at 46: it expects growth ' +
  'of at least 40% a year, and it sees 10% a year. What would change its mind: faster growth';

const REQUEST: NonNullable<Board['request']> = {
  kind: 'cut_burn',
  words: 'cut the monthly burn by 20% within 6 months, to $1.2M',
  status: 'open',
  made_label: 'May 2016',
  answer_by: 'August 2016',
  due: null,
  moves: [{ key: 'commit', label: 'Commit to part of it' }],
};

const BOARD: Board = {
  year: {
    year: 2016,
    set_label: 'January 2016',
    expectations: [
      {
        key: 'growth',
        label: 'growth of at least 40% a year',
        now: '10% a year',
        status: 'behind',
        fix: 'faster growth',
      },
      {
        key: 'milestone',
        label: 'a product launch this year',
        now: 'done',
        status: 'met',
        fix: 'launching a product',
      },
    ],
    met_last_year: 1,
    count_last_year: 3,
  },
  lines: [{ key: 'ipo', label: 'an IPO', confidence_needed: 50, status: 'under', reason: REASON }],
  request: REQUEST,
  past_requests: [],
  asks: [
    {
      key: 'ipo',
      label: 'an IPO window',
      problem: 'the board said no; ask again in 5 months',
      granted: false,
      reason: 'confidence is 46 and this needs about 47',
      asked_label: 'April 2016',
      until_label: 'October 2016',
    },
  ],
  ask_energy: 5,
  directors: [],
  average_confidence: 46,
  label: 'uneasy',
  warning_below: 40,
  removal_below: 25,
  removal_months: 3,
  votes_to_remove: 0,
  seats: 3,
  seats_by_kind: {},
  removal_possible: false,
  trend: null,
  trend_from: null,
  expected_growth: null,
  actual_growth: null,
  last_round_label: null,
  next_meeting_label: null,
  last_meeting: null,
  nominee_energy: 2,
  nominee_choices: [],
};

describe('the board room (71.1-71.3)', () => {
  const html = render(<BoardRoom saveId={SAVE} board={BOARD} />);

  it('shows the year, what is behind and what would change its mind', () => {
    expect(html).toContain('What the board expects of 2016');
    expect(html).toContain('Growth of at least 40% a year');
    expect(html).toContain('now: 10% a year');
    expect(html).toContain('What would change its mind: faster growth');
    expect(html).toContain('Last year you met 1 of 3.');
  });

  it('gives the reason of a line it is under', () => {
    expect(html).toContain('Under the line');
    expect(html).toContain('The board will not approve an IPO below 50 confidence');
  });

  it('offers every answer to a request, and its moves once', () => {
    for (const id of ['request-accept', 'request-commit', 'request-refuse']) {
      expect(html).toContain(`data-testid="${id}"`);
    }
    const argued = render(
      <BoardRoom saveId={SAVE} board={{ ...BOARD, request: { ...REQUEST, moves: [] } }} />,
    );
    expect(argued).not.toContain('request-commit');
  });

  it('shows the last answer to a question, and why it cannot be asked again yet', () => {
    expect(html).toContain('confidence is 46 and this needs about 47');
    expect(html).toContain('ask again in 5 months');
    expect(html).toMatch(/<button[^>]*disabled[^>]*data-testid="ask-ipo"/);
  });
});

describe('team chemistry (71.5)', () => {
  it('shows the effect to a tenth and the pairs that drive it', () => {
    const units: UnitChemistry[] = [
      {
        unit_id: 3,
        name: 'Core',
        members: 3,
        band: 'good',
        band_next_year: 'good',
        effect_pct: 2.3,
        effect_pct_next_year: 2.7,
        helps: [{ a_id: 1, a_name: 'Ana', b_id: 2, b_name: 'Bo', label: 'close', effect_pct: 3.3 }],
        hurts: [
          { a_id: 1, a_name: 'Ana', b_id: 4, b_name: 'Cy', label: 'strained', effect_pct: -1 },
        ],
      },
    ];
    const html = render(<ChemistryPanel saveId={SAVE} />, (c) =>
      c.setQueryData(careerKeys.chemistry(SAVE), units),
    );
    expect(html).toContain('+2.3%');
    expect(html).toContain('Ana and Bo (close, +3.3%)');
    expect(html).toContain('Ana and Cy (strained, -1.0%)');
    expect(html).toContain('chemistry-move-person');
  });
});
