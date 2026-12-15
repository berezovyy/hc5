"""Render README charts from the checked-in benchmark results. No dependencies."""
import json
from html import escape
from pathlib import Path
from statistics import geometric_mean, median

from tables import project_label

RESULTS = Path(__file__).resolve().parents[1] / "results"
OUT = RESULTS / "charts"
TOOLS = {"hc5": "hc5", "bun": "bun --check", "tsrs": "tsrs", "ts7": "TypeScript 7"}
PALETTES = {
    "light": dict(bg="#ffffff", line="#d7dee5", text="#17212b", muted="#506071",
                  green="#007444", fast="#0098ab", hc5="#00af67", bun="#a288ce", tsrs="#4987c4", ts7="#8492a4"),
    "dark": dict(bg="#0d1117", line="#303945", text="#f0f6fc", muted="#afbdca",
                 green="#50f5a2", fast="#42d3ea", hc5="#42ec99", bun="#b19ad9", tsrs="#699fd9", ts7="#758599"),
}


def projects(name):
    return json.loads((RESULTS / f"{name}.json").read_text())["projects"]


def medians(name, field, divisor=1):
    return {name: {k: median(p[field][k]) / divisor for k in TOOLS}
            for name, p in projects(name).items()}


class Chart:
    def __init__(self, theme, title, height):
        self.theme = theme
        self.colors = PALETTES[theme]
        self.items = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="840" height="{height}" '
            f'viewBox="0 0 840 {height}" role="img" aria-labelledby="title">',
            f'<title id="title">{escape(title)}</title>',
            '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;'
            'font-variant-numeric:tabular-nums}</style>',
        ]
        self.rect(1, 1, 838, height - 2, "bg", 16, border=True)

    def rect(self, x, y, w, h, color, radius=0, border=False):
        stroke = f' stroke="{self.colors["line"]}"' if border else ""
        self.items.append(f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" '
                          f'rx="{radius}" fill="{self.colors[color]}"{stroke}/>')

    def text(self, x, y, value, size=17, color="text", weight=500, anchor="start"):
        self.items.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                          f'font-weight="{weight}" fill="{self.colors[color]}">{escape(value)}</text>')

    def write(self, name):
        (OUT / f"{name}-{self.theme}.svg").write_text("\n".join(self.items + ["</svg>", ""]))


def highlights(theme, timing, ram):
    speed = geometric_mean(t["ts7"] / t["hc5"] for t in timing.values())
    saving = max(1 - r["hc5"] / r["ts7"] for r in ram.values())
    cases = [case for suite in projects("verification").values() for case in suite]
    matches = sum(c["locations"] and c["consistent"] and c.get("restored", True) for c in cases)
    metrics = [(f"{speed:.1f}×", "Faster than TS 7", "Geometric mean"),
               (f"{saving:.0%}", "Less peak RAM", "Best case vs TS 7"),
               (f"{matches}/{len(cases)}", "Diagnostic matches", "Code and location")]
    c = Chart(theme, "Benchmark highlights", 142)
    for i, (value, label, note) in enumerate(metrics):
        x = 140 + i * 280
        if i:
            c.rect(x - 140, 28, 1, 86, "line")
        c.text(x, 61, value, 45, "green", 750, "middle")
        c.text(x, 92, label, 19, "text", 650, "middle")
        c.text(x, 116, note, 16, "muted", 450, "middle")
    c.write("highlights")


def hero(theme, values, edit_ms):
    c = Chart(theme, "VS Code type checking time in milliseconds", 326)
    c.text(28, 42, "VS Code", 26, weight=700)
    c.text(28, 68, "Median check time  ·  Lower is better", 17, "muted")
    c.text(812, 49, f'{values["ts7"] / values["hc5"]:.1f}× faster than TS 7',
           21, "green", 700, "end")
    c.rect(28, 88, 784, 1, "line")
    labels = {**TOOLS, "fast": "hc5 --fast"}
    times = {**values, "fast": edit_ms}
    scale = 507 / max(times.values())
    for i, key in enumerate(sorted(times, key=times.get)):
        y = 120 + i * 42
        color = "green" if key == "hc5" else "text"
        c.text(28, y + 6, labels[key], 19, color, 650)
        width = scale * times[key]
        c.rect(175, y - 10, width, 20, key, 5)
        if key == "fast":
            c.text(190 + width, y + 6, "After a single-file edit", 17, "muted")
        value = f"{times[key]:,.1f}" if key == "fast" else f"{times[key]:,.0f}"
        c.text(812, y + 6, f"{value} ms", 19, color, 650, "end")
    c.write("vscode")


def comparison(theme, data, fast, memory=False):
    unit = "MiB" if memory else "ms"
    c = Chart(theme, "Peak memory by project" if memory else "Check time by project",
              68 + 150 * len(data))
    labels = {"fast": "hc5 --fast (daemon)" if memory else "hc5 --fast (edit)", **TOOLS}
    for x, (key, label) in zip((28, 253, 360, 540, 650), labels.items()):
        c.rect(x, 24, 16, 16, key, 4)
        c.text(x + 25, 38, label, 18, weight=600)
    for i, (name, values) in enumerate(data.items()):
        y = 60 + i * 150
        c.rect(28, y, 784, 1, "line")
        c.text(28, y + 65, project_label(name), 18, weight=650)
        ratio = values["hc5"] / values["ts7"]
        delta = f"{1-ratio:.1%} less" if memory else f"{1/ratio:.1f}× faster"
        c.text(28, y + 94, delta, 19, "green", 700)
        lo, hi = min(fast[name]), max(fast[name])
        scale = 480 / max(hi, *values.values())
        # Sort a range by its left endpoint and keep both endpoints visible.
        starts = {**values, "fast": lo}
        for j, key in enumerate(sorted(starts, key=starts.get)):
            cy = y + 27 + 24 * j
            value = hi if key == "fast" else values[key]
            width = scale * value
            label = f"{value:,.1f} {unit}"
            if key == "fast" and lo != hi:
                # Show the range of per-file medians without picking a single file.
                c.rect(205 + scale * lo, cy - 3, scale * (hi - lo), 6, key, 2)
                label = f"{lo:,.1f}–{label}"
            else:
                c.rect(205, cy - 7, width, 14, key, 3)
            c.text(round(215 + width), cy + 6, label, 16,
                   "green" if key == "hc5" else "muted", 700 if key == "hc5" else 500)
    c.write("memory" if memory else "time")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    timings = medians("benchmark", "process_ms")
    memory = medians("ram", "peak_rss_bytes", 2**20)
    edits = {name: [median(e["ms"]) for e in p["edits"].values()]
             for name, p in projects("benchmark").items()}
    daemon = {name: [median(p["peak_rss_bytes"]["fast"]) / 2**20]
              for name, p in projects("ram").items()}
    for theme in PALETTES:
        highlights(theme, timings, memory)
        hero(theme, timings["vscode"], edits["vscode"][0])
        comparison(theme, timings, edits)
        comparison(theme, memory, daemon, memory=True)
