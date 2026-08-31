# Copyright (c) 2026 legume-yield-transferability contributors
# Plant Breeding Simulator - Flask web application.
# Endpoints:
#   GET  /            -> web UI
#   GET  /api/crops   -> crop presets (traits, markers, environments)
#   POST /api/simulate -> run a breeding program (F1..F12) and return results

import io
import json
import secrets

from flask import Flask, jsonify, render_template, request

from simulator import crops
from simulator.engine import run_program, MarkerDef, TraitDef, EnvironmentDef

app = Flask(__name__)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def parse_founder_csv(text):
    """Parse user-uploaded founder genetic data.
    Expected CSV: column 1 = ID (header 'ID'/'Name'/...), then one column per
    marker. SNP columns hold dosages (0/1/2); SSR columns hold allele pairs
    like '120;124' or '120/124'. Rows = founder lines."""
    rows = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if len(rows) < 2:
        return None, None
    header = [c.strip() for c in rows[0].split(",")]
    data = [r.split(",") for r in rows[1:]]
    genotypes, extra_markers = [], {}
    for row in data:
        row = (row + [""] * (len(header) - len(row)))[:len(header)]
        gt = {}
        for j, col in enumerate(header):
            if col.lower() in ("id", "name", "accession", "line", "genotype", ""):
                continue
            val = row[j].strip()
            if not val:
                continue
            if any(s in val for s in (";", "/", "|")):
                sep = ";" if ";" in val else ("/" if "/" in val else "|")
                al = sorted({a.strip() for a in val.split(sep) if a.strip()})
                if len(al) == 1:
                    al = [al[0], al[0]]           # homozygous pair
                else:
                    al = al[:2]
                gt[col] = tuple(sorted(al))
                extra_markers.setdefault(col, ("ssr", al))
            else:
                try:
                    d = int(float(val))
                except ValueError:
                    continue
                if d not in (0, 1, 2):
                    continue
                gt[col] = ("1" if d >= 1 else "0", "1" if d == 2 else "0")
                extra_markers.setdefault(col, ("snp", ["0", "1"]))
        if gt:
            genotypes.append(gt)
    return genotypes if len(genotypes) >= 2 else None, extra_markers


def rehydrate(payload):
    """Convert the UI payload into engine objects."""
    traits = crops.build_trait_defs(payload.get("traits", []))
    markers = crops.build_marker_defs(payload.get("markers", []))
    env_names = payload.get("environments", ["Ideal", "Drought", "High Fertility",
                                             "Heat Stress", "Low Input"])
    all_envs = crops.build_env_defs(crops.ENVIRONMENTS, ) if False else None
    envs = []
    for e in payload.get("env_defs") or _default_env_defs():
        if e["name"] in env_names:
            envs.append(EnvironmentDef(
                e["name"], e.get("description", ""), e.get("multipliers", {}),
                e.get("gxe_strength", 0.0), e.get("noise_scale", 1.0),
                e.get("stress", 0.0), e.get("color", "#27ae60")))
    if not envs:
        envs = [EnvironmentDef("Ideal", "Reference", {})]
    scheme = payload.get("scheme", {})
    return traits, markers, envs, scheme


def _default_env_defs():
    return [e.to_dict() for e in crops.ENVIRONMENTS]


# --------------------------------------------------------------------------
# routes
# --------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/crops")
def api_crops():
    return jsonify(crops.all_presets())


@app.route("/api/defaults")
def api_defaults():
    preset = crops.get_preset("wheat") or crops.custom_crop()
    return jsonify(preset)


@app.route("/api/simulate", methods=["POST"])
def api_simulate():
    payload = request.get_json(force=True)
    traits, markers, envs, scheme = rehydrate(payload)

    # markers may need stretching if the founder CSV introduced new ones
    founder_mode = (payload.get("founders") or {}).get("mode", "auto")
    founder_genotypes = None
    if founder_mode == "csv":
        text = (payload.get("founders") or {}).get("csv", "")
        founder_genotypes, extra = parse_founder_csv(text)
        if founder_genotypes is None:
            return jsonify({"error": "CSV must contain a header row plus at least 2 valid lines "
                                     "(SNP dosage columns 0/1/2 and/or SSR columns like '120;124')."}), 400
        names = {m.name for m in markers}
        for name, (mtype, alleles) in (extra or {}).items():
            if name not in names:
                if mtype == "snp":
                    markers.append(MarkerDef(name, "snp", position=len(markers) * 10 + 5,
                                             effects={}, alleles=["0", "1"]))
                else:
                    markers.append(MarkerDef(name, "ssr", position=len(markers) * 10 + 5,
                                             effects={}, alleles=alleles))

    n_founders = int((payload.get("founders") or {}).get("count", 8))
    n_founders = max(2, min(n_founders, 50))

    seed = int(scheme.get("seed", secrets.randbelow(10 ** 9)))

    try:
        results = run_program(
            trait_defs=traits,
            markers=markers,
            env_defs=envs,
            n_founders=n_founders,
            generations=max(1, min(int(scheme.get("generations", 8)), 12)),
            n_parents=max(2, min(int(scheme.get("n_parents", 10)), 60)),
            n_families=max(1, min(int(scheme.get("n_families", 10)), 60)),
            n_offspring=max(1, min(int(scheme.get("n_offspring", 20)), 100)),
            selfing_rate=float(np_clip(scheme.get("selfing_rate", 0.3), 0.0, 1.0)),
            mating_design=scheme.get("mating_design", "random"),
            selection_method=scheme.get("selection_method", "gs"),
            selection_env=scheme.get("selection_env", "Ideal"),
            gxe_intensity=float(np_clip(scheme.get("gxe_intensity", 0.4), 0.0, 1.0)),
            seed=seed,
            founder_genotypes=founder_genotypes,
        )
    except Exception as exc:  # pragma: no cover - defensive
        return jsonify({"error": f"Simulation failed: {exc}"}), 500

    results["seed"] = seed
    results["crop_id"] = payload.get("crop_id", "custom")
    results["founder_mode"] = founder_mode
    return jsonify(results)


def np_clip(x, lo, hi):
    """Keep the response layer free of numpy imports for edge cases."""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return lo
    return max(lo, min(hi, x))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)