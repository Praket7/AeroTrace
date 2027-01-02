import { createHash, timingSafeEqual } from 'node:crypto';
import { get, put } from '@vercel/blob';

const PATH = 'live/latest.json';
const MAX_BODY = 1024 * 1024;
const TTL_MS = 15_000;

function equalSecret(a, b) {
  const left = createHash('sha256').update(String(a ?? '')).digest();
  const right = createHash('sha256').update(String(b ?? '')).digest();
  return String(a ?? '').length > 0 && timingSafeEqual(left, right);
}

function finiteVector(value, n = 3) {
  return Array.isArray(value) && value.length === n && value.every(x => Number.isFinite(x) && Math.abs(x) < 1e7);
}

export function validateSnapshot(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('invalid snapshot');
  const image = value.image;
  if (!image || typeof image !== 'object' || image.mime !== 'image/jpeg' || typeof image.base64 !== 'string' ||
      image.base64.length > 950_000 || !/^[A-Za-z0-9+/]+={0,2}$/.test(image.base64)) throw new Error('invalid image');
  const bytes = Buffer.from(image.base64, 'base64');
  if (!bytes.length || bytes.length > 700_000 || bytes.toString('base64') !== image.base64 || bytes[0] !== 0xff || bytes[1] !== 0xd8 || bytes.at(-2) !== 0xff || bytes.at(-1) !== 0xd9) throw new Error('invalid jpeg');
  if (!Number.isInteger(image.width_px) || !Number.isInteger(image.height_px) || image.width_px < 1 || image.height_px < 1 || image.width_px > 960 || image.height_px > 960) throw new Error('invalid image dimensions');
  if (typeof image.frame_id !== 'string' || image.frame_id.length > 128 || !Number.isSafeInteger(image.source_time_ns) || image.source_time_ns < 0 || typeof image.source_clock !== 'string' || image.source_clock.length > 64) throw new Error('invalid image provenance');
  const t = value.telemetry;
  if (!t || typeof t !== 'object' || !finiteVector(t.position_m) || !finiteVector(t.velocity_m_s) || typeof t.frame !== 'string' || t.frame !== 'LOCAL_NED' || !Number.isFinite(t.source_time_ms) || t.source_time_ms < 0 || typeof t.source_clock !== 'string' || t.source_clock.length > 64) throw new Error('invalid telemetry');
  return { image, telemetry: t };
}

async function readLatest(storage, now) {
  const blob = await storage.get(PATH, { access: 'private', useCache: false });
  if (!blob) return { status: 'offline' };
  const data = JSON.parse(await new Response(blob.stream).text());
  const snapshot = validateSnapshot(data);
  const age = now - Date.parse(data.received_at);
  if (!Number.isFinite(age) || age < -5000 || age > TTL_MS) return { status: 'offline' };
  return { status: 'live', received_at: data.received_at, image: snapshot.image, telemetry: snapshot.telemetry };
}

export function createHandler({ storage = { put, get }, env = process.env, now = () => Date.now() } = {}) {
  return async function handler(req, res) {
    res.setHeader('Cache-Control', 'no-store, max-age=0');
    res.setHeader('X-Content-Type-Options', 'nosniff');
    if (req.method === 'GET') {
      try { return res.status(200).json(await readLatest(storage, now())); }
      catch { return res.status(200).json({ status: 'offline' }); }
    }
    if (req.method !== 'POST') { res.setHeader('Allow', 'GET, POST'); return res.status(405).json({ error: 'method_not_allowed' }); }
    const auth = req.headers.authorization ?? '';
    const expected = env.AEROTRACE_INGEST_KEY;
    if (!expected || !auth.startsWith('Bearer ') || !equalSecret(auth.slice(7), expected)) return res.status(401).json({ error: 'unauthorized' });
    const declared = Number(req.headers['content-length']);
    if (Number.isFinite(declared) && declared > MAX_BODY) return res.status(413).json({ error: 'body_too_large' });
    let raw = '';
    try {
      for await (const chunk of req) { raw += chunk; if (Buffer.byteLength(raw) > MAX_BODY) return res.status(413).json({ error: 'body_too_large' }); }
      let snapshot;
      try { snapshot = validateSnapshot(JSON.parse(raw)); }
      catch { return res.status(400).json({ error: 'invalid_snapshot' }); }
      const record = { ...snapshot, received_at: new Date(now()).toISOString() };
      try { await storage.put(PATH, JSON.stringify(record), { access: 'private', allowOverwrite: true, contentType: 'application/json' }); }
      catch { return res.status(503).json({ error: 'storage_unavailable' }); }
      return res.status(202).json({ accepted: true, received_at: record.received_at });
    } catch { return res.status(400).json({ error: 'invalid_snapshot' }); }
  };
}

export default createHandler();
