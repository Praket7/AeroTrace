// Hand-authored positions in local NED metres; no flight or camera images are represented.
export const comparisonFixture = {
  baseline: {config: 'Camera delay: 0 ms', outcome: 'Success (fixture)', samples: [[0, [0, 0, -3]], [1000, [1, 0, -3]], [2000, [2, 0, -3]], [3000, [3, 0, -3]]]},
  perturbed: {config: 'Camera delay: 500 ms', outcome: 'Timeout (fixture)', samples: [[0, [0, 0, -3]], [1000, [0.7, 0.4, -3]], [2000, [1.2, 1, -3]], [3000, [1.4, 1.8, -3]]]},
};

export function comparisonAt(data, baselineTime, perturbedTime) {
  const sample = (run, time) => run.samples.find(item => item[0] === time)?.[1] ?? null;
  return {baseline: sample(data.baseline, baselineTime), perturbed: sample(data.perturbed, perturbedTime)};
}

export function mountComparison(doc, data = comparisonFixture) {
  const get = id => doc.getElementById(`comparison-${id}`);
  const mode = get('mode'), baseline = get('baseline-time'), perturbed = get('perturbed-time');
  function render() {
    const shared = mode.value === 'shared';
    perturbed.disabled = shared;
    const left = Number(baseline.value), right = shared ? left : Number(perturbed.value);
    if (shared) perturbed.value = String(right);
    const values = comparisonAt(data, left, right);
    const describe = (time, value) => `${(time / 1000).toFixed(1)} s · ${value ? value.map(n => n.toFixed(1)).join(', ') + ' m' : 'No exact position sample'}`;
    get('baseline-position').textContent = describe(left, values.baseline);
    get('perturbed-position').textContent = describe(right, values.perturbed);
    get('method').textContent = shared ? 'Shared simulation time from fixture start; exact samples only.' : 'Independent simulation-time cursors; exact samples only.';
  }
  get('baseline-config').textContent = `${data.baseline.config} · ${data.baseline.outcome}`;
  get('perturbed-config').textContent = `${data.perturbed.config} · ${data.perturbed.outcome}`;
  mode.addEventListener('change', render);
  baseline.addEventListener('input', render);
  perturbed.addEventListener('input', render);
  render();
}
if (typeof document !== 'undefined') mountComparison(document);
