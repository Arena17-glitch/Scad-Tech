import mongoose from 'mongoose';

const adjustmentEntrySchema = new mongoose.Schema(
  {
    deltaSeconds: {
      type: Number,
      required: true,
    },
    totalOffsetSeconds: {
      type: Number,
      required: true,
    },
    resultingIso: {
      type: String,
      required: true,
    },
    action: {
      type: String,
      enum: ['add', 'reset'],
      default: 'add',
    },
    appliedAt: {
      type: Date,
      default: Date.now,
    },
  },
  { _id: true }
);

const clockStateSchema = new mongoose.Schema(
  {
    key: {
      type: String,
      required: true,
      unique: true,
      default: 'default',
    },
    offsetSeconds: {
      type: Number,
      required: true,
      default: 0,
    },
    history: {
      type: [adjustmentEntrySchema],
      default: [],
    },
  },
  { timestamps: true }
);

export const ClockState = mongoose.model('ClockState', clockStateSchema);

