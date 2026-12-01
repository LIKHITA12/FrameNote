/**
 * Read a time typed by a person: "2:04", "1:02:30", "124" (seconds) or "124s".
 * Returns whole seconds, or null when it isn't a valid time.
 */
export function parseClock(input: string): number | null {
  const text = input.trim().toLowerCase().replace(/s$/, "");
  if (!text) return null;
  if (/^\d+$/.test(text)) return Number(text);
  const parts = text.split(":");
  if (parts.length < 2 || parts.length > 3 || parts.some((part) => !/^\d+$/.test(part))) return null;
  const numbers = parts.map(Number);
  // Minutes and seconds after the first part must be 0-59 ("1:75" is a typo, not 2:15).
  if (numbers.slice(1).some((value) => value > 59)) return null;
  return numbers.reduce((total, value) => total * 60 + value, 0);
}
