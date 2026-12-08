import { AppError } from '../utils/AppError.js';

/**
 * Validate req.body, req.query, and req.params against a Zod schema.
 */
export const validate = (schema) => (req, _res, next) => {
  const result = schema.safeParse({
    body: req.body,
    query: req.query,
    params: req.params,
  });

  if (!result.success) {
    const details = result.error.issues
      .map((issue) => `${issue.path.join('.')}: ${issue.message}`)
      .join('; ');
    return next(new AppError(details, 400));
  }

  req.validated = result.data;
  next();
};

