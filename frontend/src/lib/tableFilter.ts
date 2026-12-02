// M64: the shared table's filter box (docs/ui/components.md). Display only: it hides rows that
// do not match what the player typed; it never changes a value.

/** A cell value as the filter reads it: strings and numbers as text, anything else as nothing. */
export function filterText(value: unknown): string {
  if (typeof value === 'string') return value.toLowerCase();
  if (typeof value === 'number' && Number.isFinite(value)) return String(value);
  return '';
}

/** The words of a query, lower-cased; an empty query has none. */
export function queryWords(query: string): string[] {
  return query.toLowerCase().split(/\s+/).filter(Boolean);
}

/** Whether a row's searchable texts contain every word of the query (any text, any order). */
export function rowMatches(texts: readonly string[], words: readonly string[]): boolean {
  if (words.length === 0) return true;
  return words.every((w) => texts.some((t) => t.includes(w)));
}
