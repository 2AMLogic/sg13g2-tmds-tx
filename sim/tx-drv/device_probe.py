#!/usr/bin/env python3
"""DC drain current of the two candidate pad-path devices, one corner per run.

    python3 sim/tx-drv/device_probe.py tt 27
    python3 sim/tx-drv/device_probe.py ss -40

Sweeps the gate of one `sg13_hv_nmos` (W = 10 um, L = 0.45 um, V_DS = 1.0 V) and
one `sg13_lv_nmos` (W = 10 um, L = 0.13 um, V_DS = 0.6 V) and prints I_D at each
gate voltage. It is the measurement behind the output-stage choice in
design/README.md. One operating sweep, run on this host through `klt sim`.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bench  # noqa: E402

MODELS = f"$PDK_ROOT/{bench.PDK_VARIANT}/libs.tech/ngspice"


def deck(process: str, temp_c: float) -> str:
    return "\n".join([
        f"device probe {process} {temp_c:g} C",
        f'.lib "{MODELS}/models/cornerMOShv.lib" mos_{process}',
        f'.lib "{MODELS}/models/cornerMOSlv.lib" mos_{process}',
        f".temp {temp_c:g}",
        "Vg g 0 1.0", "Vdl dl 0 0.6", "Vdh dh 0 1.0",
        "Xh dh g 0 0 sg13_hv_nmos w=10u l=0.45u ng=1 m=1",
        "Xl dl g 0 0 sg13_lv_nmos w=10u l=0.13u ng=1 m=1",
        ".control",
        f"pre_osdi '{MODELS}/osdi/psp103.osdi'",
        f"pre_osdi '{MODELS}/osdi/psp103_nqs.osdi'",
        "dc Vg 0.6 1.4 0.2",
        "let ih = -i(Vdh)", "let il = -i(Vdl)",
        "let k = 0",
        "while k < length(ih)",
        "  let vg = v(g)[k]", "  let a = ih[k]", "  let b = il[k]",
        "  echo P $&vg $&a $&b",
        "  let k = k + 1",
        "end",
        ".endc", ".end", ""])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("process", choices=bench.PROCESSES)
    parser.add_argument("temp_c", type=float)
    parser.add_argument("--work", type=Path, default=HERE / "_build" / "probe")
    args = parser.parse_args()
    name = f"probe_{args.process}_{args.temp_c:g}c".replace("-", "m")
    work = args.work.resolve()
    (work / "decks").mkdir(parents=True, exist_ok=True)
    (work / "decks" / f"{name}.spice").write_text(deck(args.process, args.temp_c))
    request = work / f"{name}.request.json"
    request.write_text(json.dumps({
        "backend": "local", "engine": "ngspice", "models": {"pdk": bench.PDK_VARIANT},
        "decks": [{"id": name, "deck": f"decks/{name}.spice", "timeout_s": 60}]}) + "\n")
    done = subprocess.run(["klt", "sim", str(request), "--backend", "local", "-o",
                           str(work / "out" / name), "--format", "json"],
                          capture_output=True, text=True, check=False, env=bench.local_env())
    if done.returncode:
        print(done.stdout[-2000:], done.stderr[-2000:], file=sys.stderr)
        return done.returncode
    rows = [line.split()[1:] for line in
            (work / "out" / name / name / "stdout.bin").read_text(errors="replace").splitlines()
            if line.startswith("P ")]
    if not rows:
        print("the probe printed no operating point", file=sys.stderr)
        return 1
    print(f"{args.process}, {args.temp_c:g} C: V_GS (V), sg13_hv_nmos I_D (uA), sg13_lv_nmos I_D (uA)")
    for vg, hv, lv in rows:
        print(f"{float(vg):.1f}  {float(hv) * 1e6:9.1f}  {float(lv) * 1e6:9.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
