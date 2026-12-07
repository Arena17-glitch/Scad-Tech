import { Router } from 'express';
import { z } from 'zod';
import {
  addSeconds,
  clearHistory,
  getClockState,
  resetClock,
} from '../controllers/calendar.controller.js';
import { validate } from '../middleware/validate.js';
import { MAX_OFFSET_SECONDS } from '../utils/timeOffset.js';

const router = Router();

const addSecondsSchema = z.object({
  body: z.object({
    seconds: z.preprocess(
      (val) => {
        if (typeof val === 'string') {
          const trimmed = val.trim();
          if (trimmed === '' || !/^[+-]?\d+$/.test(trimmed)) return NaN;
          return Number(trimmed);
        }
        return val;
      },
      z
        .number({ invalid_type_error: 'Please enter a valid whole number of seconds' })
        .int('Seconds must be a whole integer')
        .refine(
          (n) => Math.abs(n) <= MAX_OFFSET_SECONDS,
          `Seconds must be between -${MAX_OFFSET_SECONDS} and ${MAX_OFFSET_SECONDS}`
        )
    ),
  }),
});

router.get('/state', getClockState);
router.post('/add-seconds', validate(addSecondsSchema), addSeconds);
router.post('/reset', resetClock);
router.delete('/history', clearHistory);

export default router;

