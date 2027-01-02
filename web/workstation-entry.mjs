import './scene-hierarchy.mjs';
import './policy-camera.mjs';
import './telemetry-inspector.mjs';
import './playback.mjs';
import './native-replay.mjs';
import {mountComparison} from './comparison.mjs';
mountComparison(document);
import './native-workstation.mjs';
document.addEventListener('DOMContentLoaded', async () => {
  if (document.body.dataset.toolsView !== 'scene') return;
  try {
    await import('./observer.mjs');
  } catch (error) {
    const message = document.getElementById('observer-message');
    if (message) message.textContent = `Observer unavailable: ${error.message}. Check the static deployment assets and reload.`;
  }
}, {once: true});
