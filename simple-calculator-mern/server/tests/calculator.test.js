import { after, before, describe, it } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { evaluateExpression } from '../src/utils/calculator.js';
import { AppError } from '../src/utils/AppError.js';

describe('evaluateExpression', () => {
  it('evaluates basic arithmetic operations with precedence', () => {
    assert.equal(evaluateExpression('2 + 3 * 4').numericResult, 14);
    assert.equal(evaluateExpression('(2 + 3) * 4').numericResult, 20);
    assert.equal(evaluateExpression('15 / 4').numericResult, 3.75);
    assert.equal(evaluateExpression('10 - 18').numericResult, -8);
  });

  it('normalizes display operators (×, ÷, −)', () => {
    const res = evaluateExpression('12 × 5 ÷ 3 − 2');
    assert.equal(res.normalizedExpression, '12 * 5 / 3 - 2');
    assert.equal(res.numericResult, 18);
    assert.equal(res.result, '18');
  });

  it('handles unary signs and postfix percentage', () => {
    assert.equal(evaluateExpression('-5 + 12').numericResult, 7);
    assert.equal(evaluateExpression('5 * -3').numericResult, -15);
    assert.equal(evaluateExpression('50%').numericResult, 0.5);
    assert.equal(evaluateExpression('200 * 15%').numericResult, 30);
    assert.equal(evaluateExpression('(100 + 50)%').numericResult, 1.5);
  });

  it('cleans up floating-point inaccuracies and negative zero', () => {
    assert.equal(evaluateExpression('0.1 + 0.2').result, '0.3');
    assert.equal(evaluateExpression('-0').result, '0');
    assert.equal(evaluateExpression('1000000000000 + 1').result, '1000000000001');
  });

  it('rejects division by zero and malformed expressions', () => {
    assert.throws(
      () => evaluateExpression('10 / 0'),
      (err) => err instanceof AppError && err.statusCode === 400 && /divide by zero/i.test(err.message)
    );
    assert.throws(() => evaluateExpression('   '), (err) => err instanceof AppError && err.statusCode === 400);
    assert.throws(() => evaluateExpression('(2 + 3'), (err) => err instanceof AppError && err.statusCode === 400);
    assert.throws(() => evaluateExpression('2 + abc'), (err) => err instanceof AppError && err.statusCode === 400);
    assert.throws(() => evaluateExpression('1.2.3'), (err) => err instanceof AppError && err.statusCode === 400);
    assert.throws(() => evaluateExpression('2 3'), (err) => err instanceof AppError && err.statusCode === 400);
  });
});

describe('POST /api/v1/calculations', () => {
  let server;
  let baseUrl;

  before(async () => {
    process.env.NODE_ENV = 'test';
    process.env.MONGO_URI ||= 'mongodb://127.0.0.1:27017/mern_calculator_test';
    process.env.JWT_SECRET ||= 'test_secret_key_that_is_at_least_32_characters_long';

    const { default: app } = await import('../src/app.js');
    server = http.createServer(app);
    await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
    const { port } = server.address();
    baseUrl = `http://127.0.0.1:${port}`;
  });

  after(async () => {
    if (server) {
      await new Promise((resolve) => server.close(resolve));
    }
  });

  it('evaluates a valid expression via API', async () => {
    const res = await fetch(`${baseUrl}/api/v1/calculations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ expression: '12 × (3 + 4)' }),
    });

    assert.equal(res.status, 200);
    const body = await res.json();
    assert.equal(body.success, true);
    assert.equal(body.data.calculation.result, '84');
    assert.equal(body.data.calculation.numericResult, 84);
  });

  it('returns 400 for division by zero or invalid payload', async () => {
    const divZero = await fetch(`${baseUrl}/api/v1/calculations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ expression: '5 / 0' }),
    });
    assert.equal(divZero.status, 400);
    const divBody = await divZero.json();
    assert.equal(divBody.success, false);
    assert.match(divBody.message, /divide by zero/i);

    const empty = await fetch(`${baseUrl}/api/v1/calculations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ expression: '' }),
    });
    assert.equal(empty.status, 400);
  });

  it('returns structured records payload from GET /api/v1/records', async () => {
    const res = await fetch(`${baseUrl}/api/v1/records`);
    assert.equal(res.status, 200);
    const body = await res.json();
    assert.equal(body.success, true);
    assert.equal(Array.isArray(body.data.calculations), true);
    assert.equal(Array.isArray(body.data.users), true);
  });
});
