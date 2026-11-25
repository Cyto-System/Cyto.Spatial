<p align="center"><strong>English</strong> &nbsp;|&nbsp; <a href="README_zh.md">简体中文</a></p>

<h1 align="center">SUDOKU: Understanding Spatial Organization of Tissue by Learning to Generate</h1>

<p align="center">Spatial transcriptomics representations and masked cell-state generation</p>

<p align="center">
  <img src="docs/assets/readme-badges.svg" alt="Python 3.10+, inference and evaluation, human and mouse">
</p>

## Overview

SUDOKU is a foundation model for cell-resolved spatial transcriptomics. Its tokenizer maps human and mouse gene counts into a shared ortholog space and represents each cell with a continuous latent and a two-level discrete code. A spatial Transformer uses those latents and cell coordinates in two ways: it embeds fully observed tissue for clustering and niche retrieval, or predicts the states of masked cells at **known locations** from their visible neighbors.

This repository is **inference and evaluation only**. It does not contain training or fine-tuning code, optimizer state, model weights, study datasets, or benchmark splits. The released pair uses the architecture and tokenizer settings in the manuscript. The exported spatial checkpoint corrects a legacy second-codebook buffer using the matching tokenizer's second codebook; its learned backbone and prediction heads are unchanged.

## Model Architecture

[![SUDOKU architecture: a two-level expression tokenizer feeds a coordinate-aware Transformer for representation and masked-cell generation](docs/assets/sudoku-architecture.png)](docs/assets/sudoku-architecture.png)

1. **Expression tokenization (top left).** The expression encoder maps each cell's gene counts to a continuous embedding. Two-level vector quantization describes its state with a coarse code and a residual code. The reconstruction decoder in the diagram is used to train the tokenizer, not in the released inference workflow.
2. **Spatial backbone (left).** A denoising Transformer takes the continuous embeddings of visible cells and uses 2D rotary position embeddings (2D-RoPE) to incorporate their spatial coordinates. For masked cells, the expression embedding is replaced by a learned mask token while the coordinate is kept. The two prediction heads estimate the coarse and residual codes. Random mask rates and cross-entropy loss in the figure describe pretraining only.
3. **Representation (top right, `t = 0`).** With all inputs visible, the backbone returns contextual cell embeddings. Pooling embeddings within a neighborhood gives a niche embedding for downstream tasks such as clustering and cross-section retrieval.
4. **Generation (bottom right, `t > 0`).** Inference iteratively fills masked positions, committing the most confident code pairs first and using them as context for later steps. The release predicts states at **supplied coordinates**; it does not generate new coordinates or provide the clone-conditioned workflow illustrated in the figure.

## Key Benchmark Results

Scores are from the manuscript benchmarks, not measurements from this release. The tables distinguish zero-shot and fine-tuned settings. Task-specific fine-tuned checkpoints and the complete evaluation inputs are not included.

### Zero-shot and fine-tuned overview

| Task / metric | SUDOKU zero-shot | Best zero-shot baseline | SUDOKU fine-tuned |
| --- | ---: | ---: | ---: |
| HESTA niche retrieval: mean AUPRC over 8 organs | **0.486** | 0.303 (scGPT-spatial) | 0.496 |
| DLPFC niche retrieval: mean Pearson r over 7 junction classes | **0.490** | 0.223 (TERRA) | 0.687 |
| Mouse-brain multi-scale clustering: mean ARI over 3 levels | **0.408** | 0.255 (scGPT-spatial) | 0.452 |
| Masked generation: cell-type accuracy over all 972 questions | 0.355 | **0.385** (distance-weighted 300-NN) | 0.401 |

Bold compares only the two zero-shot columns. On generation, zero-shot SUDOKU trails distance-weighted 300-NN; fine-tuned SUDOKU reaches 0.401.

### Representation: cross-section niche retrieval

[![HESTA heart and DLPFC cortical junction retrieval: reference maps, SUDOKU and CellPLM similarity maps, and per-example metrics](docs/assets/niche-retrieval-benchmark.png)](docs/assets/niche-retrieval-benchmark.png)

**Cross-section niche retrieval examples.** (a) A HESTA heart niche is queried against another section; the precision–recall curves compare how well each method retrieves the annotated heart region. SUDOKU scores 0.99 AUPRC versus 0.61 for CellPLM. (b) For a DLPFC L4/L5 junction query, similarity is compared with a reference matching score derived from layer labels; Pearson r is 0.87 versus 0.24. These are individual examples, not the benchmark averages in the tables.

HESTA reports AUPRC by organ and DLPFC reports Pearson correlation by cortical junction type; WM denotes white matter. SUDOKU is task-fine-tuned in both tables. Bold marks the best in each column, including ties.

**HESTA — AUPRC ↑**

| Method | Brain | Liver | Spinal cord | Cartilage | Ganglion | Muscle | Heart | Jaw |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| QueST | 0.490 | 0.797 | 0.430 | 0.352 | 0.147 | 0.277 | 0.710 | 0.126 |
| CellPLM | 0.323 | 0.731 | 0.303 | 0.278 | 0.129 | 0.276 | 0.471 | 0.148 |
| Novae | 0.423 | 0.333 | 0.396 | 0.238 | 0.073 | 0.147 | 0.101 | 0.162 |
| Nicheformer | 0.334 | 0.589 | 0.350 | 0.268 | 0.121 | 0.166 | 0.208 | 0.136 |
| scGPT-spatial | 0.328 | 0.624 | 0.302 | 0.250 | 0.111 | 0.270 | 0.391 | 0.149 |
| SToFM | 0.228 | 0.467 | 0.234 | 0.214 | 0.075 | 0.121 | 0.063 | 0.098 |
| CellWorld | 0.224 | 0.574 | 0.207 | 0.159 | 0.082 | 0.135 | 0.081 | 0.086 |
| TERRA | 0.387 | 0.532 | 0.381 | 0.235 | 0.154 | 0.186 | 0.190 | 0.155 |
| GeST | 0.446 | 0.847 | 0.395 | 0.315 | 0.251 | 0.410 | 0.657 | **0.253** |
| SUDOKU | **0.517** | **0.932** | **0.503** | **0.359** | **0.264** | **0.427** | **0.758** | 0.207 |

**DLPFC — Pearson r ↑**

| Method | L3–L4 | L4–L5 | L5–L6 | L6–WM | L3–L4–L5 | L4–L5–L6 | L5–L6–WM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| QueST | **0.566** | 0.673 | 0.762 | 0.746 | **0.628** | 0.720 | 0.696 |
| CellPLM | 0.344 | 0.285 | 0.238 | 0.015 | 0.424 | 0.269 | 0.126 |
| Novae | 0.508 | 0.603 | 0.511 | 0.620 | 0.580 | 0.557 | 0.479 |
| Nicheformer | 0.265 | 0.240 | 0.120 | 0.009 | 0.352 | 0.213 | -0.005 |
| scGPT-spatial | 0.312 | 0.212 | 0.123 | -0.005 | 0.368 | 0.191 | 0.013 |
| SToFM | 0.073 | 0.128 | 0.135 | 0.123 | 0.120 | 0.124 | 0.112 |
| CellWorld | 0.261 | 0.325 | 0.222 | -0.094 | 0.382 | 0.305 | 0.059 |
| TERRA | 0.326 | 0.282 | 0.214 | -0.030 | 0.409 | 0.261 | 0.096 |
| GeST | 0.465 | 0.629 | 0.680 | 0.626 | 0.539 | 0.646 | 0.606 |
| SUDOKU | **0.566** | **0.698** | **0.765** | **0.751** | 0.604 | **0.723** | **0.705** |

### Representation: multi-scale mouse-brain clustering

ARI and NMI are medians over six MERFISH sections at each annotation scale. The SUDOKU row is fine-tuned.

| Method | Region ARI | Region NMI | Band ARI | Band NMI | Cell-type ARI | Cell-type NMI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| STAGATE | 0.312 | 0.469 | 0.420 | **0.634** | 0.154 | 0.383 |
| BANKSY | 0.111 | 0.190 | 0.091 | 0.186 | 0.440 | 0.630 |
| CellPLM | 0.113 | 0.170 | 0.115 | 0.140 | 0.438 | 0.671 |
| Novae | 0.264 | 0.440 | 0.334 | 0.535 | 0.121 | 0.345 |
| Nicheformer | 0.246 | 0.294 | 0.144 | 0.180 | 0.345 | 0.567 |
| scGPT-spatial | 0.177 | 0.235 | 0.223 | 0.253 | 0.364 | 0.605 |
| SToFM | 0.176 | 0.237 | 0.229 | 0.357 | 0.283 | 0.494 |
| CellWorld | 0.232 | 0.309 | 0.026 | 0.043 | 0.267 | 0.435 |
| TERRA | 0.207 | 0.304 | 0.212 | 0.355 | 0.154 | 0.390 |
| SUDOKU | **0.342** | **0.491** | **0.493** | 0.629 | **0.520** | **0.776** |

### Generation: masked cell-state prediction

[![Four mask geometries at 40 percent masking across easy, medium and hard brain windows](docs/assets/masked-generation-benchmark.png)](docs/assets/masked-generation-benchmark.png)

**How to read the generation benchmark (input examples, not predictions).** Columns show four mask geometries at 40% masking; rows show easy, medium, and hard 500-cell windows. Gray dots are visible inputs. Colored dots mark masked targets and show their reference cell types; those types are not given to the model. The tables report prediction accuracy on masked targets.

The benchmark contains 972 questions from 31 sections, with 500 cells per window. The metric is cell-type accuracy on masked cells, not gene-expression reconstruction. Both tables compare fine-tuned SUDOKU with GeST and the spatial nearest-neighbor baselines in the manuscript’s main table.

**By tissue group**

| Tissue group | 1-NN | 5-NN | GeST | SUDOKU |
| --- | ---: | ---: | ---: | ---: |
| Human brain (AD) | 0.439 | 0.514 | 0.485 | **0.563** |
| Human brain (control) | 0.372 | 0.457 | 0.444 | **0.469** |
| Mouse brain (M1) | 0.249 | 0.266 | 0.228 | **0.290** |
| Mouse brain (M2) | 0.297 | 0.314 | 0.294 | **0.344** |
| Mouse kidney (injured) | 0.269 | 0.296 | 0.317 | **0.320** |
| Mouse kidney (control) | 0.382 | 0.377 | 0.396 | **0.406** |

**By mask geometry and difficulty**

| Mask geometry | Difficulty | 1-NN | 5-NN | GeST | SUDOKU |
| --- | --- | ---: | ---: | ---: | ---: |
| Scattered | Easy | 0.450 | 0.474 | 0.503 | **0.508** |
| Scattered | Medium | 0.339 | 0.346 | 0.321 | **0.378** |
| Scattered | Hard | 0.215 | 0.251 | 0.249 | **0.267** |
| Interior block | Easy | 0.433 | 0.502 | 0.476 | **0.534** |
| Interior block | Medium | 0.307 | 0.368 | 0.326 | **0.390** |
| Interior block | Hard | 0.198 | 0.232 | 0.261 | **0.263** |
| Shell | Easy | 0.434 | 0.488 | 0.486 | **0.498** |
| Shell | Medium | 0.323 | 0.324 | 0.282 | **0.376** |
| Shell | Hard | 0.202 | 0.253 | 0.249 | **0.282** |
| Multiple blocks | Easy | 0.448 | 0.504 | 0.483 | **0.521** |
| Multiple blocks | Medium | 0.315 | 0.330 | 0.296 | **0.373** |
| Multiple blocks | Hard | 0.199 | 0.246 | 0.252 | **0.278** |

### Additional benchmark: SPAC-seq immune recruitment

[![SPAC-seq comparison of immune recruitment correlations, clone rank errors, and observed versus generated cells around a tumor clone](docs/assets/spacseq-generation-benchmark.png)](docs/assets/spacseq-generation-benchmark.png)

**SPAC-seq generation results.** (a) Spearman correlation between predicted and measured immune-cell fractions across clones; each dot is a section. (b) Normalized clone rank error; lower is better. (c) In one example, the observed immune-cell fraction in the 50 µm band around the clone is 65%, versus 63% from SUDOKU and 10% from GeST. The spatial panels compare observed and generated cell types at the same locations. This is a manuscript benchmark, not a runnable workflow in this release.

Spearman correlation is averaged over three sections. The workflow and task-specific weights for this benchmark are not part of the release.

| Method | Spearman r ↑ | Median normalized rank error ↓ |
| --- | ---: | ---: |
| Expression interpolation | 0.11 | 0.28 |
| GeST | 0.49 | 0.20 |
| SUDOKU | **0.77** | **0.12** |

## Pretrained weights and quick start

Use Python 3.10 or newer. From the repository root, install the package with the Leiden extra for the graph-clustering examples:

```bash
python -m pip install '.[leiden]'
sudoku-st --help
```

The weight repository is listed in the GitHub **About** sidebar. It is private: to use the Hub-loading examples, sign in locally with `hf auth login` using a read-capable token for an account that has access. Do not put the token in a command, notebook, or repository. The two inference weight files are:

- `tokenizer.safetensors`: the expression encoder, its inference normalization statistics, and the two VQ codebooks.
- `spatial_model.safetensors`: the spatial backbone, mask embedding, and the two prediction heads.

Either pass `--hf-repo pangjunjie/SUDOKU` to download/cache both files from the Hub (optionally add `--revision COMMIT_SHA`), **or** use `--weights-dir ./weights` for offline inference. A local weights directory must contain both files under the exact names above. The loader verifies file sizes, SHA-256 hashes, and codebook alignment; it does not deserialize Python pickles. CPU is the default; use `--device cuda` with a CUDA-enabled PyTorch installation.

```python
from sudoku_st import load_model

model = load_model(hf_repo="pangjunjie/SUDOKU", device="cpu")
# Offline alternative:
# model = load_model(weights_dir="./weights", device="cpu")
```

SUDOKU uses a custom architecture; load it with `sudoku_st.load_model`, not `AutoModel`.

## Run on your own data

### Input requirements

| Input | Requirement |
|---|---|
| AnnData file | `.h5ad`, one tissue section per `embed` or `cluster` command; one window of one section per `generate` command. Run separate sections or windows separately. |
| `.X` | Raw nonnegative integer gene counts, not pre-normalized data. CSR sparse or dense is recommended on disk. SUDOKU maps genes, drops unmatched genes, and applies `log1p(10,000 × count / max(sum of mapped counts, 1))` per cell. |
| Gene IDs | Unversioned Ensembl IDs in `.var_names`, or use `--gene-id-col COLUMN` for `.var[COLUMN]`. Set `--species human` or `--species mouse`. The included slot map has 15,903 one-to-one orthologs. Default model-side coverage floor is 50%; only lower `--min-gene-coverage` intentionally for targeted panels, whose performance is not established here. For duplicate mapped IDs, the first occurrence is kept. |
| Coordinates | Two finite numeric axes. `.obs['x']` and `.obs['y']` take precedence over `.obsm['spatial']`. Set `--coord-scale-um` to micrometers per coordinate unit, default 1. RoPE coordinates are divided by the median positive nearest-neighbor distance; pass `--pitch-um` to override it with the whole-section pitch, recommended for cropped windows. |
| Cell IDs | Unique `.obs_names`, used for all outputs and joins. |
| Output | Pick a new output path in an existing directory. The commands do not overwrite files. Optional scores are printed as JSON on stdout. |

### 1. Multi-scale clustering

Run each level on the same section with its own output. The presets match the manuscript's readout radii and pooling choices:

| `--level` | Radius | Representation |
|---|---:|---|
| `region` | 100 µm | Mean-pooled spatial neighborhood |
| `band` | 50 µm | Mean-pooled spatial neighborhood |
| `cell-type` | 50 µm | Contextual center-cell state |

```bash
sudoku-st cluster --hf-repo pangjunjie/SUDOKU --input mouse_brain.h5ad --species mouse --level region --n-clusters 12 --out region.csv
sudoku-st cluster --hf-repo pangjunjie/SUDOKU --input mouse_brain.h5ad --species mouse --level band --n-clusters 7 --out band.csv
sudoku-st cluster --hf-repo pangjunjie/SUDOKU --input mouse_brain.h5ad --species mouse --level cell-type --n-clusters 32 --out cell_type.csv
```

The cluster counts above are examples; use values appropriate to the section. With Leiden, `--n-clusters` searches resolution on all cells and returns the closest number found; without it, the command uses `--resolution` directly. The default is Leiden on a 15-nearest-neighbor graph of the embeddings. `--method kmeans --n-clusters K` is a lightweight alternative, **not** the paper's clustering method. Optional `--label-key region_label --min-class-cells 20 --min-class-fraction 0.001` reports ARI/NMI for eligible labeled cells. Labels never enter the model or resolution search. The manuscript used a class-count-matching search on the labeled subset and median aggregation over six sections; this standalone command is not a replication of that evaluator.

### 2. Masked spatial generation

Supply a window with raw counts for visible cells and `.obs['is_target']` true for cells to infer (or use `--mask-key`). Both visible and target cells need coordinates. Target expression rows may be all zeros: only visible rows are passed to the encoder. For a cropped window, replace `12.5` below with the measured whole-section pitch in micrometers.

```bash
sudoku-st generate --hf-repo pangjunjie/SUDOKU --input masked_window.h5ad --species human --pitch-um 12.5 --out generated_codes.csv
```

This decodes with 32 scheduled steps and temperature zero. The output contains target cell IDs, two predicted code indices, and their joint confidence at the commit step. It does **not** predict new cell coordinates or return gene-count matrices. Use at most 1,000 cells per window by default.

For **cell-type readout**, supply a CSV with `code0,code1,label` through `--code-labels`. Construct it from annotated, independent reference sections from the same tissue group, not from the evaluation section. The `code-map` command counts labels for each code pair and picks the majority label (ties break alphabetically); it does not update the model. The reference label CSV has `cell_id,label` columns.

```bash
sudoku-st embed --hf-repo pangjunjie/SUDOKU --input reference_section.h5ad --species human --out reference.npz
sudoku-st code-map --embeddings reference.npz --reference-labels reference_labels.csv --out code_labels.csv
sudoku-st generate --hf-repo pangjunjie/SUDOKU --input masked_window.h5ad --species human --code-labels code_labels.csv --label-key cell_type --out generated_types.csv
```

With `--label-key`, truth labels are read only for scoring after inference. The accuracy denominator is all annotated target cells; unmapped code pairs count as incorrect for those cells. `mapped_fraction` is reported separately. For type predictions without evaluation, omit `--label-key`.

### 3. Embeddings and cross-section niche retrieval

`embed` exports an NPZ archive with `ids`, `cell` (center-cell representations), `niche` (pooled representations), `latent` (pre-quantization expression latents), `codes`, and neighborhood metadata. The default neighborhood cap is 1,000 cells including the center. Nearest cells are retained when clipped and the command reports how many neighborhoods were clipped. Reduce `--neighborhood-batch` to lower attention memory usage.

```bash
sudoku-st embed --hf-repo pangjunjie/SUDOKU --input query_section.h5ad --species human --radius-um 150 --out query.npz
sudoku-st embed --hf-repo pangjunjie/SUDOKU --input target_section.h5ad --species human --radius-um 150 --out candidates.npz
sudoku-st retrieve --query-embeddings query.npz --query-cells query_cells.csv --candidate-embeddings candidates.npz --out retrieval.csv
```

`query_cells.csv` has a `cell_id` column listing the cells in one niche of interest. Their embeddings are averaged to make one query vector; candidates are ranked by cosine similarity. Use 150 µm for a HESTA-style readout or 318 µm for a DLPFC-style readout. To score a query, pass `--truth truth.csv --metric ap` for binary labels, or `--metric pearson` for continuous labels such as precomputed graph-kernel matching scores. The truth CSV has `cell_id,score` columns. Benchmark query manifests, cross-section splits, external graph-kernel scores, and paper-level aggregation are not included.

## Repository structure

```text
.
├── README.md
├── README_zh.md
├── pyproject.toml
├── examples/
│   └── smoke_test.py
└── src/sudoku_st/
    ├── cli.py           # Task entry points and output formats
    ├── model.py         # Weight loading, tokenizer, and spatial backbone
    ├── data.py          # AnnData input and gene-slot mapping
    ├── embedding.py     # Cell and niche representations
    ├── generation.py    # Masked-state decoding
    ├── readouts.py      # Clustering, retrieval, and metrics
    └── assets/         # Gene-slot map and weight integrity manifest
```
