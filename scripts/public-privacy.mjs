import {readdir, readFile} from 'node:fs/promises';
import {join, relative} from 'node:path';

const rules = [
  ['credential-like value', /["']?\b(?:api[_-]?key|access[_-]?token|authorization|password|secret)\b["']?\s*[=:]\s*["']?(?:Bearer\s+)?[A-Za-z0-9_./+=-]{8,}/i],
  ['private local path', /(?:\/Users\/|\/home\/|[A-Z]:\\Users\\|\/private\/var\/folders\/)[^\s"'<>]*/],
  ['global coordinate field', /["'](?:latitude|longitude|lat_deg|lon_deg|gps_latitude|gps_longitude)["']\s*:/i],
  ['identifying metadata field', /["'](?:author_email|operator_email|hostname|device_serial|username)["']\s*:/i],
  ['GPS EXIF metadata', /(?:GPSLatitude|GPSLongitude|GPSPosition)/i],
];

export async function scanPublicTree(root) {
  const findings = [];
  async function visit(dir) {
    for (const entry of await readdir(dir, {withFileTypes: true})) {
      const file = join(dir, entry.name);
      if (entry.isDirectory()) await visit(file);
      else if (entry.isFile()) {
        const bytes = await readFile(file);
        const text = bytes.toString('utf8');
        // Avoid treating arbitrary binary bytes as text, but inspect readable metadata/strings.
        const readable = text.replace(/\u0000/g, '');
        for (const [category, pattern] of rules) {
          if (pattern.test(readable)) findings.push({path: relative(root, file), category});
        }
      }
    }
  }
  await visit(root);
  return findings;
}
