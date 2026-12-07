export const WEEKDAY_NAMES = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

export const MONTH_NAMES = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

export const MAX_OFFSET_SECONDS = 3_153_600_000;

/**
 * Build a 6x7 (42-day) calendar grid for a given year and 0-based month.
 */
export function buildMonthGrid(year, month) {
  const firstDayOfMonth = new Date(year, month, 1);
  const startDayOfWeek = firstDayOfMonth.getDay();
  const gridStart = new Date(year, month, 1 - startDayOfWeek);

  const cells = [];
  for (let i = 0; i < 42; i += 1) {
    const cellDate = new Date(
      gridStart.getFullYear(),
      gridStart.getMonth(),
      gridStart.getDate() + i
    );
    cells.push({
      date: cellDate,
      year: cellDate.getFullYear(),
      month: cellDate.getMonth(),
      day: cellDate.getDate(),
      isCurrentMonth: cellDate.getFullYear() === year && cellDate.getMonth() === month,
    });
  }
  return cells;
}

export function isSameDay(a, b) {
  if (!a || !b) return false;
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

/**
 * Format an integer second offset into a concise human-readable duration.
 */
export function formatOffsetHuman(offsetSeconds) {
  if (!offsetSeconds) return '0s (Real-time)';

  const sign = offsetSeconds > 0 ? '+' : '-';
  let remaining = Math.abs(offsetSeconds);

  const days = Math.floor(remaining / 86400);
  remaining %= 86400;
  const hours = Math.floor(remaining / 3600);
  remaining %= 3600;
  const minutes = Math.floor(remaining / 60);
  const seconds = remaining % 60;

  const parts = [];
  if (days > 0) parts.push(`${days}d`);
  if (hours > 0) parts.push(`${hours}h`);
  if (minutes > 0) parts.push(`${minutes}m`);
  if (seconds > 0 || parts.length === 0) parts.push(`${seconds}s`);

  return `${sign}${parts.join(' ')}`;
}

/**
 * Parse a text-box input string representing integer seconds.
 */
export function parseSecondsInput(raw) {
  const trimmed = raw.trim();
  if (!trimmed) {
    return { valid: false, value: null, error: 'Enter a number of seconds.' };
  }
  if (!/^[+-]?\d+$/.test(trimmed)) {
    return {
      valid: false,
      value: null,
      error: 'Please enter a valid whole number (e.g. 60, 3600, -120).',
    };
  }
  const value = Number(trimmed);
  if (!Number.isSafeInteger(value) || Math.abs(value) > MAX_OFFSET_SECONDS) {
    return {
      valid: false,
      value: null,
      error: `Value must be between -${MAX_OFFSET_SECONDS.toLocaleString()} and ${MAX_OFFSET_SECONDS.toLocaleString()} seconds.`,
    };
  }
  return { valid: true, value, error: '' };
}

export function formatClockTime(date, use24Hour = false) {
  return date.toLocaleTimeString(undefined, {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: !use24Hour,
  });
}

export function formatFullDate(date) {
  return date.toLocaleDateString(undefined, {
    weekday: 'long',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  });
}

export function formatShortDateTime(date) {
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

