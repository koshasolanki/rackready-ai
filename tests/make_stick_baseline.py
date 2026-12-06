"""Writes the stick-built baseline (run once on main before a DSX POD change; the test compares against it)."""
import json
import sys
from copy import deepcopy

import engine as E
import platforms as PL


def snapshot() -> dict:
    out = {}
    for name, p in E.PRESETS.items():
        for plat in [None] + list(PL.PLATFORMS):
            i = deepcopy(p)
            if plat:
                i["platform"] = plat
            r = E.run_model(i)
            if r.get("mode") != "greenfield":
                continue
            d = r["design"]
            row = {k: round(float(d[k]), 2) for k in ("capex", "capex_all", "it_mw", "racks", "it_hw")}
            row["rfs"] = round(float(r["cx"]["schedule"]["sc"]), 4)
            row["lines"] = {x["key"]: round(float(x["amount"]), 2) for x in d["cost_lines"]["rows"]}
            row["warnings"] = len(r["warnings"])
            out[f"{name}|{plat or 'preset'}"] = row
    return out


if __name__ == "__main__":
    json.dump(snapshot(), open(sys.argv[1], "w"), indent=1, sort_keys=True)
