import { AppError } from './AppError.js';

// +/- 100 years in seconds keeps JS Date well within valid timestamp bounds.
export const MAX_OFFSET_SECONDS = 3_153_600_000;

/**
 * Compute an adjusted Date by adding offsetSeconds to baseDate.
 */
export function computeAdjustedDate(baseDate, offsetSeconds) {
  if (!(baseDate instanceof Date) || Number.isNaN(baseDate.getTime())) {
    throw new AppError('Invalid base date', 400);
  }
  if (!Number.isSafeInteger(offsetSeconds)) {
    throw new AppError('Offset seconds must be a safe integer', 400);
  }
  if (Math.abs(offsetSeconds) > MAX_OFFSET_SECONDS) {
    throw new AppError(
      `Total offset cannot exceed +/-${MAX_OFFSET_SECONDS} seconds (100 years)`,
      400
    );
  }

  const adjusted = new Date(baseDate.getTime() + offsetSeconds * 1000);
  if (Number.isNaN(adjusted.getTime())) {
    throw new AppError('Resulting date is out of range', 400);
  }
  return adjusted;
}

