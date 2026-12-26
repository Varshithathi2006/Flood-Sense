import assert from 'node:assert/strict';
import test from 'node:test';
import { BackendReadiness } from '../src/lib/api/backend-readiness.ts';

const healthy = () => new Response(JSON.stringify({status: 'ok'}), {status: 200});
const unavailable = () => new Response('Starting service', {status: 503});

test('cold start retries and shares a single readiness request', async () => {
  let now = 1000;
  let calls = 0;
  const readiness = new BackendReadiness('https://example.test', async (url) => {
    assert.equal(url, 'https://example.test/healthz');
    calls++;
    if (calls === 1) return unavailable();
    if (calls === 2) return new Response('<html>Starting</html>', {status: 200});
    return healthy();
  }, () => now, async (ms) => { now += ms; });
  const first = readiness.ensureReady();
  assert.strictEqual(first, readiness.ensureReady());
  await first;
  assert.equal(calls, 3);
  await readiness.ensureReady();
  assert.equal(calls, 3);
  now += 30_001;
  await readiness.ensureReady();
  assert.equal(calls, 4);
  readiness.invalidate();
  await readiness.ensureReady();
  assert.equal(calls, 5);
});

test('does not treat a false or missing health status as ready', async () => {
  let now = 1000;
  let calls = 0;
  const readiness = new BackendReadiness('https://example.test', async () => {
    calls++;
    return calls === 1 ? new Response(JSON.stringify({status:'unavailable'})) : healthy();
  }, () => now, async (ms) => { now += ms; });
  await readiness.ensureReady();
  assert.equal(calls, 2);
});

test('startup timeout is bounded; after a failure the next request can succeed', async () => {
  let now = 1000;
  let reachable = false;
  const readiness = new BackendReadiness('https://example.test', async () => {
    if (!reachable) throw new TypeError('Network error');
    return healthy();
  }, () => now, async (ms) => { now += ms; });
  await assert.rejects(readiness.ensureReady(), /150 seconds/);
  assert.equal(now, 151000);
  reachable = true;
  await readiness.ensureReady();
});
