function el(id) { return document.getElementById(id); }
function startHostedLive() {
  const stage = el('native-live-stage');
  const badge = el('native-live-badge');
  const message = el('native-live-message');
  const image = el('hosted-live-image');
  const inspector = el('native-live-inspector');
  const arrivalLabel = el('hosted-live-arrival-label');
  if (arrivalLabel?.firstChild) arrivalLabel.firstChild.textContent = 'Server receipt time · UTC ';
  const preview = el('native-preview-toggle');
  const positionToggle = el('native-position-toggle');
  const positionWrap = el('native-position-wrap');
  let active = false, positionView = null, showPosition = false;
  let streamOnline = false;
  if (preview) preview.hidden = true;
  positionToggle?.addEventListener('click', async () => {
    showPosition = !showPosition;
    positionToggle.setAttribute('aria-pressed', String(showPosition));
    positionToggle.textContent = showPosition ? 'Show live Gazebo camera' : 'Show 3D position';
    if (showPosition) {
      if (!positionView) {
        const module = await import('./native-position.mjs');
        positionView = module.createPositionView(el('native-position-canvas'), positionWrap);
      }
      positionWrap.hidden = false;
      image.hidden = true;
      message.hidden = true;
      positionView.setActive(true);
    } else {
      positionView?.setActive(false);
      positionWrap.hidden = true;
      image.hidden = !streamOnline;
      message.hidden = streamOnline;
    }
  });
  async function poll() {
    if (active) return;
    active = true;
    try {
      const response = await fetch('/api/live', { cache: 'no-store' });
      const data = await response.json();
      if (!response.ok || data.status !== 'live') throw new Error('offline');
      image.src = `data:image/jpeg;base64,${data.image.base64}`;
      image.hidden = false; message.hidden = true; stage.hidden = false; inspector.hidden = false;
      badge.textContent = 'LIVE';
      el('native-live-topic').textContent = 'Published Gazebo camera';
      el('native-live-frame').textContent = data.image.frame_id || '(not supplied)';
      el('native-live-clock').textContent = `${data.image.source_time_ns} ns · ${data.image.source_clock}`;
      el('native-live-arrival').textContent = data.received_at;
      const calibration = el('hosted-camera-calibration');
      const cameraInfo = data.camera_info;
      if (calibration) {
        if (cameraInfo && data.camera_info_status?.status === 'live' && cameraInfo.width_px === data.image.width_px && cameraInfo.height_px === data.image.height_px && cameraInfo.frame_id === data.image.frame_id) {
          const k = cameraInfo.k;
          calibration.textContent = `Camera intrinsics · fresh matching Gazebo camera_info · ${cameraInfo.width_px} × ${cameraInfo.height_px} px · fx ${k[0].toFixed(2)} px · fy ${k[4].toFixed(2)} px · cx ${k[2].toFixed(2)} px · cy ${k[5].toFixed(2)} px · distortion [${cameraInfo.distortion.join(', ')}] · topic ${cameraInfo.topic} · frame ${cameraInfo.frame_id} · received ${cameraInfo.arrival_utc} UTC · source ${cameraInfo.provenance}`;
        } else calibration.textContent = `Camera intrinsics unavailable · ${data.camera_info_status?.reason || 'no fresh matching Gazebo camera_info'}`;
        const registration = el('hosted-world-registration');
        if (registration) registration.textContent = 'World registration unavailable · camera intrinsics do not register Gazebo world coordinates to PX4 local NED';
      }
      const t = data.telemetry;
      const validPosition = Array.isArray(t?.position_m) && t.position_m.length === 3 && t.position_m.every(Number.isFinite);
      positionView?.update(validPosition ? t.position_m : null, validPosition ? 'live' : 'unavailable');
      const fmt = v => v.map(n => Number(n).toFixed(3)).join(', ');
      el('native-position-main').textContent = fmt(t.position_m);
      el('native-velocity-main').textContent = fmt(t.velocity_m_s);
      el('native-speed-main').textContent = Math.hypot(...t.velocity_m_s).toFixed(3);
      el('native-clock-main').textContent = `${t.source_time_ms} ms · ${t.source_clock}`;
      el('native-arrival-main').textContent = data.received_at;
      el('native-telemetry-status').textContent = 'LIVE';
      streamOnline = true;
      image.hidden = showPosition;
    } catch {
      streamOnline = false;
      image.hidden = true; image.removeAttribute('src'); message.hidden = false;
      message.textContent = 'Hosted live stream offline · no recent simulator snapshot';
      stage.hidden = false; inspector.hidden = false; badge.textContent = 'OFFLINE';
      el('native-telemetry-status').textContent = 'offline';
      if (el('hosted-camera-calibration')) el('hosted-camera-calibration').textContent = 'Camera intrinsics unavailable · hosted live snapshot is offline';
      if (el('hosted-world-registration')) el('hosted-world-registration').textContent = 'World registration unavailable · hosted live snapshot is offline';
      positionView?.update(null, 'offline');
      for (const id of ['native-position-main', 'native-velocity-main', 'native-speed-main', 'native-clock-main', 'native-arrival-main']) el(id).textContent = '—';
      if (!showPosition) message.hidden = false;
    } finally { active = false; }
  }
  document.body.classList.add('native-live-mode', 'hosted-live-mode');
  if (el('studio-view-label')) el('studio-view-label').textContent = 'Hosted simulator snapshot';
  poll(); setInterval(poll, 2000);
}
const mode = new URL(location.href).searchParams.get('live');
const experience = new URL(location.href).searchParams.get('mode');
if (mode === 'preview') {
  const cta = el('studio-preview-cta');
  const links = el('studio-preview-links');
  if (cta) cta.hidden = true;
  if (links) links.hidden = false;
}
if (mode === 'enabled' || (mode !== 'preview' && experience !== 'demo' && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1' && location.hostname !== '::1' && location.protocol === 'https:')) startHostedLive();
