import { ClockState } from '../models/ClockState.js';
import { asyncHandler } from '../utils/asyncHandler.js';
import { computeAdjustedDate } from '../utils/timeOffset.js';

const DEFAULT_CLOCK_KEY = 'default';
const MAX_HISTORY_ENTRIES = 30;

async function getOrCreateClockState() {
  let state = await ClockState.findOne({ key: DEFAULT_CLOCK_KEY });
  if (!state) {
    state = await ClockState.create({
      key: DEFAULT_CLOCK_KEY,
      offsetSeconds: 0,
      history: [],
    });
  }
  return state;
}

function serializeClockState(state) {
  const serverNow = new Date();
  const adjustedNow = computeAdjustedDate(serverNow, state.offsetSeconds);

  return {
    offsetSeconds: state.offsetSeconds,
    serverNow: serverNow.toISOString(),
    adjustedNow: adjustedNow.toISOString(),
    history: [...state.history].reverse(),
  };
}

export const getClockState = asyncHandler(async (_req, res) => {
  const state = await getOrCreateClockState();
  res.json({
    success: true,
    data: serializeClockState(state),
  });
});

export const addSeconds = asyncHandler(async (req, res) => {
  const { seconds } = req.validated.body;
  const state = await getOrCreateClockState();

  const nextOffset = state.offsetSeconds + seconds;
  const serverNow = new Date();
  const adjustedNow = computeAdjustedDate(serverNow, nextOffset);

  state.offsetSeconds = nextOffset;
  state.history.push({
    deltaSeconds: seconds,
    totalOffsetSeconds: nextOffset,
    resultingIso: adjustedNow.toISOString(),
    action: 'add',
    appliedAt: serverNow,
  });

  if (state.history.length > MAX_HISTORY_ENTRIES) {
    state.history = state.history.slice(-MAX_HISTORY_ENTRIES);
  }

  await state.save();

  res.json({
    success: true,
    data: serializeClockState(state),
  });
});

export const resetClock = asyncHandler(async (_req, res) => {
  const state = await getOrCreateClockState();
  const serverNow = new Date();

  if (state.offsetSeconds !== 0) {
    state.history.push({
      deltaSeconds: -state.offsetSeconds,
      totalOffsetSeconds: 0,
      resultingIso: serverNow.toISOString(),
      action: 'reset',
      appliedAt: serverNow,
    });

    if (state.history.length > MAX_HISTORY_ENTRIES) {
      state.history = state.history.slice(-MAX_HISTORY_ENTRIES);
    }
  }

  state.offsetSeconds = 0;
  await state.save();

  res.json({
    success: true,
    data: serializeClockState(state),
  });
});

export const clearHistory = asyncHandler(async (_req, res) => {
  const state = await getOrCreateClockState();
  state.history = [];
  await state.save();

  res.json({
    success: true,
    data: serializeClockState(state),
  });
});

