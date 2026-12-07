import { Router } from 'express';
import calendarRoutes from './calendar.routes.js';
import healthRoutes from './health.routes.js';

const router = Router();

router.use('/health', healthRoutes);
router.use('/calendar', calendarRoutes);

export default router;
