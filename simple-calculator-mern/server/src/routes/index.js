import { Router } from 'express';
import authRoutes from './auth.routes.js';
import calculationRoutes from './calculation.routes.js';
import healthRoutes from './health.routes.js';
import recordRoutes from './record.routes.js';

const router = Router();

router.use('/health', healthRoutes);
router.use('/auth', authRoutes);
router.use('/calculations', calculationRoutes);
router.use('/records', recordRoutes);

export default router;

