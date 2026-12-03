// The only file that turns cents into text. The rest of the page prints what this returns.

type Options = {
  signed?: boolean;
};

/**
 * Whole cents as dollars: -60000 is "-$600.00". With `signed`, a gain carries "+", so a step
 * reads as a change. Anything that is not whole cents throws, because the report never sends one.
 */
export function formatCents(
  cents: number,
  { signed = false }: Options = {},
): string {
  if (!Number.isSafeInteger(cents)) {
    throw new Error(`${cents} is not a whole number of cents`);
  }
  const text = String(cents);
  const negative = text.startsWith("-");
  const digits = (negative ? text.slice(1) : text).padStart(3, "0");
  const dollars = digits.slice(0, -2).replace(/\B(?=(\d{3})+$)/g, ",");
  const sign = negative ? "-" : signed && cents !== 0 ? "+" : "";
  return `${sign}$${dollars}.${digits.slice(-2)}`;
}
