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
  const hasTopic = Object.hasOwn(image, 'topic');
  const hasCoordinateFrame = Object.hasOwn(image, 'coordinate_frame_id');
  if (typeof image.frame_id !== 'string' || image.frame_id.length > 128 || hasTopic !== hasCoordinateFrame || (hasTopic && (typeof image.topic !== 'string' || image.topic.length > 256 || typeof image.coordinate_frame_id !== 'string' || image.coordinate_frame_id.length > 128)) || !Number.isSafeInteger(image.source_time_ns) || image.source_time_ns < 0 || typeof image.source_clock !== 'string' || image.source_clock.length > 64) throw new Error('invalid image provenance');
  const t = value.telemetry;
  if (!t || typeof t !== 'object' || !finiteVector(t.position_m) || !finiteVector(t.velocity_m_s) || typeof t.frame !== 'string' || t.frame !== 'LOCAL_NED' || !Number.isFinite(t.source_time_ms) || t.source_time_ms < 0 || typeof t.source_clock !== 'string' || t.source_clock.length > 64) throw new Error('invalid telemetry');
  let camera_info = null;
  let camera_info_status = { status: 'unavailable', reason: 'no fresh matching Gazebo camera_info' };
  const c = value.camera_info;
  const validCameraInfo = value.camera_info_status?.status === 'live' && c && typeof c === 'object' &&
    typeof image.topic === 'string' && typeof image.coordinate_frame_id === 'string' &&
    typeof c.topic === 'string' && c.topic.startsWith('/') && c.image_topic === image.topic &&
    c.published_image_topic === image.topic && c.frame_id === image.coordinate_frame_id &&
    c.published_frame_id === image.frame_id && c.published_coordinate_frame_id === image.coordinate_frame_id &&
    c.width_px === image.width_px && c.height_px === image.height_px &&
    Array.isArray(c.k) && c.k.length === 9 && c.k.every(Number.isFinite) && c.k[0] > 0 && c.k[4] > 0 &&
    Array.isArray(c.distortion) && c.distortion.every(Number.isFinite) &&
    typeof c.arrival_utc === 'string' && Number.isFinite(Date.parse(c.arrival_utc)) &&
    Number.isInteger(c.source_width_px) && c.source_width_px > 0 && Number.isInteger(c.source_height_px) && c.source_height_px > 0;
  if (validCameraInfo) { camera_info = c; camera_info_status = { status: 'live' }; }
  else if (value.camera_info_status?.status === 'live' || value.camera_info || value.camera_info_status) {
    camera_info_status = { status: 'unavailable', reason: 'camera_info is malformed or does not match image topic, coordinate frame, and dimensions' };
  }
  return { image, telemetry: t, camera_info, camera_info_status };
}

async function readLatest(storage, now) {
  const blob = await storage.get(PATH, { access: 'private', useCache: false });
  if (!blob) return { status: 'offline' };
  const data = JSON.parse(await new Response(blob.stream).text());
  const snapshot = validateSnapshot(data);
  const age = now - Date.parse(data.received_at);
  if (!Number.isFinite(age) || age < -5000 || age > TTL_MS) return { status: 'offline' };
  const cameraAge = snapshot.camera_info ? now - Date.parse(snapshot.camera_info.arrival_utc) : Infinity;
  const cameraFresh = snapshot.camera_info && cameraAge >= 0 && cameraAge <= TTL_MS;
  return { status: 'live', received_at: data.received_at, image: snapshot.image, telemetry: snapshot.telemetry,
    camera_info: cameraFresh ? snapshot.camera_info : null,
    camera_info_status: cameraFresh ? snapshot.camera_info_status : { status: 'unavailable', reason: 'camera_info is stale' } };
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
