"""One local inference call. No image file, service, or network required."""
from contextlib import redirect_stdout
import json
import sys
import numpy as np
import io
from field.pilot import offline
from field.detect import boxes

if __name__ == "__main__":
    with redirect_stdout(sys.stderr):
        offline()
        rgb = np.load(io.BytesIO(sys.stdin.buffer.read()), allow_pickle=False)
        result = boxes(rgb, sys.argv[1])
    print(json.dumps(result))
