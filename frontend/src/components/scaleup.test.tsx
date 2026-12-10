// M8: the scale-up display helpers and the division badge. Static markup, as in org.test.
import { MantineProvider } from '@mantine/core';
import { formatSignedPct } from '../lib/format';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { UnitKindBadge } from './OrgNode';

describe('formatSignedPct', () => {
  it('signs percentages the API computed with a true minus', () => {
    expect(formatSignedPct(5)).toBe('+5%');
    expect(formatSignedPct(-5.6)).toBe('−5.6%');
    expect(formatSignedPct(0)).toBe('+0%');
  });
});

describe('UnitKindBadge', () => {
  it('labels a division', () => {
    const html = renderToStaticMarkup(
      <MantineProvider>
        <UnitKindBadge kind="division" />
      </MantineProvider>,
    );
    expect(html).toContain('data-kind="division"');
    expect(html).toContain('>Division<');
  });
});
