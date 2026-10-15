#!/usr/bin/env python3
# Measures gem5 simulation speed of the Protea-generated model against the
# native gem5 baseline on the Embench IoT benchmarks.
#
# Runs are strictly sequential (no parallel simulations), model and baseline
# alternate, and each program runs --reps times per build. The speed is
# hostInstRate from stats.txt (simulated instructions per host second of the
# simulation loop, without gem5 start-up); the medians are compared.
#
# Usage: tests/protea/speed_compare.py <gem5 repo root> <embench-iot root>
#            [--cpu o3 atomic] [--reps 3] [--no-caches]
# Requires the binaries built by compare_o3.py --embench (it builds them too).

import argparse
import os
import re
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
from compare_o3 import build_embench  # noqa: E402


def run(gem5_bin: Path, cpu: str, binary: Path, outdir: Path, caches: bool) -> float:
    cmd = [str(gem5_bin), f"--outdir={outdir}", str(TESTS / "se_rv32.py"), cpu,
           str(binary)] + (["--caches"] if caches else [])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if not re.search(r"^EXIT: .* 0$", res.stdout, re.M):
        raise RuntimeError(f"{binary.name} failed on {gem5_bin}:\n{res.stdout[-500:]}")
    m = re.search(r"^hostInstRate\s+(\d+)", (outdir / "stats.txt").read_text(), re.M)
    return float(m.group(1))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("gem5", type=Path)
    ap.add_argument("embench", type=Path)
    ap.add_argument("--cpu", nargs="+", default=["o3", "atomic"])
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--no-caches", action="store_true")
    args = ap.parse_args()
    gem5 = args.gem5.resolve()
    bins = {"model": gem5 / "build/RISCV/gem5.opt", "baseline": gem5 / "build/RISCV_NATIVE/gem5.opt"}
    caches = not args.no_caches

    out = Path(os.environ.get("TMPDIR", tempfile.gettempdir())) / "protea-speed"
    out.mkdir(parents=True, exist_ok=True)
    progs = build_embench(args.embench.resolve(), out)

    print(f"simulation speed, hostInstRate (inst/s), median of {args.reps}; "
          f"{'with' if caches else 'without'} L1 caches; ratio = model / baseline")
    for cpu in args.cpu:
        print(f"\n{cpu}:\n{'program':22} {'model':>10} {'baseline':>10} {'ratio':>7} {'spread':>8}")
        ratios = []
        for name, binary in progs.items():
            rates = {"model": [], "baseline": []}
            for rep in range(args.reps):
                order = ("model", "baseline") if rep % 2 == 0 else ("baseline", "model")
                for side in order:
                    rates[side].append(run(bins[side], cpu, binary,
                                           out / f"m5out-{side}-{cpu}", caches))
            m, b = statistics.median(rates["model"]), statistics.median(rates["baseline"])
            spread = max((max(r) - min(r)) / statistics.median(r) for r in rates.values())
            ratios.append(m / b)
            print(f"{name:22} {m:>10.0f} {b:>10.0f} {m / b:>7.3f} {100 * spread:>7.1f}%",
                  flush=True)
        print(f"{'geomean ratio':22} {'':>10} {'':>10} {statistics.geometric_mean(ratios):>7.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
