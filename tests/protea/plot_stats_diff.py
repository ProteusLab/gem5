#!/usr/bin/env python3
# Plots the difference between two gem5 stats.txt files: the Protea-generated
# model and the native gem5 baseline of the same run.
#
# Usage: python3 tests/protea/plot_stats_diff.py out-model/stats.txt out-baseline/stats.txt [out dir]
# Output (default out dir: stats-diff/): summary, differing statistics,
# key metrics and parity charts as PNG and SVG. Requires matplotlib.

import math
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

MODEL, BASE = "#2a78d6", "#eb6834"
SAME, HOST, DIFF = "#2E7D4F", "#9AA6AE", "#B54708"
INK, MUTED, GRID = "#14191D", "#5B6670", "#E8ECEE"
KEY = [
    ("simInsts", "инструкции"),
    ("system.cpu.numCycles", "такты"),
    ("system.cpu.ipc", "IPC"),
    ("system.cpu.commit.branchMispredicts", "ошибки предсказания"),
    ("system.cpu.lsq0.forwLoads", "store→load forwarding"),
    ("system.cpu.dcache.overallMisses::total", "промахи L1D"),
]

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": "#C9D0D4", "axes.labelcolor": INK,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "axes.axisbelow": True, "legend.frameon": False,
    "savefig.dpi": 200, "savefig.bbox": "tight",
})


def parse(path: Path) -> dict:
    stats = {}
    for line in path.read_text().splitlines():
        m = re.match(r"^(\S+)\s+(\S+)", line)
        if m and not m.group(1).startswith("---"):
            stats[m.group(1)] = m.group(2)
    return stats


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def fmt(v: float) -> str:
    s = f"{v:,.0f}" if abs(v) >= 100 or v == int(v) else f"{v:.3f}"
    return s.replace(",", " ").replace(".", ",")


def save(fig, out: Path, name: str) -> None:
    for ext in ("png", "svg"):
        fig.savefig(out / f"{name}.{ext}")
    plt.close(fig)
    print(f"  {out / name}.png / .svg")


def plot_summary(total, same, host, model_diff, out):
    fig, ax = plt.subplots(figsize=(10, 1.9))
    parts = [(same, SAME, "совпадают"), (len(host), HOST, "различаются: счётчики хоста"),
             (len(model_diff), DIFF, "различаются: статистика модели")]
    left = 0
    for n, color, _ in parts:
        if n:
            ax.barh(0, n, left=left, color=color, height=0.5, edgecolor="white", linewidth=2)
        left += n
    ax.set_xlim(0, total)
    # The differing lines are a sliver of the bar: point them out.
    ndiff = len(host) + len(model_diff)
    if ndiff:
        ax.annotate(f"различаются {ndiff} →", xy=(total - ndiff / 2, 0), xytext=(total * 0.985, 0),
                    color="white", fontsize=9, ha="right", va="center")
    ax.set_yticks([])
    ax.grid(False)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("строк stats.txt")
    ax.set_title(f"diff stats.txt: {total} строк, совпадают {same}, "
                 f"различаются {len(host)} (хост) и {len(model_diff)} (модель)")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for _, c, _ in parts]
    ax.legend(handles, [f"{label}: {n}" for n, _, label in parts], ncol=3,
              loc="upper center", bbox_to_anchor=(0.5, -0.55), fontsize=9)
    save(fig, out, "diff_summary")


def plot_differing(keys, model, base, out, name, title, color_note):
    if not keys:
        return
    n = len(keys)
    cols = min(n, 5)
    rows = math.ceil(n / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(2.3 * cols, 2.6 * rows), squeeze=False)
    for ax, k in zip(axes.flat, keys):
        vm, vb = num(model.get(k)) or 0.0, num(base.get(k)) or 0.0
        ax.bar([0, 1], [vm, vb], color=[MODEL, BASE], width=0.65)
        top = max(vm, vb) or 1
        for x, v in ((0, vm), (1, vb)):
            ax.text(x, v + top * 0.03, fmt(v), ha="center", va="bottom", fontsize=8, color=INK)
        ax.set_ylim(0, top * 1.25)
        ax.set_xticks([0, 1], ["модель", "baseline"])
        ax.set_yticks([])
        ax.grid(False)
        ax.spines["left"].set_visible(False)
        ax.set_title(k.split(".")[-1], fontsize=10)
    for ax in list(axes.flat)[n:]:
        ax.axis("off")
    fig.suptitle(title, x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.text(0.01, -0.02, color_note, color=MUTED, fontsize=8.5)
    fig.tight_layout()
    save(fig, out, name)


def plot_key(model, base, out):
    keys = [(k, label) for k, label in KEY if k in model or k in base]
    fig, axes = plt.subplots(1, len(keys), figsize=(2.1 * len(keys), 2.8))
    for ax, (k, label) in zip(axes, keys):
        vm, vb = num(model.get(k)) or 0.0, num(base.get(k)) or 0.0
        ax.bar([0, 1], [vm, vb], color=[MODEL, BASE], width=0.65)
        top = max(vm, vb) or 1
        ax.text(0.5, top * 1.04, fmt(vm) if vm == vb else f"{fmt(vm)} ≠ {fmt(vb)}",
                ha="center", va="bottom", fontsize=8.5, color=INK if vm == vb else DIFF)
        ax.set_ylim(0, top * 1.25)
        ax.set_xticks([0, 1], ["модель", "baseline"], fontsize=8.5)
        ax.set_yticks([])
        ax.grid(False)
        ax.spines["left"].set_visible(False)
        ax.set_title(label, fontsize=10)
    fig.suptitle("Ключевые метрики: модель (gem5 из Protea) и baseline (родной gem5)",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.tight_layout()
    save(fig, out, "diff_key_metrics")


def plot_parity(model, base, out):
    pts = []
    for k in model.keys() & base.keys():
        if k.startswith("host"):
            continue
        a, b = num(model[k]), num(base[k])
        if a and b and a > 0 and b > 0 and math.isfinite(a) and math.isfinite(b):
            pts.append((a, b, a == b))
    fig, ax = plt.subplots(figsize=(5.6, 5.4))
    same = [(a, b) for a, b, s in pts if s]
    diff = [(a, b) for a, b, s in pts if not s]
    lo = min(min(a, b) for a, b, _ in pts) / 3
    hi = max(max(a, b) for a, b, _ in pts) * 3
    ax.plot([lo, hi], [lo, hi], color=INK, lw=1, ls="--", alpha=0.5)
    if same:
        ax.scatter(*zip(*same), s=16, color=MODEL, alpha=0.55, edgecolors="white",
                   linewidths=0.5, label=f"совпадают: {len(same)}")
    if diff:
        ax.scatter(*zip(*diff), s=22, color=DIFF, alpha=0.8, edgecolors="white",
                   linewidths=0.5, label=f"различаются: {len(diff)}")
    ax.set(xscale="log", yscale="log", xlim=(lo, hi), ylim=(lo, hi),
           xlabel="модель (gem5 из Protea)", ylabel="baseline (родной gem5)")
    ax.set_title("Числовые метрики модели (без host*)")
    ax.legend(loc="upper left", fontsize=9)
    save(fig, out, "diff_parity")


def main() -> int:
    if len(sys.argv) not in (3, 4):
        print("usage: plot_stats_diff.py <model stats.txt> <baseline stats.txt> [out dir]")
        return 2
    model, base = parse(Path(sys.argv[1])), parse(Path(sys.argv[2]))
    out = Path(sys.argv[3] if len(sys.argv) == 4 else "stats-diff")
    out.mkdir(parents=True, exist_ok=True)
    keys = sorted(model.keys() | base.keys())
    differ = [k for k in keys if model.get(k) != base.get(k)]
    host = [k for k in differ if k.startswith("host")]
    model_diff = [k for k in differ if not k.startswith("host")]
    print(f"{len(keys)} statistics: {len(keys) - len(differ)} equal, "
          f"{len(host)} host, {len(model_diff)} model statistics differ; writing to {out}")
    plot_summary(len(keys), len(keys) - len(differ), host, model_diff, out)
    plot_differing(host, model, base, out, "diff_host",
                   "Различающиеся строки: счётчики хоста",
                   "host* описывают процесс gem5 на машине, где идёт симуляция "
                   "(время, скорость, память), а не моделируемый процессор.")
    plot_differing(model_diff[:20], model, base, out, "diff_model",
                   f"Различающаяся статистика модели ({len(model_diff)} строк, показаны первые 20)",
                   "Различие статистики модели означает, что описание инструкций ведёт себя иначе.")
    plot_key(model, base, out)
    plot_parity(model, base, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
