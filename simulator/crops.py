# Copyright (c) 2026 legume-yield-transferability contributors
# Crop presets: morphological trait panels + SNP/SSR marker sets + environments.
# Effects are per copy of the "alternate" allele (SNP allele '1' / first SSR allele).

from .engine import TraitDef, MarkerDef, EnvironmentDef


ENVIRONMENTS = [
    EnvironmentDef("Ideal", "Optimal water, nutrients & temperature; no stress.",
                   multipliers={"*": 1.0}, gxe_strength=0.0, noise_scale=1.0,
                   stress=0.00, color="#2ecc71"),
    EnvironmentDef("Drought", "Terminal drought: water-limited season.",
                   multipliers={"*": 0.62}, gxe_strength=0.80, noise_scale=1.30,
                   stress=0.85, color="#e67e22"),
    EnvironmentDef("High Fertility", "High-input: intensive fertilizer & irrigation.",
                   multipliers={"*": 1.25}, gxe_strength=0.35, noise_scale=1.10,
                   stress=0.00, color="#2980b9"),
    EnvironmentDef("Heat Stress", "Heat waves during flowering / grain fill.",
                   multipliers={"*": 0.78}, gxe_strength=0.65, noise_scale=1.25,
                   stress=0.60, color="#e74c3c"),
    EnvironmentDef("Low Input", "Marginal soil, low external inputs.",
                   multipliers={"*": 0.70}, gxe_strength=0.50, noise_scale=1.20,
                   stress=0.50, color="#95a5a6"),
]


def _crop(cid, name, description, traits, snps, ssrs, default_selfing=0.3,
          mating="random", notes=""):
    """Compose a crop preset. `traits`: list of (name, units, intercept, h2, weight, is_yield).
    `snps`: list of (name, pos, {trait: effect}). `ssrs`: (name, pos, alleles, yield_effect)."""
    trait_defs = [TraitDef(n, u, i, h, w) for n, u, i, h, w, _ in traits]
    markers = []
    for sname, spos, eff in snps:
        fx = {}
        for tname, a in eff.items():
            fx[tname] = {"1": float(a)}
        markers.append(MarkerDef(sname, "snp", spos, effects=fx, alleles=["0", "1"]))
    for sname, spos, alleles, sfyx in ssrs:
        fx = {t.name: {alleles[0]: float(sfyx), alleles[1]: 0.0}
              for t in trait_defs if "Yield" in t.name}
        markers.append(MarkerDef(sname, "ssr", spos, effects=fx, alleles=alleles))
    yield_trait = next((t for t in trait_defs if "Yield" in t.name), trait_defs[-1])
    is_yield = [t.name == yield_trait.name for t in trait_defs]
    return {
        "id": cid, "name": name, "description": description,
        "traits": [dict(t.to_dict(), is_yield=y) for t, y in zip(trait_defs, is_yield)],
        "markers": [m.to_dict() for m in markers],
        "environments": [e.to_dict() for e in ENVIRONMENTS],
        "default_selfing": default_selfing, "default_mating": mating, "notes": notes,
        # a fresh marker-effects matrix per trait (what the UI edits);
        # for SSR markers the relevant effect sits on the first listed allele
        "marker_trait_matrix": {t.name: {m.name: (m.effects.get(t.name, {}).get(m.alleles[0], 0.0)
                                                  if m.mtype == "ssr" else m.effects.get(t.name, {}).get("1", 0.0))
                                         for m in markers} for t in trait_defs},
    }


PRESETS = [
    _crop(
        "wheat", "Wheat (Triticum)", "Self-pollinated cereal; F2-F6 SSD/line selection.",
        [("Plant Height", "cm", 90, 0.45, 1.0, False),
         ("Days to Flowering", "days", 95, 0.60, 1.0, False),
         ("Tillers per Plant", "no.", 8, 0.30, 1.0, False),
         ("Spike Length", "cm", 10, 0.50, 1.0, False),
         ("Grains per Spike", "no.", 45, 0.40, 1.0, False),
         ("1000-Grain Weight", "g", 42, 0.60, 1.0, False),
         ("Grain Yield", "q/ha", 45, 0.42, 3.0, True)],
        [("W-YLD1", 15, {"Grain Yield": 3.5}), ("W-YLD2", 32, {"Grain Yield": -2.2}),
         ("W-YLD3", 48, {"Grain Yield": 4.1, "1000-Grain Weight": 2.5}),
         ("W-HGT1", 61, {"Plant Height": 6.0, "Grain Yield": -1.0}),
         ("W-YLD4", 79, {"Grain Yield": 1.8}), ("W-YLD5", 96, {"Grain Yield": -1.5})],
        [("Wms-1", 24, ["120", "124"], 1.7), ("Wms-2", 87, ["178", "184"], 2.3)],
        default_selfing=0.7, mating="random",
        notes="Classic selfing scheme: bulk F2, then single-seed descent to near-homozygous F6+ lines."),
    _crop(
        "maize", "Maize (Zea mays)", "Cross-pollinated; reciprocal recurrent selection.",
        [("Plant Height", "cm", 220, 0.40, 1.0, False),
         ("Days to Silking", "days", 65, 0.55, 1.0, False),
         ("Leaf Length", "cm", 85, 0.45, 1.0, False),
         ("Cob Length", "cm", 18, 0.45, 1.0, False),
         ("Kernel Rows", "no.", 14, 0.35, 1.0, False),
         ("100-Kernel Weight", "g", 30, 0.50, 1.0, False),
         ("Grain Yield", "q/ha", 85, 0.35, 3.0, True)],
        [("M-Y1", 12, {"Grain Yield": 6.8}), ("M-Y2", 29, {"Grain Yield": -4.2}),
         ("M-EAR1", 47, {"Cob Length": 2.0, "Grain Yield": 1.9}),
         ("M-Y3", 63, {"Grain Yield": 3.4}), ("MY-PH1", 78, {"Plant Height": 12.0}),
         ("M-Y4", 92, {"Grain Yield": -2.1})],
        [("phi027", 22, ["150", "152"], 3.2), ("bnlg439", 71, ["200", "206"], 2.1)],
        default_selfing=0.15, mating="assortative",
        notes="Cross-pollinator: assortative (elite x elite) mating mimics recurrent selection."),
    _crop(
        "rice", "Rice (Oryza sativa)", "Self-pollinated; pedigree method.",
        [("Plant Height", "cm", 110, 0.45, 1.0, False),
         ("Days to Flower", "days", 90, 0.60, 1.0, False),
         ("Tillers per Plant", "no.", 12, 0.40, 1.0, False),
         ("Panicle Length", "cm", 25, 0.50, 1.0, False),
         ("Grains per Panicle", "no.", 130, 0.40, 1.0, False),
         ("1000-Grain Weight", "g", 25, 0.55, 1.0, False),
         ("Grain Yield", "q/ha", 60, 0.40, 3.0, True)],
        [("R-Y1", 14, {"Grain Yield": 4.5}), ("R-GNP1", 33, {"Grains per Panicle": 6.0, "Grain Yield": 1.6}),
         ("R-Y2", 51, {"Grain Yield": -3.1}), ("R-PH1", 66, {"Plant Height": 8.0}),
         ("R-Y3", 82, {"Grain Yield": 3.8}), ("R-Y4", 99, {"Grain Yield": 2.4})],
        [("RM-1", 26, ["120", "122"], 2.6), ("RM-2", 89, ["180", "184"], 1.9)],
        default_selfing=0.75, mating="random",
        notes="Pedigree method with high selfing; panicle & grain traits co-selected."),
    _crop(
        "soybean", "Soybean (Glycine max)", "Self-pollinated; early-generation yield testing.",
        [("Plant Height", "cm", 75, 0.40, 1.0, False),
         ("Days to Flower", "days", 55, 0.55, 1.0, False),
         ("Pods per Plant", "no.", 60, 0.35, 1.0, False),
         ("Seeds per Pod", "no.", 3, 0.30, 1.0, False),
         ("100-Seed Weight", "g", 16, 0.55, 1.0, False),
         ("Seed Yield", "q/ha", 28, 0.40, 3.0, True)],
        [("S-Y1", 11, {"Seed Yield": 2.4}), ("S-POD1", 30, {"Pods per Plant": 6.0, "Seed Yield": 1.0}),
         ("S-Y2", 49, {"Seed Yield": -1.8}), ("S-Y3", 68, {"Seed Yield": 2.1}),
         ("S-HGT1", 84, {"Plant Height": 6.0}), ("S-Y4", 97, {"Seed Yield": 1.3})],
        [("Satt1", 21, ["120", "124"], 1.1), ("Satt2", 75, ["150", "156"], 0.9)],
        default_selfing=0.8, mating="random",
        notes="High selfing; yield tested in replicated early-generation trials (MET)."),
    _crop(
        "chickpea", "Chickpea (Cicer arietinum)", "Self-pollinated; desi & kabuli ideotypes.",
        [("Plant Height", "cm", 45, 0.40, 1.0, False),
         ("Days to Flower", "days", 78, 0.55, 1.0, False),
         ("Pods per Plant", "no.", 45, 0.35, 1.0, False),
         ("Seeds per Pod", "no.", 1.2, 0.25, 1.0, False),
         ("100-Seed Weight", "g", 22, 0.55, 1.0, False),
         ("Seed Yield", "q/ha", 14, 0.35, 3.0, True)],
        [("C-Y1", 13, {"Seed Yield": 1.6}), ("C-POD1", 34, {"Pods per Plant": 4.0, "Seed Yield": 0.6}),
         ("C-Y2", 52, {"Seed Yield": -1.2}), ("C-FL1", 70, {"Days to Flower": -4.0}),
         ("C-Y3", 85, {"Seed Yield": 1.4}), ("C-Y4", 98, {"Seed Yield": 0.9})],
        [("Ca1", 25, ["180", "184"], 0.7), ("Ta1", 88, ["200", "204"], 0.5)],
        default_selfing=0.85, mating="random",
        notes="Drought-prone environments: GxE selection strongly rewarded."),
    _crop(
        "lentil", "Lentil (Lens culinaris)", "Self-pollinated; short-season crop.",
        [("Plant Height", "cm", 35, 0.40, 1.0, False),
         ("Days to Flower", "days", 65, 0.55, 1.0, False),
         ("Pods per Plant", "no.", 40, 0.35, 1.0, False),
         ("Seeds per Pod", "no.", 1.1, 0.25, 1.0, False),
         ("100-Seed Weight", "g", 2.4, 0.55, 1.0, False),
         ("Seed Yield", "q/ha", 11, 0.35, 3.0, True)],
        [("L-Y1", 12, {"Seed Yield": 1.3}), ("L-Y2", 33, {"Seed Yield": -0.9}),
         ("L-POD1", 54, {"Pods per Plant": 3.5, "Seed Yield": 0.5}),
         ("L-Y3", 74, {"Seed Yield": 1.1}), ("L-Y4", 91, {"Seed Yield": 0.7})],
        [("Lc1", 26, ["140", "142"], 0.6), ("Lc2", 82, ["210", "214"], 0.4)],
        default_selfing=0.85, mating="random"),
    _crop(
        "pea", "Field Pea (Pisum sativum)", "Self-pollinated; cool-season legume.",
        [("Plant Height", "cm", 70, 0.40, 1.0, False),
         ("Days to Flower", "days", 60, 0.55, 1.0, False),
         ("Pods per Plant", "no.", 30, 0.35, 1.0, False),
         ("Seeds per Pod", "no.", 5, 0.30, 1.0, False),
         ("100-Seed Weight", "g", 22, 0.55, 1.0, False),
         ("Seed Yield", "q/ha", 18, 0.35, 3.0, True)],
        [("P-Y1", 11, {"Seed Yield": 2.0}), ("P-POD1", 31, {"Pods per Plant": 3.0, "Seed Yield": 0.8}),
         ("P-Y2", 50, {"Seed Yield": -1.5}), ("P-Y3", 69, {"Seed Yield": 1.7}),
         ("P-HGT1", 86, {"Plant Height": 7.0}), ("P-Y4", 97, {"Seed Yield": 1.2})],
        [("Ps1", 22, ["150", "154"], 1.0), ("Ps2", 78, ["180", "182"], 0.8)],
        default_selfing=0.8, mating="random"),
    _crop(
        "mustard", "Mustard (Brassica juncea)", "Partial out-crosser; oilseed.",
        [("Plant Height", "cm", 110, 0.40, 1.0, False),
         ("Days to Flower", "days", 55, 0.55, 1.0, False),
         ("Pods per Plant", "no.", 120, 0.35, 1.0, False),
         ("Seeds per Pod", "no.", 12, 0.30, 1.0, False),
         ("1000-Seed Weight", "g", 4, 0.50, 1.0, False),
         ("Seed Yield", "q/ha", 15, 0.35, 3.0, True)],
        [("B-Y1", 14, {"Seed Yield": 1.7}), ("B-POD1", 35, {"Pods per Plant": 8.0, "Seed Yield": 0.6}),
         ("B-Y2", 53, {"Seed Yield": -1.3}), ("B-Y3", 72, {"Seed Yield": 1.5}),
         ("B-FL1", 88, {"Days to Flower": -3.0}), ("B-Y4", 99, {"Seed Yield": 1.0})],
        [("Br1", 24, ["130", "134"], 0.9), ("Br2", 80, ["190", "196"], 0.7)],
        default_selfing=0.5, mating="random"),
    _crop(
        "common-bean", "Common Bean (Phaseolus vulgaris)", "Self-pollinated; bush & climber types.",
        [("Plant Height", "cm", 55, 0.40, 1.0, False),
         ("Days to Flower", "days", 48, 0.55, 1.0, False),
         ("Pods per Plant", "no.", 25, 0.35, 1.0, False),
         ("Seeds per Pod", "no.", 5, 0.30, 1.0, False),
         ("100-Seed Weight", "g", 35, 0.55, 1.0, False),
         ("Seed Yield", "q/ha", 22, 0.35, 3.0, True)],
        [("B-Y1", 10, {"Seed Yield": 2.2}), ("B-POD1", 29, {"Pods per Plant": 3.0, "Seed Yield": 0.9}),
         ("B-Y2", 48, {"Seed Yield": -1.6}), ("B-Y3", 67, {"Seed Yield": 1.8}),
         ("B-HGT1", 84, {"Plant Height": 5.0}), ("B-Y4", 96, {"Seed Yield": 1.1})],
        [("Pv1", 20, ["160", "164"], 1.2), ("Pv2", 76, ["200", "204"], 0.9)],
        default_selfing=0.8, mating="random"),
]


def custom_crop():
    """Blank slate for user-defined crops & markers."""
    traits = [TraitDef("Plant Height", "cm", 80, 0.45, 1.0),
              TraitDef("Days to Flower", "days", 70, 0.55, 1.0),
              TraitDef("Seed Yield", "q/ha", 25, 0.40, 3.0)]
    markers = [MarkerDef("SNP1", "snp", 10, effects={"Seed Yield": {"1": 2.0}}, alleles=["0", "1"]),
               MarkerDef("SNP2", "snp", 40, effects={"Seed Yield": {"1": -1.5}}, alleles=["0", "1"]),
               MarkerDef("SNP3", "snp", 70, effects={"Plant Height": {"1": 4.0}}, alleles=["0", "1"]),
               MarkerDef("SSR1", "ssr", 90, effects={"Seed Yield": {"100": 1.0, "105": 0.0}}, alleles=["100", "105"])]
    return {
        "id": "custom", "name": "Custom Crop", "description": "Define your own traits, markers and environments.",
        "traits": [dict(t.to_dict(), is_yield=("Yield" in t.name)) for t in traits],
        "markers": [m.to_dict() for m in markers],
        "environments": [e.to_dict() for e in ENVIRONMENTS],
        "default_selfing": 0.5, "default_mating": "random",
        "notes": "Start from scratch — add morphological traits and any SNP/SSR markers you like.",
        "marker_trait_matrix": {t.name: {m.name: m.effects.get(t.name, {}).get("1", 0.0)
                                         for m in markers} for t in traits},
    }


def all_presets():
    presets = {p["id"]: p for p in PRESETS}
    presets["custom"] = custom_crop()
    return presets


def get_preset(crop_id):
    return all_presets().get(crop_id)


def build_trait_defs(trait_dicts):
    """Rehydrate TraitDef objects from UI payload."""
    return [TraitDef(t["name"], t.get("units", ""), t.get("intercept", 50.0),
                     t.get("heritability", 0.5), t.get("weight", 1.0)) for t in trait_dicts]


def build_marker_defs(marker_dicts):
    return [MarkerDef(m["name"], m.get("type", "snp"), m.get("position", 0.0),
                      effects=m.get("effects", {}), alleles=m.get("alleles")) for m in marker_dicts]


def build_env_defs(env_dicts):
    return [EnvironmentDef(e["name"], e.get("description", ""), e.get("multipliers", {}),
                           e.get("gxe_strength", 0.0), e.get("noise_scale", 1.0),
                           e.get("stress", 0.0), e.get("color", "#27ae60")) for e in env_dicts]