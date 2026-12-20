"""Private local progress signal; contains no audit IDs, domains or credentials."""
import json
import math
import os
from pathlib import Path
import tempfile
import time

HEARTBEAT = Path('/tmp/aramo-worker-heartbeat.json')
MAX_AGE = 90  # Above one scanner RPC (40s) and worker HTTP timeout (45s).
PHASES = {'idle', 'scanning'}


def beat(phase, path=HEARTBEAT):
    if phase not in PHASES:
        raise ValueError('Invalid worker phase')
    data = {'pid': os.getpid(), 'monotonic': time.monotonic(), 'phase': phase}
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, prefix='.worker-heartbeat-',
                                         delete=False) as output:
            temporary = Path(output.name)
            json.dump(data, output)
        temporary.replace(path)  # Atomic publication; NamedTemporaryFile uses 0600.
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def healthy(path=HEARTBEAT):
    try:
        # Bounded read; do not load an arbitrary oversized local file.
        with path.open() as source:
            data = json.loads(source.read(1025))
        if set(data) != {'pid', 'monotonic', 'phase'} or data['phase'] not in PHASES:
            return False
        pid, stamp = data['pid'], data['monotonic']
        if type(pid) is not int or pid <= 0 or type(stamp) not in (int, float) or not math.isfinite(stamp):
            return False
        age = time.monotonic() - stamp
        if not 0 <= age < MAX_AGE:
            return False
        os.kill(pid, 0)  # Existence/permission check only; sends no signal.
        return True
    except (OSError, ValueError, TypeError, KeyError):
        return False


if __name__ == '__main__':
    raise SystemExit(0 if healthy() else 1)
