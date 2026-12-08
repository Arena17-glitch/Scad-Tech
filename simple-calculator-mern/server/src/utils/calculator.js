import { AppError } from './AppError.js';

const MAX_EXPRESSION_LENGTH = 200;

const SYMBOL_MAP = {
  '×': '*',
  '÷': '/',
  '−': '-',
  '–': '-',
};

/**
 * Normalize display symbols and whitespace in an arithmetic expression.
 */
export function normalizeExpression(raw) {
  if (typeof raw !== 'string') {
    throw new AppError('Expression must be a string', 400);
  }

  const replaced = raw
    .trim()
    .replace(/[×÷−–]/g, (ch) => SYMBOL_MAP[ch])
    .replace(/\s+/g, ' ');

  if (!replaced) {
    throw new AppError('Expression is required', 400);
  }

  if (replaced.length > MAX_EXPRESSION_LENGTH) {
    throw new AppError(`Expression cannot exceed ${MAX_EXPRESSION_LENGTH} characters`, 400);
  }

  return replaced;
}

function tokenize(expression) {
  const tokens = [];
  let i = 0;

  while (i < expression.length) {
    const ch = expression[i];

    if (ch === ' ') {
      i += 1;
      continue;
    }

    if ((ch >= '0' && ch <= '9') || ch === '.') {
      let numStr = '';
      let dotCount = 0;

      while (i < expression.length) {
        const cur = expression[i];
        if (cur >= '0' && cur <= '9') {
          numStr += cur;
          i += 1;
        } else if (cur === '.') {
          dotCount += 1;
          if (dotCount > 1) {
            throw new AppError('Invalid number format in expression', 400);
          }
          numStr += cur;
          i += 1;
        } else {
          break;
        }
      }

      if (numStr === '.') {
        throw new AppError('Invalid number format in expression', 400);
      }

      const value = Number(numStr);
      if (!Number.isFinite(value)) {
        throw new AppError('Number is out of range', 400);
      }

      tokens.push({ type: 'number', value });
      continue;
    }

    if ('+-*/%()'.includes(ch)) {
      tokens.push({ type: 'operator', value: ch });
      i += 1;
      continue;
    }

    throw new AppError(`Unsupported character "${ch}" in expression`, 400);
  }

  return tokens;
}

/**
 * Safely parse and evaluate an arithmetic expression (+, -, *, /, %, unary +/-, parentheses).
 * Throws AppError(400) on malformed syntax, division by zero, or overflow.
 */
export function evaluateExpression(rawExpression) {
  const normalizedExpression = normalizeExpression(rawExpression);
  const tokens = tokenize(normalizedExpression);

  if (tokens.length === 0) {
    throw new AppError('Expression is required', 400);
  }

  let pos = 0;

  function peek() {
    return tokens[pos];
  }

  function consume() {
    const tok = tokens[pos];
    pos += 1;
    return tok;
  }

  function parseExpression() {
    let left = parseTerm();

    while (peek()?.type === 'operator' && (peek().value === '+' || peek().value === '-')) {
      const op = consume().value;
      const right = parseTerm();
      left = op === '+' ? left + right : left - right;
    }

    return left;
  }

  function parseTerm() {
    let left = parseUnary();

    while (peek()?.type === 'operator' && (peek().value === '*' || peek().value === '/')) {
      const op = consume().value;
      const right = parseUnary();
      if (op === '/') {
        if (right === 0) {
          throw new AppError('Cannot divide by zero', 400);
        }
        left = left / right;
      } else {
        left = left * right;
      }
    }

    return left;
  }

  function parseUnary() {
    if (peek()?.type === 'operator' && (peek().value === '+' || peek().value === '-')) {
      const op = consume().value;
      const operand = parseUnary();
      return op === '-' ? -operand : operand;
    }
    return parsePostfix();
  }

  function parsePostfix() {
    let value = parsePrimary();
    while (peek()?.type === 'operator' && peek().value === '%') {
      consume();
      value = value / 100;
    }
    return value;
  }

  function parsePrimary() {
    const tok = peek();
    if (!tok) {
      throw new AppError('Unexpected end of expression', 400);
    }

    if (tok.type === 'number') {
      consume();
      return tok.value;
    }

    if (tok.type === 'operator' && tok.value === '(') {
      consume();
      const value = parseExpression();
      const closing = peek();
      if (!closing || closing.type !== 'operator' || closing.value !== ')') {
        throw new AppError('Mismatched parentheses in expression', 400);
      }
      consume();
      return value;
    }

    throw new AppError('Invalid expression syntax', 400);
  }

  const rawResult = parseExpression();

  if (pos < tokens.length) {
    throw new AppError('Invalid expression syntax', 400);
  }

  if (!Number.isFinite(rawResult)) {
    throw new AppError('Result is out of range', 400);
  }

  const rounded = Number(rawResult.toPrecision(15));
  const numericResult = Object.is(rounded, -0) ? 0 : rounded;

  return {
    normalizedExpression,
    numericResult,
    result: String(numericResult),
  };
}
