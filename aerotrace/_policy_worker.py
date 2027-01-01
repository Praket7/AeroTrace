"""Private one-shot worker for policy_loader (not a security sandbox)."""
import base64
import importlib.util
import json
from pathlib import Path
import resource
import sys

# The worker is started by absolute path, independent of the caller's cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from aerotrace.policy_adapter import invoke


def main():
    plugin, input_path, output_path, cpu, output_limit = sys.argv[1:]
    resource.setrlimit(resource.RLIMIT_CPU, (int(cpu), int(cpu)))
    resource.setrlimit(resource.RLIMIT_FSIZE, (int(output_limit), int(output_limit)))
    with open(input_path, encoding='utf-8') as stream:
        payload = json.load(stream)
    payload['request']['frame']['data'] = base64.b64decode(payload['request']['frame']['data'], validate=True)
    spec = importlib.util.spec_from_file_location('aerotrace_local_policy', plugin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    response = invoke(module.policy, payload['manifest'], payload['request'], payload['limits'])
    with open(output_path, 'w', encoding='utf-8') as stream:
        json.dump(response, stream, allow_nan=False)


if __name__ == '__main__':
    main()
