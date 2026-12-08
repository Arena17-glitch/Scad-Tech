import { Router } from 'express';
import { z } from 'zod';
import {
  clearCalculations,
  createCalculation,
  deleteCalculation,
  listCalculations,
} from '../controllers/calculation.controller.js';
import { optionalAuth } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';

const router = Router();

const objectIdParam = z.object({
  id: z.string().regex(/^[0-9a-fA-F]{24}$/, 'Invalid calculation ID'),
});

const createCalculationSchema = z.object({
  body: z.object({
    expression: z.string().trim().min(1, 'Expression is required').max(200),
  }),
});

const deleteCalculationSchema = z.object({
  params: objectIdParam,
});

router.use(optionalAuth);

router.get('/', listCalculations);
router.post('/', validate(createCalculationSchema), createCalculation);
router.delete('/', clearCalculations);
router.delete('/:id', validate(deleteCalculationSchema), deleteCalculation);

export default router;
