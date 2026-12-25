"""Post-hoc robustness check. Use full commands before joining outcome data."""
import argparse
import csv
import json
import re
import shlex
from pathlib import Path
import numpy as np
import pandas as pd
from events import sweagent, openhands, classify
from study import load, OUT, ROOT, AGENTS, METRICS, SEED, compare, holm, describe, paired

KEY = ["agent", "instance_id"]


def query_kind(cmd):
    """Conservative allowlist. Never execute the command or match a substring in a script."""
    line = re.sub(r'^(?:cd\s+\S+\s*&&\s*)+', '', cmd.strip())
    if "\n" in line:
        return ""
    line = re.sub(r'\s*\|\s*(?:head|tail)\s+-\d+$', '', line)
    try:
        args = shlex.split(line)
    except ValueError:
        return ""
    if len(args) == 3 and args[0] in ("python", "python3") and args[1] == "-c":
        expr = args[2]
        if re.fullmatch(r"""import (\w+)(?: as (\w+))?;\s*print\((?:['"][\w :.-]+['"],\s*)?(?(2)\2|\1)\.(?:__version__|VERSION|version|get_version\(\))\)""", expr):
            return "library_version"
        return ""
    if re.fullmatch(r"python[23]?(?: -m (?:django|pytest))? --version", line):
        return "tool_version"
    if re.fullmatch(r"(?:(?:python3? )?(?:(?:\./|tests/)?runtests\.py|bin/test|setup\.py test)|python3? -m (?:django test|pytest|sympy\.testing\.runtests)) (?:--help|-h)", line):
        return "help"
    return ""


def extract():
    # Never use truncated command summaries to infer a pure query.
    with (ROOT/"actions.csv").open(encoding="utf8") as f:
        actions = list(csv.DictReader(f))
    frames, examples = [], []
    for agent, task in dict.fromkeys((r["agent"], r["instance_id"]) for r in actions):
        raw = json.loads((Path("data/raw")/agent/(task+".json")).read_bytes())
        adapter = sweagent if agent == "sweagent" else openhands
        tests = excluded = 0
        for step, (index, cmd, _, _) in enumerate(adapter(raw), 1):
            if classify(cmd)[0] != "test":
                continue
            tests += 1
            kind = query_kind(cmd)
            if kind:
                excluded += 1
                examples.append((agent, task, step, index, kind))
        frames.append((agent, task, tests, excluded))
    pd.DataFrame(examples, columns=KEY+["step","source_index","query"]).to_csv(
        ROOT/"queries.csv", index=False, lineterminator="\n")
    return pd.DataFrame(frames, columns=KEY+["tests","queries"])


def main(tables_only=False):
    counts = (pd.read_csv(ROOT/"test_rates.csv")[KEY+["tests","queries"]]
              if tables_only else extract())
    d = load().merge(counts, on=KEY, how="left", validate="one_to_one")
    np.testing.assert_allclose(d.tests/d.n_steps, d.test_rate)
    d["narrow"] = (d.tests-d.queries)/d.n_steps
    if not d.narrow.between(0,1).all():
        raise ValueError("incomplete counts")
    if not tables_only:
        d[KEY+["n_steps","tests","queries","test_rate","narrow"]].to_csv(
            ROOT/"test_rates.csv", index=False, float_format="%.12g", lineterminator="\n")
    d["test_rate"] = d.narrow
    rng = np.random.default_rng(SEED)
    rows, summaries = [], []
    for agent in AGENTS:
        a = d[d.agent==agent]
        for flag in (True,False):
            g = a[a.resolved==flag]
            summaries.append(dict(agent=agent,resolved=flag,tests=g.tests.sum(),
                                  queries=g.queries.sum(),affected=(g.queries>0).sum(),
                                  **describe(g.test_rate)))
        for scenario in ("narrow","narrow_no_truncation"):
            if scenario != "narrow" and not a.truncated.eq("True").any():
                continue
            group = a if scenario=="narrow" else a[a.truncated!="True"]
            family = []
            for m in METRICS:
                x,y = [group.loc[group.resolved==flag,m].to_numpy(float) for flag in (True,False)]
                family.append(dict(agent=agent,scenario=scenario,metric=m,
                                   **compare(x,y,m=="hunk_overlap",rng)))
            for row,p in zip(family,holm([r["p"] for r in family])):
                rows.append(dict(**row,p_holm=p))
    for name,table in [("narrow_descriptive",pd.DataFrame(summaries)),
                       ("narrow_tests",pd.DataFrame(rows)),("narrow_paired",paired(d))]:
        table.to_csv(OUT/(name+".csv"),index=False,float_format="%.12g",lineterminator="\n")
    print(pd.DataFrame(summaries).to_string(index=False))
    print(pd.DataFrame(rows).query("metric=='test_rate'").to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tables-only",action="store_true")
    main(parser.parse_args().tables_only)
