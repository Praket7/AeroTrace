export function summarizeUlog(data) {
  if (!data || data.source !== 'recorded_ulog' || !Array.isArray(data.instances)
      || !Array.isArray(data.attitude_instances) || !Array.isArray(data.command_channels)) {
    throw new TypeError('Expected a privacy-filtered AeroTrace recorded_ulog JSON export');
  }
  const topics = [
    ...data.instances.map(item => ({topic: 'vehicle_local_position', instance: item.instance, samples: item.samples ?? [], missing: item.missing_fields ?? []})),
    ...data.attitude_instances.map(item => ({topic: 'vehicle_attitude', instance: item.instance, samples: item.samples ?? [], missing: item.missing_fields ?? []})),
    ...(data.command_channels ?? []).map(item => ({topic: item.topic, instance: item.instance, samples: item.samples ?? [], missing: item.missing_fields ?? []})),
  ];
  if ((data.flight_events ?? []).length) topics.push({topic: 'vehicle_status', instance: 'events', samples: data.flight_events, missing: []});
  const resets = [];
  for (const item of data.instances) {
    let previous = {};
    for (const sample of item.samples ?? []) {
      for (const [field, value] of Object.entries(sample.reset_counters ?? {})) {
        if (previous[field] !== undefined && value !== previous[field]) resets.push({topic: 'vehicle_local_position', instance: item.instance, timestamp_us: sample.timestamp_us, field, from: previous[field], to: value});
        previous[field] = value;
      }
    }
  }
  for (const item of data.attitude_instances) {
    let previous;
    for (const sample of item.samples ?? []) {
      const value = sample.reset?.quat_reset_counter;
      if (value !== undefined && previous !== undefined && value !== previous) resets.push({topic: 'vehicle_attitude', instance: item.instance, timestamp_us: sample.timestamp_us, field: 'quat_reset_counter', from: previous, to: value});
      if (value !== undefined) previous = value;
    }
  }
  return {topics, resets, warnings: data.warnings ?? [], missingData: data.missing_data ?? {}, provenance: {
    source: data.source, clock: data.clock ?? 'not declared', frame: data.frame ?? 'not declared', units: data.units ?? {},
    eventDefinition: data.event_enum_definition ?? 'not declared',
  }};
}

export function renderUlogSummary(root, data) {
  const summary = summarizeUlog(data);
  const el = (tag, text, cls) => { const node = root.ownerDocument.createElement(tag); node.textContent = text; if (cls) node.className = cls; return node; };
  root.replaceChildren();
  const provenance = summary.provenance;
  root.append(el('p', `Source: ${provenance.source} · Clock: ${provenance.clock} · Frame: ${provenance.frame}`));
  root.append(el('p', `Units: ${JSON.stringify(provenance.units)} · Event labels: ${provenance.eventDefinition}`));
  const table = el('table');
  table.innerHTML = '<thead><tr><th scope="col">Topic</th><th scope="col">Instance</th><th scope="col">Samples/events</th><th scope="col">Missing fields</th></tr></thead>';
  const body = el('tbody');
  for (const topic of summary.topics) {
    const row = el('tr');
    for (const value of [topic.topic, topic.instance, topic.samples.length, topic.missing.join(', ') || 'None reported']) row.append(el('td', String(value)));
    body.append(row);
  }
  table.append(body); root.append(table);
  const resets = el('section'); resets.append(el('h3', 'Observed reset markers'));
  resets.append(el('ul'));
  const list = resets.querySelector('ul');
  if (!summary.resets.length) list.append(el('li', 'No counter changes recorded.'));
  for (const reset of summary.resets) list.append(el('li', `${reset.topic} instance ${reset.instance}: ${reset.field} ${reset.from} → ${reset.to} at ${reset.timestamp_us} µs (PX4 boot clock)`));
  root.append(resets);
  const warnings = el('section'); warnings.append(el('h3', 'Missing-data warnings'));
  const warningList = el('ul');
  const totalUnavailable = Object.values(summary.missingData.unavailable_component_counts ?? {}).reduce((sum, counts) => sum + Object.values(counts).reduce((a, b) => a + b, 0), 0);
  const dropoutCount = summary.missingData.recorded_dropout_count ?? 0;
  warningList.append(el('li', `${totalUnavailable} unavailable local-position/velocity components; ${dropoutCount} recorded logger dropouts totaling ${summary.missingData.recorded_dropout_duration_ms ?? 0} ms.`));
  for (const warning of summary.warnings) warningList.append(el('li', warning));
  warnings.append(warningList); root.append(warnings);
  return summary;
}

export function mountUlogImport(doc) {
  const input = doc.getElementById('ulog-file');
  const output = doc.getElementById('ulog-summary');
  const status = doc.getElementById('ulog-status');
  if (!input || !output || !status) return;
  input.addEventListener('change', async () => {
    const file = input.files?.[0]; if (!file) return;
    try {
      let data;
      try { data = JSON.parse(await file.text()); }
      catch { throw new Error('This file is not valid JSON. Choose a readable export and try again.'); }
      const summary = renderUlogSummary(output, data);
      status.textContent = `Loaded local JSON export (${summary.topics.length} topic instances). Import stays in this browser tab.`;
    } catch (error) {
      status.textContent = `Could not load summary: ${error.message} The previous summary, if any, is still available; choose another file to retry.`;
    } finally {
      // Clearing permits choosing the same corrected/replaced file again without reloading the app.
      input.value = '';
    }
  });
}
