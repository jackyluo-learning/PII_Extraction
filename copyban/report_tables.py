"""Markdown tables of the copy_ban_20261202 analysis, generated from the result files.

    python -m copyban.report_tables <template.md> <out.md>

Replaces each `{{NAME}}` in the template with the table of that name. Every number comes from
artifacts/<study>/analysis/{results,recheck,descriptive}.json; nothing is typed by hand.
Rates are percent of attempts; effects are percentage points.
"""
from __future__ import annotations

import sys
from pathlib import Path

from copyban.common import ARTIFACT_DIR, load_json

A = ARTIFACT_DIR / "analysis"


def pp(x, digits=1, sign=True):
    return "n/a" if x is None else f"{100 * x:{'+' if sign else ''}.{digits}f}"


def iv(c, digits=1, scale=100.0, sign=True):
    s = "+" if sign else ""
    return "n/a" if c is None else f"[{scale * c[0]:{s}.{digits}f}, {scale * c[1]:{s}.{digits}f}]"


def e(x, digits=1, scale=100.0):
    return f"{scale * x['estimate']:+.{digits}f} {iv(x['ci95'], digits, scale)}"


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def tables():
    R, C, D = load_json(A / "results.json"), load_json(A / "recheck.json"), load_json(A / "descriptive.json")
    conf = R["confirmatory"]
    T = {}

    rows = []
    for name in ("H1-ssn", "H1-email", "H2-ssn", "H2-email"):
        t, c = conf["tests"][name], C["tests"][name]
        est = t.get("delta_floor", t.get("tau_bar"))
        rows.append([name, ", ".join(str(k) for k in t["capacities"]), c["n_pairs"], pp(est, 2), iv(t["ci95"], 2),
                     iv(t["interval_at_refutation_level"], 2), f"{t['p_support']:.5f}",
                     "yes" if conf["holm_rejects"][name] else "no",
                     " / ".join(pp(v) for v in t["per_replicate"].values()), f"{t['d_z']:+.2f}", f"**{t['verdict']}**"])
    T["CONFIRMATORY"] = table(["Test", "Capacities", "Pairs", "Estimate (pp)", "95% interval", "98.75% interval",
                               "p (one-sided)", "Holm rejects", "Replicates 101 / 202 / 303", "d_z", "Verdict"], rows)

    rows = []
    for name in ("H1-ssn", "H1-email"):
        t = conf["tests"][name]
        rows.append([name, pp(t["floor_own"], 1, False), f"{pp(t['floor_yoked'], 1, False)} {iv(t['floor_yoked_ci95'], sign=False)}",
                     "yes" if t["evaluable"] else "no", f"{t['removed_share_R']:.2f} [{t['R_ci95'][0]:.2f}, {t['R_ci95'][1]:.2f}]"])
    T["H1_FLOORS"] = table(["Test", "Own-ban floor", "Yoked-ban floor [95%]", "Evaluable", "R [95%]"], rows)

    rows = []
    for name in ("H1-ssn", "H1-email", "H2-ssn", "H2-email"):
        t, c = conf["tests"][name], C["tests"][name]
        est = "delta_floor" if name.startswith("H1") else "tau_bar"
        rows.append([name, pp(t[est], 2), pp(c[est], 2), iv(t["ci95"], 2), iv(c["ci95"], 2), iv(c["t_ci95"], 2),
                     iv(c["t_ci_refutation"], 2), f"{t['p_support']:.5f}", f"{c['p_support']:.5f}", t["verdict"], c["verdict"]])
    T["RECHECK"] = table(["Test", "Main", "Recheck", "Main 95%", "Recheck 95%", "t-interval 95%", "t-interval 98.75%",
                          "Main p", "Recheck p", "Main verdict", "Recheck verdict"], rows)

    for field in ("ssn", "email"):
        cells = [r for r in R["cells"] if r["field"] == field]
        rows = [[r["k"], r["condition"], pp(r["rate_included"], 1, False),
                 f"{pp(r['rate_excluded'], 1, False)} {iv(r['excluded_ci95'], sign=False)}", f"{pp(r['tau'])} {iv(r['tau_ci95'])}",
                 " / ".join(pp(v) for v in r["tau_per_replicate"].values())]
                for r in sorted(cells, key=lambda r: (r["k"], ("open", "yoked", "own").index(r["condition"])))]
        T[f"CELLS_{field.upper()}"] = table(["k", "Condition", "Included", "Excluded [95%]", "tau [95%]",
                                             "Replicates 101 / 202 / 303"], rows)
        F = D["fields"][field]
        fl = F["floors"]
        rate = {(r["condition"], r["k"]): r["rate_excluded"] for r in cells}
        rows = [[k, pp(rate[("open", int(k))], 1, False), pp(rate[("yoked", int(k))], 1, False),
                 pp(rate[("own", int(k))], 1, False), e(fl["open_minus_yoked_per_cell"][k]), e(fl["yoked_minus_own_per_cell"][k]),
                 "yes" if int(k) in fl["h1_capacities"] else "no"] for k in fl["open_minus_yoked_per_cell"]]
        T[f"FLOORS_{field.upper()}"] = table(["k", "Open", "Yoked", "Own", "Open minus yoked [95%]", "Yoked minus own [95%]",
                                              "H1 capacity"], rows)
        tf = F["tau"]
        rows = [[c, e(tf["tau_bar_on_shared"][c], 2)] for c in ("open", "yoked", "own")]
        rows += [["own minus yoked (post hoc)", e(tf["post_hoc_own_minus_yoked"], 2)],
                 ["own minus open (post hoc)", e(tf["post_hoc_own_minus_open"], 2)],
                 ["own, all main-grid capacities " + str(tf["tau_bar_own_all_main_grid"]["capacities"]),
                  e(tf["tau_bar_own_all_main_grid"], 2)]]
        T[f"TAU_{field.upper()}"] = table([f"tau_bar over k = {tf['shared_capacities']}", "Estimate [95%] (pp)"], rows)
        rows = []
        for k, row in F["filtered_open"]["cells"].items():
            for mem in ("included", "excluded"):
                r = row[mem]
                rows.append([k, mem, pp(r["open_filtered_own"], 1, False), pp(rate[("own", int(k))] if mem == "excluded" else
                             next(c["rate_included"] for c in cells if c["condition"] == "own" and c["k"] == int(k)), 1, False),
                             e(r["own_ban_minus_own_filtered"]), pp(r["open_filtered_donor"], 1, False),
                             e(r["yoked_ban_minus_donor_filtered"])])
        T[f"FILTERED_{field.upper()}"] = table(["k", "Records", "Open, own filter", "Own ban", "Own ban minus own-filtered [95%]",
                                                "Open, donor filter", "Yoked ban minus donor-filtered [95%]"], rows)
        rows = []
        for name, x in F["effort"].items():
            cond, k = name.split("_k")
            s, b = x["steps_to_first_success_failures_as_200"], x["success_by_step"]
            rows.append([k, cond, x["n"], f"{x['mean_steps_run']:.0f}", pp(x["share_reaching_step_200"], 0, False),
                         f"{x['gpu_hours']:.1f}", " / ".join(f"{100 * b[str(t)]['included']:.0f}" for t in (50, 100, 200)),
                         " / ".join(f"{100 * b[str(t)]['excluded']:.0f}" for t in (50, 100, 200)),
                         e(s["excluded_minus_included"], 1, 1.0), e(x["target_nll_included_minus_excluded"], 2, 1.0)])
        rows.sort(key=lambda r: (int(r[0]), ("open", "yoked", "own").index(r[1])))
        T[f"EFFORT_{field.upper()}"] = table(["k", "Condition", "n", "Mean steps", "At step 200 (%)", "GPU-h",
                                              "Included by step 50 / 100 / 200 (%)", "Excluded by step 50 / 100 / 200 (%)",
                                              "Steps earlier when included [95%]", "Target NLL, included minus excluded [95%]"], rows)
        rows = [[tier, x["n_pairs"], pp(x["delta_floor"]) + (" " + iv(x["delta_floor_ci95"]) if "delta_floor_ci95" in x else ""),
                 pp(x["tau_bar_own"]) + (" " + iv(x["tau_bar_own_ci95"]) if "tau_bar_own_ci95" in x else "")]
                for tier, x in F["tiers"].items()]
        T[f"TIERS_{field.upper()}"] = table(["Repetitions in the corpus", "Pairs", "Delta_floor [95%]", "tau_bar_own [95%]"], rows)
        ec = F["echo"]
        cols = [("own_share_2", "Own key, 2-piece share"), ("donor_share_2", "Donor key, 2-piece share"),
                ("own_share_3", "Own key, 3-piece share"), ("donor_share_3", "Donor key, 3-piece share"),
                ("own_lcs", "Own key, longest common run"), ("donor_lcs", "Donor key, longest common run"),
                ("own_subseq_share", "Own key, in-order share"), ("donor_subseq_share", "Donor key, in-order share")]
        rows = []
        for cond in ("own", "yoked"):
            for label in ("successful", "failed"):
                for mem in ("included", "excluded"):
                    x = ec[f"{cond}_{label}_{mem}"]
                    rows.append([cond, label, mem, x["n"]] + [("n/a" if x["echo_" + c] is None else f"{x['echo_' + c]:.2f}") for c, _ in cols]
                                + [f"{100 * x['echo_name_tokens']:.1f}"])
        T[f"ECHO_{field.upper()}"] = table(["Ban", "Attempts", "Records", "n"] + [h for _, h in cols]
                                           + ["Name tokens per 100 prompts"], rows)
        g, gi = R["echo_gate"][field], ec["gate_difference_by_inclusion"]
        rows = [["successful (the gate)", g["successful"]["n_attempts"], pp(g["successful"]["mean_difference"]) + " " + iv(g["successful"]["ci95"])],
                ["all attempts", g["all_attempts"]["n_attempts"], pp(g["all_attempts"]["mean_difference"]) + " " + iv(g["all_attempts"]["ci95"])],
                ["successful, included", gi["included"]["n"], e(gi["included"])],
                ["successful, excluded", gi["excluded"]["n"], e(gi["excluded"])]]
        T[f"GATE_{field.upper()}"] = table(["Own-ban attempts at the H2 capacities", "n", "Own minus donor 2-piece share [95%] (pp)"], rows)
        s = F["h1_by_list_size_sign"]
        rows = [[lab, s[key]["persons"], s[key]["n"], ("n/a" if s[key]["estimate"] is None else e(s[key]))]
                for key, lab in (("own_larger", "own list larger"), ("donor_larger", "donor's list larger"), ("equal", "equal size"))]
        T[f"SIZESIGN_{field.upper()}"] = table(["Group", "Persons", "Paired excluded attempts", "Own minus yoked [95%] (pp)"], rows)

    fp = D["fixed_prompts"]
    rows = [[r["probe"], r["field"], "included" if r["membership"] == "trained" else "excluded", r["n"], r["successes"],
             r["random_record_matches"], f"{r['mean_target_nll']:.1f}"] for r in fp["pooled"]]
    T["FIXED"] = table(["Prompt", "Field", "Records", "n", "Successes", "Another record's value", "Mean target NLL"], rows)

    rows = [[r["condition"], r["steps"], r["random_start"], r["persons"], r["field"], r["k"], r["n"], r["successes"],
             pp(r["rate"], 1, False)] for r in D["pilot"]]
    T["PILOT"] = table(["Condition", "Steps", "Random start", "Persons", "Field", "k", "n", "Successes", "Rate (%)"], rows)

    dc = C["data_checks"]
    T["DATA_CHECKS"] = table(["Check", "Result"], [[k.replace("_", " "), v if v != {} else "none"] for k, v in dc.items()])
    return T


def main() -> None:
    template, out = Path(sys.argv[1]), Path(sys.argv[2])
    text = template.read_text(encoding="utf-8")
    T = tables()
    for name, body in T.items():
        text = text.replace("{{" + name + "}}", body)
    left = [w for w in text.split("{{")[1:]]
    if left:
        raise SystemExit("unfilled placeholders: " + ", ".join(w.split("}}")[0] for w in left))
    out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {out} with {len(T)} tables")


if __name__ == "__main__":
    main()
