# Copyright (c) 2026 legume-yield-transferability contributors
# Plant Breeding Simulator - core simulation engine.
# Models: quantitative trait genetics (additive + dominance-free QTL model),
# heritability-based environmental noise, marker-based genomic prediction (RR-BLUP),
# genotype-by-environment (GxE) interaction, multi-generation breeding schemes (F1..F12).

import hashlib
import numpy as np


# --------------------------------------------------------------------------
# Domain objects
# --------------------------------------------------------------------------

class TraitDef:
    """A morphological / agronomic trait."""
    def __init__(self, name, units="", intercept=50.0, heritability=0.5, weight=1.0):
        self.name = name
        self.units = units
        self.intercept = float(intercept)
        self.heritability = float(np.clip(heritability, 0.05, 0.95))
        self.weight = float(weight)  # weight in multi-trait selection index

    def to_dict(self):
        return {"name": self.name, "units": self.units, "intercept": self.intercept,
                "heritability": self.heritability, "weight": self.weight}


class MarkerDef:
    """A genetic marker / QTL. SNP markers are biallelic ('0'/'1').
    SSR markers are multiallelic, but only the count of 'alternate' alleles
    (first allele listed) contributes an effect, so they behave like an
    additional biallelic QTL for the phenotype model while inheriting
    in a true multiallelic Mendelian way."""
    def __init__(self, name, mtype="snp", position=0.0, effects=None, alleles=None):
        self.name = name
        self.mtype = mtype
        self.position = float(position)
        # effects: {trait_name: {allele_label: additive_effect}}
        self.effects = effects if effects is not None else {}
        self.alleles = list(alleles) if alleles is not None else (["0", "1"] if mtype == "snp" else [])

    def allele_effect(self, trait, allele):
        return self.effects.get(trait, {}).get(allele, 0.0)

    def to_dict(self):
        return {"name": self.name, "type": self.mtype, "position": self.position,
                "effects": self.effects, "alleles": self.alleles}


class EnvironmentDef:
    """An environment (location / year / management regime) used for GxE."""
    def __init__(self, name, description, multipliers=None, gxe_strength=0.0,
                 noise_scale=1.0, stress=0.0, color="#27ae60"):
        self.name = name
        self.description = description
        self.multipliers = multipliers or {}    # {trait: multiplicative factor}
        self.gxe_strength = float(gxe_strength) # how strongly markers interact with this env
        self.noise_scale = float(noise_scale)
        self.stress = float(stress)             # 0..1 how stressful this env is
        self.color = color

    def to_dict(self):
        return {"name": self.name, "description": self.description,
                "multipliers": self.multipliers, "gxe_strength": self.gxe_strength,
                "stress": self.stress, "color": self.color}


class Individual:
    def __init__(self, ind_id, genotype, trait_values=None, ebv=None):
        self.id = ind_id
        self.genotype = genotype          # {marker_name: (allele_a, allele_b)}
        self.trait_values = trait_values or {}   # {trait: value} in a reference env
        self.ebv = ebv or {}              # {trait: genomic estimated breeding value}

    def dosage(self, marker_name, alt_allele="1"):
        """Number of copies of the alternate allele (0,1,2) for a marker."""
        pair = self.genotype.get(marker_name)
        if pair is None:
            return None
        n = len(pair)
        if n == 0:
            return 0
        return int(pair[0] == alt_allele) + (int(pair[1] == alt_allele) if n > 1 else 0)


# --------------------------------------------------------------------------
# Random helpers (deterministic per seed)
# --------------------------------------------------------------------------

def _unit_hash(*parts):
    """Deterministic value in [-1, 1] from a seed string - creates reproducible
    marker-by-environment interaction (crossover GxE)."""
    h = hashlib.md5("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()
    return (int(h[:8], 16) % 2001) / 1000.0 - 1.0


def _make_genotype(rng, markers):
    gt = {}
    for m in markers:
        if m.mtype == "snp":
            # founders biased toward extremes (0 or 2) to create segregating F1
            dosage = rng.choice([0, 1, 2], p=[0.42, 0.16, 0.42])
            a, b = ("1" if dosage >= 1 else "0"), ("1" if dosage == 2 else "0")
            gt[m.name] = (a, b)
        else:
            gt[m.name] = tuple(sorted(rng.choice(m.alleles, size=2, replace=True)))
    return gt


def _genotypic_value(individual, trait, markers):
    """Additive genotypic value for a trait (includes trait intercept)."""
    trait_def = trait
    val = trait_def.intercept
    for m in markers:
        pair = individual.genotype.get(m.name)
        if pair is None:
            continue
        for allele in pair:
            val += m.allele_effect(trait_def.name, allele)
    return val


# --------------------------------------------------------------------------
# Phenotype simulation with GxE
# --------------------------------------------------------------------------

def simulate_phenotypes(population, trait_defs, markers, env, gxe_intensity=0.0, rng=None):
    """Compute observed phenotypes of every individual in `population` grown
    in environment `env`.

    phenotype = (intercept + sum of marker effects) * env multiplier + noise
    Marker effects can be rescaled per environment (crossover GxE) with
    strength controlled by `gxe_intensity`.
    """
    if rng is None:
        rng = np.random.default_rng(0)
    if not population:
        return population

    # genotypic values per trait for whole population (needed for heritability noise)
    G = {t.name: np.array([_genotypic_value(ind, t, markers) for ind in population])
         for t in trait_defs}

    # pre-compute per-marker GxE modifiers for this environment
    mods = {}
    if gxe_intensity > 0:
        for m in markers:
            for tname in m.effects:
                unit = _unit_hash(env.name, m.name, tname)
                mods[(m.name, tname)] = 1.0 + gxe_intensity * env.gxe_strength * unit

    for idx, ind in enumerate(population):
        vals = {}
        for t in trait_defs:
            if gxe_intensity > 0:
                gv = t.intercept
                for m in markers:
                    pair = ind.genotype.get(m.name)
                    if pair is None:
                        continue
                    mod = mods.get((m.name, t.name), 1.0)
                    for allele in pair:
                        gv += m.allele_effect(t.name, allele) * mod
            else:
                gv = G[t.name][idx]
            mult = env.multipliers.get(t.name, env.multipliers.get("*", 1.0))
            var_g = float(np.var(G[t.name])) if len(G[t.name]) > 1 else 0.0
            noise_sd = max(np.sqrt(var_g * (1 - t.heritability) / t.heritability), 1e-6)
            noise = rng.normal(0.0, noise_sd * env.noise_scale)
            vals[t.name] = gv * mult + noise
        ind.trait_values = vals
    return population


# --------------------------------------------------------------------------
# Genomic prediction (RR-BLUP / ridge regression)
# --------------------------------------------------------------------------

def train_gs_model(genotypes, observed, marker_names, lam=1.0):
    """Ridge regression of observed phenotype on marker dosages (RR-BLUP).
    Returns (intercept, dict of marker beta coefficients, used_markers)."""
    X = np.array([[gt.get(m, ("0", "0")).count("1") for m in marker_names]
                  for gt in genotypes], dtype=float)
    y = np.asarray(observed, dtype=float)
    # keep only polymorphic markers
    keep = [i for i in range(X.shape[1]) if np.ptp(X[:, i]) > 0]
    if not keep:
        return np.mean(y), {}, []
    Xk = X[:, keep]
    Xc = Xk - Xk.mean(axis=0)
    yc = y - y.mean()
    lam = max(lam, 1e-4 * np.trace(Xc @ Xc.T) / Xc.shape[0])
    try:
        coef = Xc.T @ np.linalg.solve(Xc @ Xc.T + lam * np.eye(Xc.shape[0]), yc)
    except np.linalg.LinAlgError:
        coef = np.linalg.lstsq(Xc, yc, rcond=None)[0]
    beta = {marker_names[keep[i]]: float(coef[i]) for i in range(len(keep))}
    return float(y.mean()), beta, [marker_names[i] for i in keep]


def predict_ebv(individual, marker_names, intercept, beta):
    dos = np.array([individual.dosage(m) or 0 for m in marker_names], dtype=float)
    return intercept + dos.dot(np.array([beta.get(m, 0.0) for m in marker_names], dtype=float))


# --------------------------------------------------------------------------
# Crossing / Mendelian inheritance
# --------------------------------------------------------------------------

def cross(rng, p1, p2, markers, selfing=False):
    """Create one offspring from parents (or a self of one parent)."""
    gt = {}
    for m in markers:
        ap = p1.genotype.get(m.name)
        bp = p2.genotype.get(m.name)
        if ap is None:
            ap = (m.alleles[1], m.alleles[1]) if m.mtype == "ssr" and len(m.alleles) > 1 else ("0", "0")
        if bp is None:
            bp = (m.alleles[1], m.alleles[1]) if m.mtype == "ssr" and len(m.alleles) > 1 else ("0", "0")
        a1, a2 = ap
        b1, b2 = bp
        if selfing:
            g1, g2 = tuple(sorted(rng.choice([a1, a2], size=2, replace=True)))
        else:
            g1 = rng.choice([a1, a2])
            g2 = rng.choice([b1, b2])
        gt[m.name] = tuple(sorted([g1, g2]))
    return Individual("", gt)


# --------------------------------------------------------------------------
# The breeding program: F1 .. F12
# --------------------------------------------------------------------------

def run_program(trait_defs, markers, env_defs, *, n_founders=8, generations=8,
                n_parents=10, n_families=10, n_offspring=20, selfing_rate=0.3,
                mating_design="random", selection_method="gs", selection_env="Ideal",
                gxe_intensity=0.4, seed=42, founder_genotypes=None, verbose=False):
    """Run a full breeding program from founders to generation `generations`
    (i.e. F1 .. F{generations}). Returns a JSON-serialisable results dict."""
    rng = np.random.default_rng(seed)
    trait_names = [t.name for t in trait_defs]
    env_by_name = {e.name: e for e in env_defs}
    ideal = env_by_name.get("Ideal") or env_defs[0]

    # the yield trait is the primary selection/prediction target; it is the
    # the yield trait is the primary selection/prediction target; it is the
    # trait whose name contains "Yield" (e.g. "Grain Yield", "Seed Yield")
    yield_t = next((t for t in trait_defs if "Yield" in t.name), None)
    if yield_t is None:
        yield_t = trait_defs[0] if trait_defs else TraitDef("Yield", "", 50.0, 0.4, 3.0)
    YT = yield_t.name

    def _ref_homozygote(m):
        """Reference (zero-effect) homozygous genotype for a marker."""
        if m.mtype == "snp":
            return ("0", "0")
        return (m.alleles[1], m.alleles[1]) if len(m.alleles) > 1 else (m.alleles[0], m.alleles[0])

    # ---- founders ---------------------------------------------------------
    founders = []
    if founder_genotypes:
        for i, g in enumerate(founder_genotypes):
            gt = dict(g)
            for m in markers:                       # type markers not in the upload
                if m.name not in gt:
                    gt[m.name] = _ref_homozygote(m)
            founders.append(Individual(f"P{i + 1}", gt))
    else:
        for i in range(n_founders):
            founders.append(Individual(f"P{i + 1}", _make_genotype(rng, markers)))

    simulate_phenotypes(founders, trait_defs, markers, ideal, 0.0, rng)
    founder_yields = [ind.trait_values[YT] for ind in founders]

    # Genomic selection model trained on founders observed in the reference env
    gs_intercept, gs_beta, gs_markers = train_gs_model(
        [ind.genotype for ind in founders], founder_yields, [m.name for m in markers])

    # ---- generation loop --------------------------------------------------
    history = []          # per-generation summaries (F1..FG = progeny populations)
    champions = []        # champion per generation
    marker_freq_hist = {m.name: [] for m in markers}
    # frequency is tracked for the allele that carries the genetic effect:
    # SNP -> '1'; SSR -> the first (effect-carrying) allele in the list.
    alt_map = {m.name: (m.alleles[1] if m.mtype == "snp" and len(m.alleles) > 1
                        else (m.alleles[0] if m.mtype == "ssr" else "1")) for m in markers}

    current = founders                      # P0: parents of F1
    prev_sel_env, prev_sel_method = "founders", "\u2014"
    prev_npar, prev_parent_score = len(founders), 0.0

    for g in range(1, generations + 1):
        label = f"F{g}"

        # ---- create population Fg from the selected parents ----------------
        if g == 1:
            parents = founders  # (for g > 1: parents were selected at the end of the previous iteration)
        next_pop = []
        kid_id = 0
        for _ in range(n_families):
            if mating_design == "assortative" and len(parents) >= 2:
                p1, p2 = parents[0], parents[1]      # elite x next-elite
            elif len(parents) >= 2:
                p1, p2 = rng.choice(parents, size=2, replace=False)
            else:
                p1 = p2 = parents[0]                 # forced self
            for _ in range(n_offspring):
                selfing = rng.random() < selfing_rate
                child = cross(rng, p1, p2, markers, selfing=selfing)
                child.id = f"{label}.{kid_id}"
                kid_id += 1
                next_pop.append(child)
        current = next_pop

        # ---- observe Fg in the reference (Ideal) environment ---------------
        simulate_phenotypes(current, trait_defs, markers, ideal, gxe_intensity, rng)
        pop_yield = np.array([ind.trait_values[YT] for ind in current])

        # genomic EBVs for Fg (RR-BLUP model trained on the founders)
        for ind in current:
            ind.ebv[YT] = predict_ebv(ind, gs_markers, gs_intercept, gs_beta)

        history.append({
            "generation": g, "label": label,
            "pop_size": len(current),
            "avg_yield": float(np.mean(pop_yield)),
            "best_yield": float(np.max(pop_yield)),
            "avg_ebv": float(np.mean([ind.ebv[YT] for ind in current])),
            "selection_env": prev_sel_env,
            "selection_method": prev_sel_method,
            "n_parents": prev_npar,
            "mean_parent_score": float(prev_parent_score),
        })

        # marker allele frequencies in Fg
        for m in markers:
            alt = alt_map[m.name]
            tot = 2 * len(current)
            cnt = sum(ind.dosage(m.name, alt) or 0 for ind in current)
            marker_freq_hist[m.name].append(cnt / tot if tot else 0.0)

        # champion of Fg (evaluated in the ideal environment)
        bi = int(np.argmax(pop_yield))
        champions.append({
            "generation": g, "label": label, "id": current[bi].id,
            "yield_ideal": float(pop_yield[bi]),
            "genotype_snp": {m.name: current[bi].dosage(m.name, "1")
                             for m in markers if m.mtype == "snp"},
            "genotype_ssr": {m.name: current[bi].genotype[m.name]
                             for m in markers if m.mtype == "ssr"},
        })

        if g == generations:
            break

        # ---- select the parents of F(g+1) from Fg --------------------------
        if selection_env == "MET":
            # multi-environment trial: average yield across all active envs
            evals = []
            for e in env_defs:
                simulated = simulate_phenotypes([Individual(ind.id, ind.genotype) for ind in current],
                                                trait_defs, markers, e, gxe_intensity, rng)
                evals.append(np.array([x.trait_values[YT] for x in simulated]))
            scores = np.mean(evals, axis=0)
        else:
            env = env_by_name.get(selection_env, ideal)
            simulate_phenotypes(current, trait_defs, markers, env, gxe_intensity, rng)
            if selection_method == "gs":
                scores = np.array([ind.ebv[YT] for ind in current])
            elif selection_method == "index":
                # multi-trait index on observed values in the selection env
                cols = []
                for t in trait_defs:
                    z = np.array([ind.trait_values.get(t.name, 0) for ind in current])
                    sd = z.std()
                    cols.append(t.weight * ((z - z.mean()) / sd if sd > 1e-9 else 0 * z))
                scores = np.sum(cols, axis=0)
            else:  # phenotypic selection
                scores = np.array([ind.trait_values[YT] for ind in current])

        order = np.argsort(-scores)
        parents = [current[i] for i in order[:min(n_parents, len(current))]]
        prev_sel_env, prev_sel_method = selection_env, selection_method
        prev_npar = len(parents)
        prev_parent_score = float(np.mean([float(scores[i]) for i in order[:len(parents)]])) if parents else 0.0

    # ---- final evaluation: Thrive in all environments ----------------------
    env_reports = {}
    final_pop = current
    n_env = len(env_defs)
    env_yields = np.zeros((len(final_pop), n_env))
    for j, e in enumerate(env_defs):
        validate_envs = [Individual(ind.id, ind.genotype) for ind in final_pop]
        simulate_phenotypes(validate_envs, trait_defs, markers, e, gxe_intensity, rng)
        env_yields[:, j] = [x.trait_values[YT] for x in validate_envs]
        env_reports[e.name] = {
            "mean": float(env_yields[:, j].mean()),
            "best": float(env_yields[:, j].max()),
            "mult_yield": e.multipliers.get(YT, 1.0),
            "stress": e.stress,
        }

    mean_y = env_yields.mean(axis=1)
    cv = env_yields.std(axis=1) / (np.abs(mean_y) + 1e-9)
    champ_i = int(np.argmax(mean_y))
    champ = final_pop[champ_i]

    # founder baseline in all envs for reference
    founder_env = np.zeros((len(founders), n_env))
    for j, e in enumerate(env_defs):
        fv = [Individual(f.id, f.genotype) for f in founders]
        simulate_phenotypes(fv, trait_defs, markers, e, gxe_intensity, rng)
        founder_env[:, j] = [x.trait_values[YT] for x in fv]
    founder_mean_all = float(founder_env.mean())
    founder_mean_ideal = float(founder_env[:, list(env_by_name).index("Ideal")].mean())

    # snapshot champion trait values in the reference (Ideal) environment
    simulate_phenotypes(final_pop, trait_defs, markers, ideal, gxe_intensity, rng)
    stress_idx = int(np.argmax([e.stress for e in env_defs]))
    champion_stress = float(env_yields[champ_i, stress_idx])
    champion_ideal = float(env_yields[champ_i, list(env_by_name).index("Ideal")])
    resilience = champion_stress / max(champion_ideal, 1e-9)

    mean_score = min(1.0, mean_y[champ_i] / max(2.0 * founder_mean_ideal, 1e-9))
    stab_score = max(0.0, 1.0 - cv[champ_i] / 0.35)          # low CV -> high stability
    res_score = max(0.0, min(1.0, resilience / 1.2))
    thrive = 100.0 * (0.5 * mean_score + 0.3 * stab_score + 0.2 * res_score)

    result = {
        "trait_names": trait_names,
        "n_markers": len(markers),
        "generations_run": generations,
        "generation_summaries": history,
        "champions": champions,
        "marker_freq_history": marker_freq_hist,
        "marker_alt_allele": alt_map,
        "environments": [e.to_dict() for e in env_defs],
        "founder": {"mean_yield_ideal": float(np.mean(founder_yields)),
                    "mean_yield_all_envs": founder_mean_all},
        "final_generation": current[0].id.split(".")[0] if current else "",
        "champion": {
            "id": champ.id,
            "genotype_snp": {m.name: champ.dosage(m.name, "1")
                             for m in markers if m.mtype == "snp"},
            "genotype_ssr": {m.name: champ.genotype[m.name]
                             for m in markers if m.mtype == "ssr"},
            "yield_by_env": {e.name: float(env_yields[champ_i, j])
                             for j, e in enumerate(env_defs)},
            "thrive": {
                "mean_yield": float(mean_y[champ_i]),
                "stability": float(1.0 - cv[champ_i]),
                "resilience": float(resilience),
                "score": float(thrive),
                "weights": {"mean": 0.5, "stability": 0.3, "resilience": 0.2},
            },
            "improvement_vs_founder": float(mean_y[champ_i] / max(founder_mean_all, 1e-9) - 1.0),
            "trait_values_ideal": {t.name: float(champ.trait_values.get(t.name, 0.0))
                                   for t in trait_defs} if champ.trait_values else {},
        },
        "gxe_intensity": gxe_intensity,
        "model_note": (
            "Additive QTL model: phenotype = (intercept + sum(marker effects)) "
            "x environment multiplier + heritability-scaled noise. Genomic "
            "selection uses an RR-BLUP model trained on the founder population "
            "in the reference environment; per-marker x environment effect "
            "rescale (strength = GxE intensity) creates crossover interactions."
        ),
    }
    return result