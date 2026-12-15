from statistics import median, geometric_mean


def project_label(name):
    return {"vscode": "VS Code", "webpack": "webpack library", "supabase": "Supabase Studio",
            "t3code": "t3code server"}.get(name, name)


def render(data):
    rows = ["| Project | hc5 | hc5 `--fast` (edit) | TypeScript 7 | bun `--check` | tsrs | Speedup vs TS7 |",
            "|:---|---:|---:|---:|---:|---:|---:|"]
    edits = ["| Project | Edited file | No change | One edit |", "|:---|:---|---:|---:|"]
    ratios = []
    for name, p in data["projects"].items():
        t = {k: median(v) for k, v in p["process_ms"].items()}
        ratio = t["ts7"] / t["hc5"]
        ratios.append(ratio)
        label = project_label(name)
        medians = [median(e["ms"]) for e in p["edits"].values()]
        fast = f"{min(medians):.1f}"
        if len(medians) > 1:
            fast += f"–{max(medians):.1f}"
        rows.append(f'| {label} | **{t["hc5"]:,.1f}** | {fast} | {t["ts7"]:,.1f} | '
                    f'{t["bun"]:,.1f} | {t["tsrs"]:,.1f} | **{ratio:.1f}×** |')
        for path, e in p["edits"].items():
            edits.append(f'| {label} | `{path.split("/")[-1]}` | {median(p["warm_ms"]):.1f} | '
                         f'**{median(e["ms"]):.1f}** |')
    return "\n".join(rows + ["", f"Geometric mean speedup over TypeScript 7 is **{geometric_mean(ratios):.1f}×**.",
                             "", "### hc5 `--fast` after startup (ms)", ""] + edits)


def render_ram(data):
    rows = ["| Project | hc5 | hc5 `--fast` (daemon) | TypeScript 7 | bun `--check` | tsrs |",
            "|:---|---:|---:|---:|---:|---:|"]
    for name, project in data["projects"].items():
        samples = project["peak_rss_bytes"]
        cells = [project_label(name)]
        for key in ("hc5", "fast", "ts7", "bun", "tsrs"):
            value = f"{median(samples[key]) / 2**20:,.1f}"
            cells.append(f"**{value}**" if key == "hc5" else value)
        rows.append("| " + " | ".join(cells) + " |")
    return "\n".join(rows)
