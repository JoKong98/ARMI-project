export function hasVisibleRequestText(text?: string | null): boolean {
  if (!text) return false;

  const trimmed = text.trim();

  if (!trimmed) return false;
  if (trimmed.toLowerCase() === 'no request text') return false;

  return true;
}
