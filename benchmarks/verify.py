import json
import re
import sys
from contextlib import ExitStack
from checks import changed, diagnostics, metadata, project, run, save
from setup import PARITY, FIXTURES, setup

# Keep repeated diagnostics and include global errors with no source position.
HEADER = re.compile(rb"^(?:(.+)\((\d+),(\d+)\): )?(error|warning) (TS\d+):", re.M)


def locations(out):
    keys = sorted(HEADER.findall(out))
    if out and not keys:
        raise ValueError(out[:300])
    return keys


def verify(name):
    suite = json.loads((FIXTURES / "mutations" / (name + ".json")).read_text())
    rows = []
    with project(name) as (cwd, commands):
        def output(key):
            return run(cwd, commands[key])[1]

        def compare(kind, case_id):
            ts, cold, fast = (output(k) for k in ("ts7", "hc5", "fast"))
            row = dict(kind=kind, id=case_id, ts7=diagnostics(ts), hc5=diagnostics(cold),
                       fast=diagnostics(fast), exact=ts == cold == fast,
                       locations=locations(ts) == locations(cold), consistent=cold == fast)
            if not row["exact"]:
                row["difference"] = {k: v.decode() for k, v in (("ts7", ts), ("hc5", cold), ("fast", fast))}
            rows.append(row)
            return ts

        base = compare("baseline", "baseline")
        rows[-1]["restored"] = output("fast") == base
        for case in suite["mutations"]:
            with changed(cwd, case["edits"], case.get("atomic", False)):
                compare("mutation", case["id"])
            rows[-1]["restored"] = output("fast") == base

        with ExitStack() as stack:
            for step in suite["sequence"]:
                if step.get("restore_all"):
                    stack.close()
                else:
                    stack.enter_context(changed(cwd, step["edits"], step.get("atomic", False)))
                compare("sequence", step["id"])
        rows[-1]["restored"] = output("fast") == base

        exact = sum(row["exact"] for row in rows)
        matching = sum(row["locations"] and row["consistent"] and row.get("restored", True)
                       for row in rows)
        print(f"{name}: {matching}/{len(rows)} codes and locations, {exact} byte-identical", flush=True)
        return rows


if __name__ == "__main__":
    setup()
    report = {"environment": metadata(), "projects": {}}
    for name in PARITY:
        report["projects"][name] = verify(name)
        save("verification", report)
    rows = [row for group in report["projects"].values() for row in group]
    mutations = [r for r in rows if r["kind"] == "mutation"]
    print(f'{len(rows)} cases, {sum(r["exact"] for r in rows)} byte-identical, '
          f'{sum(bool(r["ts7"]["count"]) for r in mutations)}/{len(mutations)} individual mutations produced errors')
    if len(rows) != 200 or any(not r["locations"] or not r["consistent"]
                               or not r.get("restored", True) for r in rows):
        sys.exit("Diagnostic or daemon mismatch. See .cache/verification.json")
    if "--strict" in sys.argv and any(not r["exact"] for r in rows):
        sys.exit("Diagnostic text differed. See .cache/verification.json")
