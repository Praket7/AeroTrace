// Hand-authored positions in local NED metres; no flight or camera images are represented.
export const comparisonFixture = {
  baseline: {id: 'baseline-fixture', clock: 'simulation elapsed · s', configKey: 'courtyard-v1 / policy-v1', config: 'Camera delay: 0 ms', outcome: 'Success (fixture)', samples: [[0, [0, 0, -3]], [1000, [1, 0, -3]], [2000, [2, 0, -3]], [3000, [3, 0, -3]]]},
  perturbed: {id: 'perturbed-fixture', clock: 'simulation elapsed · s', configKey: 'courtyard-v1 / policy-v1', config: 'Camera delay: 500 ms', outcome: 'Timeout (fixture)', samples: [[0, [0, 0, -3]], [1000, [0.7, 0.4, -3]], [2000, [1.2, 1, -3]]]},
};

export function runDurationMs(run) {
  return run.samples.reduce((end, [time]) => Math.max(end, time), 0);
}

export function comparisonAt(data, baselineTime, perturbedTime) {
  const sample = (run, time) => run.samples.find(item => item[0] === time)?.[1] ?? null;
  return {baseline: sample(data.baseline, baselineTime), perturbed: sample(data.perturbed, perturbedTime)};
}

// Arithmetic sample mean, not a time-weighted average; bounds are inclusive.
export function comparisonMetric(data, axis, startMs = 0, endMs = 3000) {
  const mean = run => {
    const values = run.samples.filter(([time, position]) => time >= startMs && time <= endMs && Number.isFinite(position?.[axis])).map(([, position]) => position[axis]);
    return {value: values.length ? values.reduce((a, b) => a + b, 0) / values.length : null, count: values.length};
  };
  const baseline = mean(data.baseline), perturbed = mean(data.perturbed);
  const relative = baseline.value === null || perturbed.value === null || baseline.value === 0 ? null : (perturbed.value - baseline.value) / Math.abs(baseline.value) * 100;
  return {baseline, perturbed, relative};
}

export function mountComparison(doc, data = comparisonFixture) {
  const get = id => doc.getElementById(`comparison-${id}`);
  const mode = get('mode'), baseline = get('baseline-time'), perturbed = get('perturbed-time');
  function render() {
    const shared = mode.value === 'shared';
    const durationA = runDurationMs(data.baseline), durationB = runDurationMs(data.perturbed);
    baseline.max = String(shared ? Math.min(durationA, durationB) : durationA);
    perturbed.max = String(shared ? Math.min(durationA, durationB) : durationB);
    baseline.value = String(Math.min(Number(baseline.value), Number(baseline.max)));
    perturbed.value = String(Math.min(Number(perturbed.value), Number(perturbed.max)));
    perturbed.disabled = shared;
    const left = Number(baseline.value), right = shared ? left : Number(perturbed.value);
    if (shared) perturbed.value = String(right);
    const values = comparisonAt(data, left, right);
    const describe = (time, value) => `${(time / 1000).toFixed(1)} s · ${value ? value.map(n => n.toFixed(1)).join(', ') + ' m' : 'No exact position sample'}`;
    get('baseline-position').textContent = describe(left, values.baseline);
    get('perturbed-position').textContent = describe(right, values.perturbed);
    const compatible = Boolean(data.baseline.configKey && data.baseline.configKey === data.perturbed.configKey);
    get('method').textContent = shared ? `Align by elapsed simulation time from each run start; exact samples only.${compatible ? '' : ' Configurations differ or are undeclared; causal comparison is unsupported.'}` : `Independent run clocks; exact samples only.${compatible ? '' : ' Configurations differ or are undeclared; causal comparison is unsupported.'}`;
  }
  get('baseline-config').textContent = `${data.baseline.config} · ${data.baseline.outcome}`;
  get('perturbed-config').textContent = `${data.perturbed.config} · ${data.perturbed.outcome}`;
  get('baseline-clock').textContent = `${data.baseline.id} · ${data.baseline.clock} · 0–${(runDurationMs(data.baseline) / 1000).toFixed(1)} s`;
  get('perturbed-clock').textContent = `${data.perturbed.id} · ${data.perturbed.clock} · 0–${(runDurationMs(data.perturbed) / 1000).toFixed(1)} s`;
  for (const [name, axis] of [['north', 0], ['east', 1]]) {
    const metric = comparisonMetric(data, axis);
    const show = item => item.value === null ? 'Unavailable (0 samples)' : `${item.value.toFixed(2)} m (${item.count} samples)`;
    get(`${name}-baseline`).textContent = show(metric.baseline);
    get(`${name}-perturbed`).textContent = show(metric.perturbed);
    get(`${name}-relative`).textContent = metric.relative === null ? 'Undefined (zero baseline or missing samples)' : `${metric.relative.toFixed(1)}%`;
  }
  mode.addEventListener('change', render);
  baseline.addEventListener('input', render);
  perturbed.addEventListener('input', render);
  render();
}
if (typeof document !== 'undefined') mountComparison(document);
