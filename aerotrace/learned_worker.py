"""Private subprocess entry point; local adapter code is trusted, not sandboxed."""
import base64
import importlib.util
import json
from pathlib import Path
import resource
import sys

root = Path(sys.argv[1])
cpu, size = int(sys.argv[2]), int(sys.argv[3])
resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))
request = json.loads((root / 'input.json').read_text())
request['frame']['data'] = base64.b64decode(request['frame']['data'], validate=True)
spec = importlib.util.spec_from_file_location('local_adapter', root / 'adapter.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
response = module.predict((root / 'model.bin').read_bytes(), request)
(root / 'output.json').write_text(json.dumps(response, allow_nan=False))
