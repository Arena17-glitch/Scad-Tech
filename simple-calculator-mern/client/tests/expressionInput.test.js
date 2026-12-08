import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import {
  appendDigitOrDot,
  appendOperator,
  formatExpression,
  toggleSign,
} from '../src/utils/expressionInput.js';

describe('expressionInput helpers', () => {
  it('formats operators for display', () => {
    assert.equal(formatExpression('12*3/4-5+6'), '12 × 3 ÷ 4 − 5 + 6');
    assert.equal(formatExpression('-5+3'), '−5 + 3');
  });

  it('prevents multiple decimals in the same number segment', () => {
    let expr = appendDigitOrDot('', '.', false);
    assert.equal(expr, '0.');
    expr = appendDigitOrDot(expr, '5', false);
    assert.equal(expr, '0.5');
    expr = appendDigitOrDot(expr, '.', false);
    assert.equal(expr, '0.5');
    expr = appendOperator(expr, '+');
    expr = appendDigitOrDot(expr, '.', false);
    assert.equal(expr, '0.5+0.');
  });

  it('resets expression on digit input after evaluation', () => {
    assert.equal(appendDigitOrDot('42', '7', true), '7');
    assert.equal(appendDigitOrDot('42', '.', true), '0.');
  });

  it('replaces trailing binary operators', () => {
    assert.equal(appendOperator('12+', '*'), '12*');
    assert.equal(appendOperator('', '+'), '0+');
    assert.equal(appendOperator('', '-'), '-');
  });

  it('toggles sign of the trailing number', () => {
    assert.equal(toggleSign('25'), '-25');
    assert.equal(toggleSign('-25'), '25');
    assert.equal(toggleSign('10+5'), '10+(-5)');
    assert.equal(toggleSign('10+(-5)'), '10+5');
  });
});
