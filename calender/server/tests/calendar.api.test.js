import { after, before, describe, it } from 'node:test';
import assert from 'node:assert/strict';

process.env.NODE_ENV = 'test';
process.env.MONGO_URI =
  process.env.TEST_MONGO_URI || 'mongodb://127.0.0.1:27017/mern_calendar_test';

const { default: app } = await import('../src/app.js');
const { connectDB, disconnectDB } = await import('../src/config/db.js');
const { ClockState } = await import('../src/models/ClockState.js');

let server;
let baseUrl;

describe('Calendar API (/api/v1/calendar)', () => {
  before(async () => {
    await connectDB();
    await ClockState.deleteMany({});
    server = app.listen(0);
    const { port } = server.address();
    baseUrl = `http://127.0.0.1:${port}/api/v1/calendar`;
  });

  after(async () => {
    await ClockState.deleteMany({});
    if (server) {
      await new Promise((resolve) => server.close(resolve));
    }
    await disconnectDB();
  });

  it('returns initial zero-offset state', async () => {
    const res = await fetch(`${baseUrl}/state`);
    assert.equal(res.status, 200);
    const body = await res.json();
    assert.equal(body.success, true);
    assert.equal(body.data.offsetSeconds, 0);
    assert.ok(body.data.adjustedNow);
    assert.deepEqual(body.data.history, []);
  });

  it('adds positive and negative seconds and shifts adjustedNow', async () => {
    const addDay = await fetch(`${baseUrl}/add-seconds`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ seconds: '86400' }),
    });
    assert.equal(addDay.status, 200);
    const dayBody = await addDay.json();
    assert.equal(dayBody.data.offsetSeconds, 86400);

    const diffMs =
      new Date(dayBody.data.adjustedNow).getTime() -
      new Date(dayBody.data.serverNow).getTime();
    assert.equal(Math.round(diffMs / 1000), 86400);

    const subtractHour = await fetch(`${baseUrl}/add-seconds`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ seconds: -3600 }),
    });
    assert.equal(subtractHour.status, 200);
    const hourBody = await subtractHour.json();
    assert.equal(hourBody.data.offsetSeconds, 82800);
    assert.equal(hourBody.data.history.length, 2);
  });

  it('rejects non-integer seconds input with 400', async () => {
    const res = await fetch(`${baseUrl}/add-seconds`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ seconds: '12.5' }),
    });
    assert.equal(res.status, 400);
    const body = await res.json();
    assert.equal(body.success, false);
  });

  it('resets clock offset to 0 and clears history', async () => {
    const resetRes = await fetch(`${baseUrl}/reset`, { method: 'POST' });
    assert.equal(resetRes.status, 200);
    const resetBody = await resetRes.json();
    assert.equal(resetBody.data.offsetSeconds, 0);

    const clearRes = await fetch(`${baseUrl}/history`, { method: 'DELETE' });
    assert.equal(clearRes.status, 200);
    const clearBody = await clearRes.json();
    assert.deepEqual(clearBody.data.history, []);
  });
});

