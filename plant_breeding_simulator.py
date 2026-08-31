#!/usr/bin/env python3
# Copyright (c) 2026 legume-yield-transferability contributors
# Plant Breeding Simulator - command-line runner.
# Runs a full breeding programme (F1..F12) with GxE scenarios and genomic
# prediction, printing a per-generation table and the champion variety.
# Usage:
#   python plant_breeding_simulator.py --crop chickpea --generations 12 --env Drought
#   python plant_breeding_simulator.py --list-crops

import argparse
import sys
import textwrap

import numpy as np

from simulator import crops
from simulator.engine import run_program, TraitDef, MarkerDef, EnvironmentDef  # noqa: F401  (re-exported for scripting)


def list_crops():
    print("Available crop presets:")
    for p in crops.all_presets().values():
        yield_trait = next((t for t in p["traits"] if t["is_yield"]), p["traits"][-1])
        print(f"  {p['id']:<14} {p['name']:<24} {len(p['traits'])} traits, "
              f"{len(p['markers'])} markers, target: {yield_trait['name']}")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Plant breeding simulator: F1-F12 × GxE, SNP/SSR markers, genomic yield prediction.")
    ap.add_argument("--list-crops", action="store_true", help="Show crop presets and exit")
    ap.add_argument("--crop", default="wheat", help="Crop preset id (default: wheat)")
    ap.add_argument("--generations", type=int, default=8, help="Generations F1..F12 (default 8, max 12)")
    ap.add_argument("--founders", type=int, default=8, help="Founder lines")
    ap.add_argument("--parents", type=int, default=10, help="Selected parents / generation")
    ap.add_argument("--families", type=int, default=10, help="Cross families / generation")
    ap.add_argument("--progeny", type=int, default=20, help="Progeny per cross")
    ap.add_argument("--selfing", type=float, default=None, help="Selfing rate 0-1 (crop default if omitted)")
    ap.add_argument("--mating", choices=["random", "assortative"], default="random")
    ap.add_argument("--select", choices=["gs", "pheno", "index"], default="gs",
                    help="gs = genomic selection (RR-BLUP), pheno = phenotypic, index = multi-trait index")
    ap.add_argument("--env", default="Ideal", help="Selection environment (Ideal/Drought/High Fertility/"
                    "Heat Stress/Low Input/MET)")
    ap.add_argument("--envs", default="Ideal,Drought,High Fertility,Heat Stress,Low Input",
                    help="Environments included in the trial (comma separated)")
    ap.add_argument("--gxe", type=float, default=0.5, help="GxE intensity 0-1 (crossover interactions)")
    ap.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    args = ap.parse_args(argv)

    if args.list_crops:
        list_crops()
        return 0

    preset = crops.get_preset(args.crop)
    if preset is None:
        print(f"Unknown crop '{args.crop}'. Use --list-crops.", file=sys.stderr)
        return 1

    traits = crops.build_trait_defs(preset["traits"])
    markers = crops.build_marker_defs(preset["markers"])
    env_names = [e.strip() for e in args.envs.split(",") if e.strip()]
    envs = [e for e in crops.build_env_defs(preset["environments"]) if e.name in env_names]
    if not envs:
        envs = [crops.build_env_defs(preset["environments"])[0]]
    selfing = args.selfing if args.selfing is not None else preset["default_selfing"]
    generations = max(1, min(args.generations, 12))

    print(f"=" * 78)
    print(f"PLANT BREEDING SIMULATOR — {preset['name']}  (F1 → F{generations})")
    print(f"Markers: {len(markers)} ({sum(m.mtype == 'snp' for m in markers)} SNP, "
          f"{sum(m.mtype == 'ssr' for m in markers)} SSR) · Environments: {', '.join(e.name for e in envs)}")
    print(f"Selection: {args.select} in '{args.env}' · selfing {selfing:.0%} · mating {args.mating} "
          f"· GxE intensity {args.gxe:.0%} · seed {args.seed}")
    print(f"=" * 78)

    res = run_program(
        trait_defs=traits, markers=markers, env_defs=envs,
        n_founders=args.founders, generations=generations,
        n_parents=args.parents, n_families=args.families, n_offspring=args.progeny,
        selfing_rate=selfing, mating_design=args.mating,
        selection_method=args.select, selection_env=args.env,
        gxe_intensity=args.gxe, seed=args.seed,
    )

    print(f"\n{'Gen':<4}{'Label':<6}{'Pop':>6}{'Avg yield':>12}{'Best yield':>12}{'Founder':>10}  Env/method")
    print("-" * 78)
    for g in res["generation_summaries"]:
        print(f"{g['generation']:<4}{g['label']:<6}{g['pop_size']:>6}"
              f"{g['avg_yield']:>12.1f}{g['best_yield']:>12.1f}"
              f"{res['founder']['mean_yield_ideal']:>10.1f}  {g['selection_env']}/{g['selection_method']}")

    c = res["champion"]
    thr = c["thrive"]
    print(f"\nChampion variety: {c['id']}")
    print(f"  Thrive index          : {thr['score']:.0f} / 100"
          f"  (mean {thr['mean_yield']:.1f} · stability {thr['stability']:.0%} · resilience {thr['resilience']:.0%})")
    print(f"  Genetic gain vs founder: {c['improvement_vs_founder'] * 100:+.1f}% across all environments")
    print("  Yield by environment   : " + "  ".join(f"{k}={v:.1f}" for k, v in c["yield_by_env"].items()))
    print("  SNP dosages            : " + "  ".join(f"{k}={v}" for k, v in c["genotype_snp"].items()))
    print("  SSR alleles            : " + "  ".join(f"{k}={'/'.join(v)}" for k, v in c["genotype_ssr"].items()))
    seed = res.get("seed", args.seed)
    print(f"\n(reproduce with: --seed {seed})")
    return 0


if __name__ == "__main__":
    sys.exit(main())