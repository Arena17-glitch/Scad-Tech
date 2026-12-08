import mongoose from 'mongoose';

const calculationSchema = new mongoose.Schema(
  {
    expression: {
      type: String,
      required: true,
      trim: true,
      maxlength: 200,
    },
    result: {
      type: String,
      required: true,
      trim: true,
      maxlength: 100,
    },
    numericResult: {
      type: Number,
      required: true,
    },
    owner: {
      type: mongoose.Schema.Types.ObjectId,
      ref: 'User',
      default: null,
      index: true,
    },
  },
  { timestamps: true }
);

export const Calculation = mongoose.model('Calculation', calculationSchema);
