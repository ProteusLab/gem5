#!/usr/bin/env python3
# Plots the comparison of gem5 statistics between the Protea-generated model
# (m5out-protea-*) and the native gem5 baseline (m5out-native-*).
#
# Input: a results directory with caches/ and nocaches/ subdirectories, each
# holding m5out-protea-<program>/stats.txt and m5out-native-<program>/stats.txt
# (as produced by compare_o3.py).
# Output: PNG and SVG charts in <results>/plots/.
#
# Usage: python3 tests/protea/plot_compare.py tests/protea/results
# Requires matplotlib and seaborn.

import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import seaborn as sns  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

COMMA = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))

MODES = {"caches": "с L1-кэшами", "nocaches": "без кэшей"}
MODEL, BASE = "#2a78d6", "#eb6834"
NEUTRAL, INK, MUTED, GRID = "#7E8C96", "#14191D", "#5B6670", "#E8ECEE"
# Seaborn "Set2" palette, for the paper figures.
SET2 = sns.color_palette("Set2")
CLASSES = ["IntAlu", "IntMult", "IntDiv", "MemRead", "MemWrite"]
# IntAlu, the bulk of every program, stays neutral so the other classes stand out.
CLASS_COLORS = ["#9AA6AE", "#eda100", "#e87ba4", "#008300", "#4a3aa7"]

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": "#C9D0D4", "axes.labelcolor": INK,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "legend.frameon": False,
    "savefig.dpi": 200, "savefig.bbox": "tight",
})


def parse(path: Path) -> dict:
    stats = {}
    for line in path.read_text().splitlines():
        m = re.match(r"^(\S+)\s+(\S+)", line)
        if m and not m.group(1).startswith(("host", "---")):
            stats[m.group(1)] = m.group(2)
    return stats


def load(results: Path) -> dict:
    """mode -> program -> (model stats, baseline stats)."""
    data = {}
    for mode in MODES:
        runs = {}
        for pdir in sorted((results / mode).glob("m5out-protea-*")):
            prog = pdir.name[len("m5out-protea-"):]
            runs[prog] = (parse(pdir / "stats.txt"),
                          parse(results / mode / f"m5out-native-{prog}" / "stats.txt"))
        data[mode] = runs
    return data


def component(name: str) -> str:
    m = re.match(r"^(system\.cpu\.[A-Za-z0-9_]+|system\.[A-Za-z_]+|[A-Za-z]+)", name)
    return re.sub(r"__\d+$", "", m.group(1)).replace("system.cpu.", "cpu.").replace("system.", "")


def save(fig, out: Path, name: str) -> None:
    for ext in ("png", "svg"):
        fig.savefig(out / f"{name}.{ext}")
    plt.close(fig)
    print(f"  {name}.png / {name}.svg")


def plot_parity(data: dict, out: Path) -> None:
    pairs, total, differ = set(), 0, 0
    for runs in data.values():
        for model, base in runs.values():
            for k in model.keys() | base.keys():
                total += 1
                differ += model.get(k) != base.get(k)
                try:
                    a, b = float(model[k]), float(base[k])
                except (KeyError, ValueError):
                    continue
                if a > 0 and b > 0 and math.isfinite(a) and math.isfinite(b):
                    pairs.add((a, b))
    xs, ys = zip(*pairs)
    fig, ax = plt.subplots(figsize=(6.2, 6))
    lo, hi = min(xs + ys) / 3, max(xs + ys) * 3
    ax.plot([lo, hi], [lo, hi], color=INK, lw=1, ls="--", alpha=0.5, zorder=1)
    ax.scatter(xs, ys, s=18, color=MODEL, alpha=0.55, edgecolors="white", linewidths=0.5, zorder=2)
    ax.set(xscale="log", yscale="log", xlim=(lo, hi), ylim=(lo, hi),
           xlabel="значение у модели (gem5 из Protea)", ylabel="значение у baseline (родной gem5)")
    ax.set_title("Каждая метрика stats.txt на диагонали")
    ax.text(0.03, 0.97, f"строк сравнено: {total:,}\nразличаются: {differ}\n"
            f"уникальных пар значений: {len(pairs):,}".replace(",", " "),
            transform=ax.transAxes, va="top", color=MUTED, fontsize=9)
    ax.text(hi / 1.6, hi / 1.6 / 6, "модель = baseline", color=MUTED, fontsize=9, ha="right")
    save(fig, out, "parity")


def plot_components(data: dict, out: Path) -> None:
    lines, diffs = defaultdict(int), defaultdict(int)
    for runs in data.values():
        for model, base in runs.values():
            for k in model.keys() | base.keys():
                c = component(k)
                lines[c] += 1
                diffs[c] += model.get(k) != base.get(k)
    top = sorted(lines, key=lambda c: -lines[c])
    shown = top[:12]
    rest = top[12:]
    names = shown + ["прочее"]
    counts = [lines[c] for c in shown] + [sum(lines[c] for c in rest)]
    ndiff = [diffs[c] for c in shown] + [sum(diffs[c] for c in rest)]
    fig, ax = plt.subplots(figsize=(8, 5.2))
    y = range(len(names))[::-1]
    ax.barh(list(y), counts, color=NEUTRAL, height=0.6)
    for yi, n, d in zip(y, counts, ndiff):
        ax.text(n + max(counts) * 0.01, yi, f"{n:,}".replace(",", " "), va="center", color=INK, fontsize=9)
        ax.text(max(counts) * 1.32, yi, f"различий {d}", va="center", ha="right",
                color="#2E7D4F" if d == 0 else "#B54708", fontsize=9)
    ax.set_yticks(list(y), names)
    ax.set_xlim(0, max(counts) * 1.33)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("строк статистики (сумма по всем парам запусков)")
    ax.set_title("Совпадение статистики по компонентам gem5")
    save(fig, out, "components")


def plot_cycles_diff(data: dict, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 3.2))
    offset = 0
    ticks, labels = [], []
    for mode, title in MODES.items():
        runs = data[mode]
        progs = list(runs)
        diffs = [100 * (int(runs[p][0]["system.cpu.numCycles"]) - int(runs[p][1]["system.cpu.numCycles"]))
                 / int(runs[p][1]["system.cpu.numCycles"]) for p in progs]
        xs = [offset + i for i in range(len(progs))]
        ax.scatter(xs, diffs, s=22, color=MODEL, zorder=2)
        ticks.append(offset + len(progs) / 2)
        labels.append(f"{title}: {len(progs)} программ")
        offset += len(progs) + 4
    ax.axhline(0, color=INK, lw=1, alpha=0.5)
    ax.set_ylim(-1, 1)
    ax.set_ylabel("разница в тактах, %")
    ax.yaxis.set_major_formatter(COMMA)
    ax.set_xticks(ticks, labels)
    ax.grid(axis="x", visible=False)
    ax.set_title("Разница в числе тактов, модель относительно baseline")
    save(fig, out, "cycles_diff")


def plot_instmix(data: dict, out: Path, prefix: str = "embench-") -> None:
    runs = data["caches"]
    progs = [p for p in runs if p.startswith(prefix)]
    if not progs:
        return
    fig, ax = plt.subplots(figsize=(11, 0.42 * len(progs) + 1.6))
    key = "system.cpu.commitStats0.committedInstType::"
    yticks, ylabels = [], []
    for gi, prog in enumerate(progs):
        for si, (side, stats) in enumerate((("М", runs[prog][0]), ("B", runs[prog][1]))):
            y = gi * 3 + si
            total = int(stats[key + "total"])
            left = 0.0
            for cls, color in zip(CLASSES, CLASS_COLORS):
                share = 100 * int(stats.get(key + cls, 0)) / total
                if share:
                    ax.barh(y, share, left=left, color=color, height=0.8, edgecolor="white", linewidth=1)
                left += share
            yticks.append(y)
            ylabels.append(f"{prog[len(prefix):]}  {side}")
    ax.set_yticks(yticks, ylabels)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("доля выполненных инструкций, %   (М — модель, B — baseline)")
    ax.grid(axis="y", visible=False)
    ax.set_title("Классы выполненных инструкций (committedInstType), Embench, с L1-кэшами")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in CLASS_COLORS]
    ax.legend(handles, CLASSES, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.075), fontsize=9)
    save(fig, out, "instmix")


def plot_riscv_tests(data: dict, out: Path, prefix: str = "rv32", name: str = "riscv_tests",
                     title: str = "riscv-tests") -> None:
    """Cycles of the model and the baseline on every program of a suite."""
    tests = sorted((p for p in data["caches"] if p.startswith(prefix) and p in data["nocaches"]),
                   key=lambda p: int(data["caches"][p][1]["system.cpu.numCycles"]))
    if not tests:
        return
    n = len(tests)
    fig, axes = plt.subplots(1, 3, figsize=(12, 0.27 * n + 1.6 if n > 25 else 0.36 * n + 1.8),
                             sharey=True, gridspec_kw={"width_ratios": [3, 3, 1.3]})
    y = range(n)
    h = 0.4
    for ax, (mode, mtitle) in zip(axes[:2], MODES.items()):
        runs = data[mode]
        m = [int(runs[t][0]["system.cpu.numCycles"]) for t in tests]
        b = [int(runs[t][1]["system.cpu.numCycles"]) for t in tests]
        ax.barh([i - h / 2 for i in y], m, h, color=MODEL, label="модель (gem5 из Protea)")
        ax.barh([i + h / 2 for i in y], b, h, color=BASE, label="baseline (родной gem5)")
        for i, (mv, bv) in enumerate(zip(m, b)):
            ax.text(max(mv, bv) * 1.02, i, f"{mv:,}".replace(",", " ") if mv == bv
                    else f"{mv:,} ≠ {bv:,}".replace(",", " "),
                    va="center", fontsize=7, color=INK if mv == bv else "#B54708")
        ax.set_xlim(0, max(m + b) * 1.18)
        ax.grid(axis="y", visible=False)
        big = max(m + b) >= 10 ** 6
        ax.set_title(f"такты{', млн' if big else ''}, {mtitle}", fontsize=11)
        ax.xaxis.set_major_formatter(FuncFormatter(
            (lambda v, _: f"{v / 1e6:g}".replace(".", ",")) if big
            else (lambda v, _: f"{v:,.0f}".replace(",", " "))))
    ax = axes[2]
    diffs = []
    for t in tests:
        d = 0
        for mode in MODES:
            model, base = data[mode][t]
            d += sum(model.get(k) != base.get(k) for k in model.keys() | base.keys())
        diffs.append(d)
    ax.scatter(diffs, list(y), s=26, color=["#2E7D4F" if d == 0 else "#B54708" for d in diffs], zorder=2)
    for i, d in enumerate(diffs):
        ax.text(0.6, i, str(d), va="center", fontsize=7.5, color=MUTED)
    ax.set_xlim(-0.5, 2)
    ax.set_xticks([0])
    ax.grid(axis="y", visible=False)
    ax.set_title("различий\nв stats.txt", fontsize=11)
    axes[0].set_yticks(list(y), [t[len(prefix):] if prefix.endswith("-") else t.replace("-", "/", 1)
                                 for t in tests], fontsize=8)
    axes[0].set_ylim(n - 0.5, -0.5)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, fontsize=9, bbox_to_anchor=(0.45, 0.0))
    fig.suptitle(f"{title} на O3: модель и baseline, {n} программ", x=0.01, ha="left",
                 fontweight="bold", fontsize=12)
    fig.tight_layout(rect=(0, 0.03 if n > 25 else 0.06, 1, 0.98))
    save(fig, out, name)


def plot_suite_ipc(data: dict, out: Path, prefix: str, name: str) -> None:
    """IPC of the model and the baseline on every program of a suite, with L1
    caches. Figure for the paper: no figure title (it goes into the caption)."""
    runs = data["caches"]
    progs = sorted((p for p in runs if p.startswith(prefix)),
                   key=lambda p: -float(runs[p][1]["system.cpu.ipc"]))
    if not progs:
        return
    model_color, base_color = SET2[0], SET2[1]
    m = [float(runs[p][0]["system.cpu.ipc"]) for p in progs]
    b = [float(runs[p][1]["system.cpu.ipc"]) for p in progs]
    fig, ax = plt.subplots(figsize=(12, 4))
    x = range(len(progs))
    w = 0.4
    ax.bar([i - w / 2 for i in x], m, w, color=model_color, label="gem5 with Protea")
    ax.bar([i + w / 2 for i in x], b, w, color=base_color, label="baseline gem5")
    for i, (mv, bv) in enumerate(zip(m, b)):
        ax.text(i, max(mv, bv) * 1.02, f"{mv:.2f}" if mv == bv else f"{mv:.2f}≠{bv:.2f}",
                ha="center", va="bottom", fontsize=8,
                color=INK if mv == bv else "#B54708", rotation=90 if mv != bv else 0)
    ax.set_xticks(list(x), [p[len(prefix):] for p in progs], rotation=40, ha="right", fontsize=8)
    ax.set_ylim(0, max(m + b) * 1.15)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("IPC")
    ax.set_title("IPC with L1 cache", fontsize=11)
    ax.legend(loc="upper right", ncol=1, fontsize=9)
    fig.tight_layout()
    save(fig, out, name)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__ or "usage: plot_compare.py <results dir>")
        return 2
    results = Path(sys.argv[1])
    out = results / "plots"
    out.mkdir(exist_ok=True)
    data = load(results)
    print(f"{sum(len(r) for r in data.values())} program runs per side, writing to {out}")
    plot_parity(data, out)
    plot_components(data, out)
    plot_cycles_diff(data, out)
    plot_instmix(data, out)
    plot_riscv_tests(data, out)
    plot_riscv_tests(data, out, prefix="embench-", name="embench", title="Embench IoT")
    plot_suite_ipc(data, out, prefix="embench-", name="embench_ipc")
    return 0


if __name__ == "__main__":
    sys.exit(main())
