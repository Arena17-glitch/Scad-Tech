import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { AppError } from '../src/utils/AppError.js';

describe('AppError', () => {
  it('stores message and statusCode', () => {
    const err = new AppError('Not found', 404);
    assert.equal(err.message, 'Not found');
    assert.equal(err.statusCode, 404);
    assert.equal(err.isOperational, true);
  });
});

