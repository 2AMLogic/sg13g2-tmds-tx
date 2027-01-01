"""Read the eight real pad voltages from a single ngspice binary plot."""
from __future__ import annotations

import math
import struct
from itertools import pairwise

import bench


class RunError(ValueError):
    """The run did not produce a complete, finite set of measurements."""


def read_raw(point: bench.Point, blob: bytes) -> tuple[list[float], dict[str, list[float]]]:
    header, marker, values = blob.partition(b"Binary:\n")
    if not marker:
        raise RunError("no binary waveform")
    lines = header.decode("ascii", "replace").splitlines()
    try:
        variables = lines.index("Variables:")
        fields = dict(line.split(":", 1) for line in lines[:variables] if ":" in line)
        names = [line.split()[1].lower() for line in lines[variables + 1:] if line.strip()]
        count = int(fields["No. Points"])
        width = int(fields["No. Variables"])
    except (IndexError, KeyError, ValueError) as exc:
        raise RunError("invalid waveform header") from exc
    required = {"time"} | {f"v(tx{lane}{s})" for lane in bench.LANES for s in "pn"}
    if (fields.get("Flags", "").strip() != "real" or set(names) != required
            or len(names) != width or width != len(required)
            or count < 2 or len(values) != count * width * 8):
        raise RunError("incomplete pad waveform or wrong vectors")
    samples = struct.unpack(f"<{count * width}d", values)
    if not all(map(math.isfinite, samples)):
        raise RunError("nonfinite waveform sample")
    columns = {name: list(samples[i::width]) for i, name in enumerate(names)}
    time = columns.pop("time")
    if (time[0] != 0 or time[-1] < bench.t_stop(point) - 1e-16
            or any(b <= a for a, b in pairwise(time))):
        raise RunError("incomplete or unordered transient")
    return time, columns
