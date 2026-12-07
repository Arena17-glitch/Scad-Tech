import mongoose from 'mongoose';
import { Calculation } from '../models/Calculation.js';
import { User } from '../models/User.js';
import { asyncHandler } from '../utils/asyncHandler.js';

export const listDatabaseRecords = asyncHandler(async (_req, res) => {
  if (mongoose.connection.readyState !== 1) {
    return res.json({
      success: true,
      data: {
        connected: false,
        database: null,
        calculations: [],
        users: [],
      },
    });
  }

  const [calculations, users] = await Promise.all([
    Calculation.find()
      .populate('owner', 'name email')
      .sort({ createdAt: -1 })
      .lean(),
    User.find()
      .select('_id name email role createdAt updatedAt')
      .sort({ createdAt: -1 })
      .lean(),
  ]);

  res.json({
    success: true,
    data: {
      connected: true,
      database: mongoose.connection.name,
      calculations,
      users,
    },
  });
});
