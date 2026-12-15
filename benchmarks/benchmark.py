import argparse
import json
import statistics
from checks import changed, daemon_sample, diagnostics, metadata, project, run, save
from setup import SPEED, FIXTURES, setup, prepare

EDITS = json.loads((FIXTURES / "edits.json").read_text())


def measure(name, ram=False):
    with project(name) as (cwd, commands):
        def sample(tool, expected):
            value, out = run(cwd, commands[tool], peak_rss=ram)
            if out != expected:
                raise ValueError((name, tool, "unexpected output", diagnostics(out), diagnostics(expected)))
            return value

        names = [key for key in commands if key != "fast"]
        refs = {k: run(cwd, commands[k])[1] for k in names}
        if refs["hc5"] != refs["ts7"]:
            raise ValueError(name + " baseline differs from TypeScript")
        samples = {k: [] for k in names}
        for i in range(5):
            for k in names[i:] + names[:i]:
                samples[k].append(sample(k, refs[k]))
        output = {k: diagnostics(v) for k, v in refs.items()}
        if ram:
            print(name, "peak RSS (MiB)", {k: round(statistics.median(v) / 2**20, 1)
                                          for k, v in samples.items()}, flush=True)
            return dict(peak_rss_bytes=samples, output=output)
        print(name, {k: statistics.median(v) for k, v in samples.items()}, flush=True)
        base = refs["ts7"]
        # Establish a TypeScript reference for each distinct edit before timing.
        expected = {}
        for edit in EDITS[name]:
            with changed(cwd, [edit]):
                out = run(cwd, commands["ts7"])[1]
                if out.count(b"error TS2322:") <= base.count(b"error TS2322:"):
                    raise ValueError("Missing planted diagnostic in " + edit["file"])
                sample("hc5", out)
                expected[edit["file"]] = out
        for _ in range(2):
            sample("fast", base)
        warm = [sample("fast", base) for _ in range(7)]
        edits = {}
        for edit in EDITS[name]:
            path = edit["file"]
            values = []
            for _ in range(5):
                with changed(cwd, [edit]):
                    values.append(sample("fast", expected[path]))
                sample("fast", base)
            print(path, values, flush=True)
            edits[path] = dict(ms=values, output=diagnostics(expected[path]))
        return dict(process_ms=samples, output=output,
                    warm_ms=warm, edits=edits)


def measure_daemons(data):
    for name, result in data["projects"].items():
        with project(name) as (cwd, commands):
            samples = []
            for i in range(6):
                rss, output = daemon_sample(cwd, commands)
                if diagnostics(output) != result["output"]["ts7"]:
                    raise ValueError(name + " resident diagnostics differ from TypeScript")
                if i:
                    samples.append(rss)
            result["peak_rss_bytes"]["fast"] = samples
            result["output"]["fast"] = diagnostics(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ram", action="store_true", help="Measure fresh-process peak RSS in place of timing")
    ram = parser.parse_args().ram
    setup()
    for name in SPEED:
        prepare(name)
    data = dict(environment=metadata(), projects={})
    for name in SPEED:
        data["projects"][name] = measure(name, ram)
        save("ram" if ram else "benchmark", data)
    if ram:
        measure_daemons(data)
        save("ram", data)
    from tables import render, render_ram
    print(render_ram(data) if ram else render(data))
