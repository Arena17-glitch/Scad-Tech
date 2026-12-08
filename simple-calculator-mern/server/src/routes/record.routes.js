import { Router } from 'express';
import { listDatabaseRecords } from '../controllers/record.controller.js';

const router = Router();

router.get('/', listDatabaseRecords);

export default router;
