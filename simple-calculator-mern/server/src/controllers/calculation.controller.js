import mongoose from 'mongoose';
import { Calculation } from '../models/Calculation.js';
import { AppError } from '../utils/AppError.js';
import { asyncHandler } from '../utils/asyncHandler.js';
import { evaluateExpression } from '../utils/calculator.js';

function ownerFilter(req) {
  return req.user ? { owner: req.user._id } : { owner: null };
}

function isDatabaseConnected() {
  return mongoose.connection.readyState === 1;
}

export const listCalculations = asyncHandler(async (req, res) => {
  if (!isDatabaseConnected()) {
    return res.json({ success: true, data: { calculations: [] } });
  }

  const calculations = await Calculation.find(ownerFilter(req))
    .sort({ createdAt: -1 })
    .limit(50);

  res.json({ success: true, data: { calculations } });
});

export const createCalculation = asyncHandler(async (req, res) => {
  const { expression } = req.validated.body;
  const { normalizedExpression, result, numericResult } = evaluateExpression(expression);

  if (!isDatabaseConnected()) {
    return res.status(200).json({
      success: true,
      data: {
        saved: false,
        calculation: {
          _id: `local-${Date.now()}`,
          expression: normalizedExpression,
          result,
          numericResult,
          createdAt: new Date().toISOString(),
        },
      },
    });
  }

  const calculation = await Calculation.create({
    expression: normalizedExpression,
    result,
    numericResult,
    owner: req.user ? req.user._id : null,
  });

  res.status(201).json({
    success: true,
    data: { saved: true, calculation },
  });
});

export const deleteCalculation = asyncHandler(async (req, res) => {
  if (!isDatabaseConnected()) {
    throw new AppError('Database unavailable', 503);
  }

  const { id } = req.validated.params;
  const calculation = await Calculation.findOneAndDelete({
    _id: id,
    ...ownerFilter(req),
  });

  if (!calculation) {
    throw new AppError('Calculation not found', 404);
  }

  res.json({ success: true, message: 'Calculation deleted' });
});

export const clearCalculations = asyncHandler(async (req, res) => {
  if (!isDatabaseConnected()) {
    throw new AppError('Database unavailable', 503);
  }

  await Calculation.deleteMany(ownerFilter(req));
  res.json({ success: true, message: 'Calculation history cleared' });
});
