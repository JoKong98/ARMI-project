export const ROOM_FILTER_OPTIONS = [
  '301',
  '302',
  '303',
  '304',
  '305',
  '306',
  '307',
  '308',
] as const;

export type RoomFilter = 'ALL' | (typeof ROOM_FILTER_OPTIONS)[number];

export function isRoomFilter(value: string): value is RoomFilter {
  return (
    value === 'ALL' ||
    ROOM_FILTER_OPTIONS.includes(
      value as (typeof ROOM_FILTER_OPTIONS)[number],
    )
  );
}
