"""Plot same-mesh differences for each one-coordinate change."""
import csv

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from run import CHANGES, HERE, MESHES


def label(name):
    key, index, delta = CHANGES[name]
    symbol, unit = ("α", "mrad") if key == "alpha" else (key, "mm")
    return f"{symbol}[{index}]   {1000 * delta:+.3g} {unit}".replace("-", "−")


def plot():
    with (HERE / "evaluations.csv").open() as stream:
        data = {(row["design"], int(row["level"])): row for row in csv.DictReader(stream)}
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 8.2), sharey=True)
    fig.subplots_adjust(top=.77, bottom=.069, left=.18, right=.97, wspace=.09)
    ink = "#192f42"
    fig.text(.035, .94, "Winding changes at matched energy", fontsize=18, color=ink, weight="bold")
    fig.text(.035, .899, "Each cell shows the change from the 512-station reference on the same mesh.",
             fontsize=11, color=ink)
    fig.text(.035, .859, "Teal indicates improvement", fontsize=10, color="#00665a", weight="bold")
    fig.text(.325, .859, "Orange indicates a penalty", fontsize=10, color="#98461a", weight="bold")
    fig.text(.62, .859, "Bold rows improve both on all meshes", fontsize=10, color=ink, weight="bold")
    measures = (("compression_over_energy", "C/E   ·   lower is better", -1, .01),
                ("wh_kg", "Wh/kg   ·   higher is better", 1, .075))
    consistent = {name for name in CHANGES if all(
        direction * (float(data[name, level][key]) - float(data["base512", level][key])) > 0
        for key, _, direction, _ in measures for level in MESHES)}
    for ax, (key, title, direction, scale) in zip(axes, measures):
        ax.set_title(title, pad=10, color=ink, fontweight="bold", fontsize=12)
        for i, name in enumerate(CHANGES):
            for j, level in enumerate(MESHES):
                ref, variant = data["base512", level], data[name, level]
                if variant["study_pass"] != "True" or ref["study_pass"] != "True":
                    raise ValueError(f"Excluded result for {name} on mesh {level}")
                delta = float(variant[key]) - float(ref[key])
                color = "#168e7b" if direction * delta > 0 else "#d97432"
                opacity = .04 + .47 * min(1, abs(delta) / scale)
                ax.add_patch(Rectangle((j-.49, i-.47), .98, .94, color=color, alpha=opacity, lw=0))
                value = f"{delta:+.4f}".replace("-", "−")
                ax.text(j, i, value, ha="center", va="center", fontsize=9.5, color=ink,
                        weight="bold" if name in consistent else "normal")
            if i in (5, 11):
                ax.axhline(i+.5, color=ink, linewidth=1)
        ax.set_xticks(range(len(MESHES)), [f"Level {m}" for m in MESHES])
        ax.xaxis.tick_top()
        ax.set_yticks(range(len(CHANGES)), [label(name) for name in CHANGES])
        for name, tick in zip(CHANGES, ax.get_yticklabels()):
            if name in consistent:
                tick.set_weight("bold")
        ax.set_ylim(len(CHANGES) - .5, -.5)
        ax.set_xlim(-.5, len(MESHES) - .5)
        ax.tick_params(length=0, pad=7, colors=ink, labelsize=10)
        ax.spines[:].set_visible(False)
    fig.text(.035, .023, "α = pitch modulation      a = radial contour      c = vertical contour      ·      Array indices start at zero.",
             color=ink, fontsize=9.5)
    fig.savefig(HERE / "comparison.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    plot()
