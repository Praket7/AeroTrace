export const DEMO_DURATION_MS = 36000;
export const DEMO_SPEED_PLOT_MAX_MPS = 5;

export function demoSpeedPlotY(speedMps, height) {
  return height - Math.min(Math.max(0, speedMps), DEMO_SPEED_PLOT_MAX_MPS) / DEMO_SPEED_PLOT_MAX_MPS * height * .72;
}

const clamp = (value, low, high) => Math.max(low, Math.min(high, value));
const smooth = value => { const x = clamp(value, 0, 1); return x * x * (3 - 2 * x); };

function trajectoryAt(timeMs) {
  const t = clamp(Number.isFinite(timeMs) ? timeMs : 0, 0, DEMO_DURATION_MS) / 1000;
  let phase, east = 0, north = 0, up = 0;
  if (t < 6) { phase = 'Takeoff'; up = 0.15 + 2.65 * smooth(t / 6); }
  else if (t < 15) { phase = 'Traverse'; const u = smooth((t - 6) / 9); east = 4.2 * u; north = 1.1 * Math.sin(Math.PI * u); up = 2.8; }
  else if (t < 22) { phase = 'Hover'; east = 4.2; north = 0; up = 2.8; }
  else if (t < 31) { phase = 'Return'; const u = smooth((t - 22) / 9); east = 4.2 * (1 - u); north = -0.45 * Math.sin(Math.PI * u); up = 2.8 - 0.2 * u; }
  else { phase = 'Land'; const u = smooth((t - 31) / 5); up = 2.6 * (1 - u); }
  return {timeMs: Math.round(t * 1000), phase, eastM: east, northM: north, upM: up, headingDeg: t < 15 ? 90 : t < 22 ? 90 : t < 31 ? 270 : 0};
}

export function demoVelocityAt(timeMs) {
  const current = trajectoryAt(timeMs);
  const previous = trajectoryAt(Math.max(0, current.timeMs - 100));
  return Object.freeze({eastMps:(current.eastM-previous.eastM)/.1,
    northMps:(current.northM-previous.northM)/.1,
    upMps:(current.upM-previous.upM)/.1});
}

export function demoMissionAt(timeMs) {
  const sample = trajectoryAt(timeMs), velocity = demoVelocityAt(sample.timeMs);
  return Object.freeze({...sample, velocityMps:velocity,
    speedMps:Math.hypot(velocity.eastMps, velocity.northMps, velocity.upMps)});
}

export function demoPhaseAt(timeMs) { return demoMissionAt(timeMs).phase; }
