import express from "express";
import Calculation from "../models/Calculation.js";

const router = express.Router();
const ALLOWED_NUMBERS = [10, 20, 30, 40, 50];

router.post("/convert", async (req, res) => {
  try {
    const { numbers } = req.body;

    if (
      !Array.isArray(numbers) ||
      numbers.length < 2 ||
      !numbers.every(
        (number) =>
          Number.isInteger(number) &&
          ALLOWED_NUMBERS.includes(number)
      ) ||
      new Set(numbers).size !== numbers.length
    ) {
      return res.status(400).json({
        message: "Select at least two different valid numbers."
      });
    }

    const sum = numbers.reduce((total, number) => total + number, 0);
    const hexadecimal = sum.toString(16).toUpperCase();

    const calculation = await Calculation.create({
      numbers,
      sum,
      hexadecimal
    });

    return res.status(201).json({
      selectedNumbers: numbers,
      sum,
      hexadecimal,
      calculation
    });
  } catch (error) {
    console.error("Conversion error:", error);
    return res.status(500).json({
      message: "Unable to complete the conversion."
    });
  }
});

router.get("/history", async (_req, res) => {
  try {
    const history = await Calculation.find()
      .sort({ createdAt: -1 })
      .limit(50);

    return res.json(history);
  } catch (error) {
    console.error("History error:", error);
    return res.status(500).json({
      message: "Unable to fetch calculation history."
    });
  }
});

export default router;
