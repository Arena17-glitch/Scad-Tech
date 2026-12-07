import mongoose from "mongoose";

const calculationSchema = new mongoose.Schema({
  numbers: {
    type: [Number],
    required: true
  },
  sum: {
    type: Number,
    required: true
  },
  hexadecimal: {
    type: String,
    required: true
  }
}, {
  timestamps: true
});

const Calculation = mongoose.model("Calculation", calculationSchema);

export default Calculation;
