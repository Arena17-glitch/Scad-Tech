const BINARY_OPS = new Set(['+', '-', '*', '/']);

const DISPLAY_MAP = {
  '*': '×',
  '/': '÷',
  '-': '−',
};

export function formatExpression(expr) {
  if (!expr) return '';
  return expr
    .replace(/\s+/g, '')
    .replace(/[*/-]/g, (ch) => DISPLAY_MAP[ch] || ch)
    .replace(/([+×÷−])/g, ' $1 ')
    .replace(/^\s−\s/, '−')
    .replace(/([+×÷−(])\s−\s/g, '$1 −')
    .trim();
}

/**
 * Append a digit or decimal point to the current raw expression.
 */
export function appendDigitOrDot(expr, char, resetOnInput) {
  const base = resetOnInput ? '' : expr;

  if (char === '.') {
    // Find current number segment after the last operator or paren
    const match = base.match(/([^+\-*/%()]+)$/);
    const currentSegment = match ? match[1] : '';
    if (currentSegment.includes('.')) {
      return base;
    }
    if (!currentSegment) {
      return `${base}0.`;
    }
    return `${base}.`;
  }

  if (base === '0') {
    return char;
  }

  if (/[+\-*/(]0$/.test(base)) {
    return `${base.slice(0, -1)}${char}`;
  }

  return `${base}${char}`;
}

/**
 * Append a binary operator (+, -, *, /), replacing a trailing operator when appropriate.
 */
export function appendOperator(expr, op) {
  if (!expr) {
    return op === '-' ? '-' : `0${op}`;
  }

  if (expr === '-') {
    return op === '-' ? '-' : expr;
  }

  const last = expr.slice(-1);
  if (BINARY_OPS.has(last)) {
    return `${expr.slice(0, -1)}${op}`;
  }

  if (last === '.') {
    return `${expr}0${op}`;
  }

  return `${expr}${op}`;
}

/**
 * Toggle the sign of the trailing number token in the expression.
 */
export function toggleSign(expr) {
  if (!expr || expr === '0') return expr;

  const match = expr.match(/^(.*?)(\(-?\d*\.?\d+\)|-?\d*\.?\d+)$/);
  if (!match) return expr;

  const prefix = match[1];
  const token = match[2];

  if (token.startsWith('(-') && token.endsWith(')')) {
    return `${prefix}${token.slice(2, -1)}`;
  }

  if (token.startsWith('-')) {
    const unsigned = token.slice(1);
    return prefix ? `${prefix}${unsigned}` : unsigned;
  }

  if (!prefix) {
    return `-${token}`;
  }

  const prevChar = prefix.slice(-1);
  if (BINARY_OPS.has(prevChar) || prevChar === '(') {
    return `${prefix}(-${token})`;
  }

  return expr;
}
