/**
 * Wrap an async Express route handler and forward rejections to next().
 */
export const asyncHandler = (fn) => (req, res, next) =>
  Promise.resolve(fn(req, res, next)).catch(next);

