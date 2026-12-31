/** Small text rules used to show recorded replies and quotes. */

export interface Trimmed {
  lead: string;
  rest: string;
}

const SENTENCE_BREAK = /(?<=[.!?]["”')]?)\s+(?=["“'(]?[A-Z0-9$])/;
const LEAD_LIMIT = 150;

/** The first sentence, or the first two when both are short, and whatever follows. */
export function leadingSentences(text: string, limit = LEAD_LIMIT): Trimmed {
  const whole = text.trim();
  const [first = "", second] = whole.split(SENTENCE_BREAK);
  const both = second === undefined ? first : whole.slice(0, whole.indexOf(second) + second.length);
  const lead = both.length <= limit ? both : first;
  return { lead, rest: whole.slice(lead.length).trim() };
}

export interface Segment {
  text: string;
  differs: boolean;
}

const NUMBER = /(\$?\d+(?:[.,]\d+)*%?)/;

function numbersIn(text: string): Set<string> {
  return new Set(text.split(NUMBER).filter((_, index) => index % 2 === 1));
}

/** Splits a quote so that the numbers the other quote does not have can be emphasised. */
export function differingNumbers(quote: string, other: string): Segment[] {
  const shared = numbersIn(other);
  return quote
    .split(NUMBER)
    .map((text, index) => ({ text, differs: index % 2 === 1 && !shared.has(text) }))
    .filter((segment) => segment.text !== "");
}
