# legume-yield-transferability

Leakage-aware machine learning framework for transferable European grain-legume
yield prediction — **plus a full interactive Plant Breeding Simulator**.

---

## 🌱 Plant Breeding Simulator

An interactive, quantitative-genetics plant breeding simulator that lets you:

- **Pick a crop** (wheat, maize, rice, soybean, chickpea, lentil, pea, mustard,
  common bean, or a fully custom crop) and **select its morphological traits**
  (plant height, days to flowering, tillers, pods/panicle/ears, seed weight …).
  Every trait is editable: population mean (intercept), heritability h²,
  and index weight.
- **Add genetic data**: biallelic **SNP** markers (dosage 0/1/2) and
  multi-allelic **SSR** markers, each with user-editable additive effects on
  every selected trait — or **paste/upload real founder CSV genotype data**
  (`ID,SNP1,SNP2,…,SSR1,…`) with SNP cells `0/1/2` and SSR cells like `120;124`.
- **Run full breeding schemes F1 → F12** with configurable parent selection,
  cross families, progeny per cross, selfing rate, mating design
  (random / elite×elite) and selection method:
  - *Genomic selection* — RR-BLUP/ridge-regression EBVs trained on the founders
  - *Phenotypic selection*
  - *Multi-trait index selection*
- **Simulate GxE scenarios** — Ideal, Drought, High Fertility, Heat Stress,
  Low Input — with an adjustable **GxE intensity** that creates reproducible
  genotype × environment crossover interactions, plus multi-environment trials
  (**MET**) for selection.
- **Predict yield** from the marker genotype of any individual, and see
  **how the population thrives**: per-generation yield gain, marker allele
  frequency trajectories, a champion variety card (full SNP/SSR genotype),
  yield per environment, and a 0–100 **Thrive index** = 50% mean yield across
  environments + 30% stability (1 − CV) + 20% stress resilience.

### Quick start — web app (live)

```bash
./run.sh                 # installs deps into .venv and serves the UI
# open http://0.0.0.0:5000
```

Or manually:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py     # Flask UI on port 5000
```

### Quick start — command line

```bash
python plant_breeding_simulator.py --list-crops
python plant_breeding_simulator.py --crop chickpea --generations 12 \
       --env Drought --select gs --gxe 0.7 --seed 42
```

### REST API

| Endpoint            | Method | Description                                        |
|---------------------|--------|----------------------------------------------------|
| `/api/crops`        | GET    | Crop presets (traits, markers, environments)       |
| `/api/simulate`     | POST   | Run a breeding programme; JSON body = full config |

`POST /api/simulate` example body:

```json
{
  "crop_id": "wheat",
  "traits": [ { "name": "Grain Yield", "units": "q/ha", "intercept": 45,
                "heritability": 0.42, "weight": 3, "is_yield": true } ],
  "markers": [ { "name": "W-YLD1", "type": "snp", "position": 15,
                 "alleles": ["0","1"], "effects": { "Grain Yield": { "1": 3.5 } } } ],
  "environments": ["Ideal","Drought"],
  "env_defs": [ { "name": "Ideal", "multipliers": { "*": 1.0 } } ],
  "founders": { "mode": "auto", "count": 8, "csv": "" },
  "scheme": { "generations": 12, "n_parents": 10, "n_families": 10,
              "n_offspring": 20, "selfing_rate": 0.7, "mating_design": "random",
              "selection_method": "gs", "selection_env": "Drought",
              "gxe_intensity": 0.5, "seed": 42 }
}
```

### Simulation model (the “engine”)

`simulator/engine.py` implements:

- **Additive QTL model** — `phenotype = (intercept + Σ marker effects) × environment
  multiplier + noise`, where noise variance is scaled by heritability
  (`σ²_e = (1−h²)/h² · σ²_G`), so low-h² traits are noisier.
- **Mendelian inheritance** — SNP dosages segregate 0/1/2; SSR alleles are
  sampled one-per-parent (true multiallelic), with selfing producing
  inbreeding.
- **GxE** — per-environment trait multipliers *and* deterministic per-marker
  effect rescaling (hash-seeded), so the same genotype can rank differently in
  different environments (crossover interaction); intensity is user-controlled.
- **Genomic selection** — ridge regression (`β = Xᵀ(X·Xᵀ + λI)⁻¹y`) trained on
  founder phenotypes, then used to predict EBVs for every individual in every
  generation.
- **Thrive index** — champion evaluated across all included environments,
  scored on mean performance, stability and stress resilience.

Files:

```
app.py                       # Flask server + REST API + CSV genotype parser
simulator/engine.py          # quantitative genetics / breeding engine
simulator/crops.py           # crop, trait, marker & environment presets
templates/index.html         # single-page web UI
static/app.js, style.css     # UI logic & styling (Chart.js charts)
plant_breeding_simulator.py  # command-line runner (same engine)
```

---

## 📦 Machine-learning framework (repository root)

The rest of this repository is the original leakage-aware ML framework for
transferable European grain-legume yield prediction:

- `code/` — staged pipeline (`planning` → `run` → `permutation` → `stress`)
  plus final analysis and document builders
- `notebooks/` — data access, smoke test, full pipeline, results tables,
  manuscript audit
- `data/raw/` — European Grain Legume Dataset (CSV + XLSX)
- `results/reference/` — checkpoints, metrics, predictions and figures
- `logs/reference_run/` — reference run logs and environment snapshot
- `.github/workflows/smoke-test.yml` — CI smoke test

See `data/README.md` and `logs/README.md` for the original conventions.