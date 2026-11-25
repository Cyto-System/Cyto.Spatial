<p align="center"><a href="README.md">English</a> &nbsp;|&nbsp; <strong>简体中文</strong></p>

<h1 align="center">SUDOKU：通过生成学习理解组织空间结构</h1>

<p align="center">面向空间转录组的表征学习与掩码细胞状态补全</p>

<p align="center">
  <img src="docs/assets/readme-badges.svg" alt="Python 3.10+, inference and evaluation, human and mouse">
</p>

## 项目简介

SUDOKU 是面向细胞分辨率空间转录组的基础模型。表达编码器把人和小鼠的基因计数映射到共同的直系同源基因空间，并将每个细胞表示为连续向量和两级离散编码。空间 Transformer 在完整观测时提取细胞和邻域表征，用于聚类与跨切片检索；在部分观测时，根据可见邻居补全**已知坐标**处被遮蔽的细胞状态。

本仓库**仅提供推理和下游评测**，不含训练或微调代码、优化器状态、模型权重、研究数据或评测划分。发布的空间模型权重使用配套表达编码器的第二级码本，修正了旧版缓冲区；空间主干和预测头的已学习参数不变。

## 模型架构

[![SUDOKU 模型架构：两级表达编码与感知空间坐标的 Transformer 支持表征和掩码细胞补全](docs/assets/sudoku-architecture.png)](docs/assets/sudoku-architecture.png)

1. **表达编码与量化（左上）。** 表达编码器将每个细胞的基因计数转换为连续向量，再通过两级向量量化，用一个粗粒度编码和一个残差编码描述细胞状态。图中的重构解码器用于训练表达编码器，不参与本仓库的推理流程。
2. **空间主干（左侧）。** 去噪 Transformer 接收可见细胞的连续向量，通过二维旋转位置编码（2D-RoPE）引入空间坐标。对被遮蔽的细胞，模型用可学习的掩码向量替代其表达向量，但保留坐标。两个预测头分别预测粗粒度编码和残差编码。图中的随机掩码比例和交叉熵损失仅用于说明预训练。
3. **表征（右上，`t = 0`）。** 所有输入均可见时，空间主干输出包含邻域上下文的细胞表征。对邻域内的表征做池化，可得到用于聚类、跨切片检索等下游任务的邻域表征。
4. **生成（右下，`t > 0`）。** 推理逐步补全掩码位置，优先确定置信度较高的编码对，并将已补全的状态作为后续步骤的上下文。当前发布版只预测**给定坐标**上的细胞状态，不生成新的坐标，也不提供图中所示的克隆条件生成流程。

## Key Benchmark Results

下列数值来自稿件基准实验，不是当前发布包的运行结果。表中标明零样本与微调设置；发布包不含任务微调权重或完整评测数据，不能直接复现这些分数。

### 零样本与微调总览

| 任务 / 指标 | SUDOKU 零样本 | 最佳零样本基线 | SUDOKU 微调 |
| --- | ---: | ---: | ---: |
| HESTA 邻域检索：8 个器官平均 AUPRC | **0.486** | 0.303 (scGPT-spatial) | 0.496 |
| DLPFC 邻域检索：7 类皮层交界平均 Pearson r | **0.490** | 0.223 (TERRA) | 0.687 |
| 小鼠脑多尺度聚类：3 个层级平均 ARI | **0.408** | 0.255 (scGPT-spatial) | 0.452 |
| 掩码生成：全部 972 道问题的细胞类型准确率 | 0.355 | **0.385** (距离加权 300-NN) | 0.401 |

粗体仅比较零样本两列。生成任务上，SUDOKU 的零样本准确率低于距离加权 300-NN，微调后为 0.401。

### 表征任务：跨切片邻域检索

[![HESTA 心脏和 DLPFC 皮层交界检索示例：参考标注、SUDOKU 与 CellPLM 的相似度图和评测指标](docs/assets/niche-retrieval-benchmark.png)](docs/assets/niche-retrieval-benchmark.png)

**跨切片邻域检索示例。**（a）以 HESTA 的一个心脏邻域为查询，在另一张切片中检索心脏区域；精确率–召回率曲线比较检索结果，SUDOKU 与 CellPLM 的 AUPRC 分别为 0.99 和 0.61。（b）以 DLPFC 的 L4/L5 皮层交界为查询，将相似度与基于皮层标签计算的参考匹配分数比较，Pearson r 分别为 0.87 和 0.24。这些是单个案例，不是表中的基准平均值。

HESTA 按器官报告 AUPRC，DLPFC 按皮层交界类型报告 Pearson 相关系数；WM 表示白质。以下两张表的 SUDOKU 为任务微调设置，粗体为每列最佳（含并列）。

**HESTA — AUPRC ↑**

| 方法 | 脑 | 肝 | 脊髓 | 软骨 | 神经节 | 肌肉 | 心脏 | 颌部 |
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

| 方法 | L3–L4 | L4–L5 | L5–L6 | L6–WM | L3–L4–L5 | L4–L5–L6 | L5–L6–WM |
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

### 表征任务：小鼠脑多尺度聚类

MERFISH 数据上，分别对脑区、层状带和细胞类型计算 ARI 与 NMI，再取 6 张切片的中位数。SUDOKU 为微调设置。

| 方法 | 脑区 ARI | 脑区 NMI | 层状带 ARI | 层状带 NMI | 细胞类型 ARI | 细胞类型 NMI |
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

### 生成任务：掩码细胞状态补全

[![四种掩码形状在 40% 遮蔽比例及三个难度的脑组织窗口中的示例](docs/assets/masked-generation-benchmark.png)](docs/assets/masked-generation-benchmark.png)

**如何读生成评测图（输入示例，不是预测结果）。** 四列对应 40% 遮蔽比例下的四种掩码形状，三行分别是简单、中等和困难的 500 细胞窗口。灰点为模型可见的细胞，彩点为待补全细胞，颜色表示真实细胞类型；模型不会获得这些真实类型。下表报告的是待补全细胞的预测准确率。

在 31 张切片的 972 道问题上评估，单个窗口含 500 个细胞。指标为掩码细胞的类型准确率，不是基因表达重建精度。以下两张表比较微调后的 SUDOKU 与稿件主表中的 GeST 和空间近邻基线。

**按组织组别**

| 组织组别 | 1-NN | 5-NN | GeST | SUDOKU |
| --- | ---: | ---: | ---: | ---: |
| 人脑（AD） | 0.439 | 0.514 | 0.485 | **0.563** |
| 人脑（对照） | 0.372 | 0.457 | 0.444 | **0.469** |
| 小鼠脑（M1） | 0.249 | 0.266 | 0.228 | **0.290** |
| 小鼠脑（M2） | 0.297 | 0.314 | 0.294 | **0.344** |
| 小鼠肾（损伤） | 0.269 | 0.296 | 0.317 | **0.320** |
| 小鼠肾（对照） | 0.382 | 0.377 | 0.396 | **0.406** |

**按遮蔽几何与难度**

| 遮蔽几何 | 难度 | 1-NN | 5-NN | GeST | SUDOKU |
| --- | --- | ---: | ---: | ---: | ---: |
| 散点 | 简单 | 0.450 | 0.474 | 0.503 | **0.508** |
| 散点 | 中等 | 0.339 | 0.346 | 0.321 | **0.378** |
| 散点 | 困难 | 0.215 | 0.251 | 0.249 | **0.267** |
| 内部块 | 简单 | 0.433 | 0.502 | 0.476 | **0.534** |
| 内部块 | 中等 | 0.307 | 0.368 | 0.326 | **0.390** |
| 内部块 | 困难 | 0.198 | 0.232 | 0.261 | **0.263** |
| 外壳 | 简单 | 0.434 | 0.488 | 0.486 | **0.498** |
| 外壳 | 中等 | 0.323 | 0.324 | 0.282 | **0.376** |
| 外壳 | 困难 | 0.202 | 0.253 | 0.249 | **0.282** |
| 多块 | 简单 | 0.448 | 0.504 | 0.483 | **0.521** |
| 多块 | 中等 | 0.315 | 0.330 | 0.296 | **0.373** |
| 多块 | 困难 | 0.199 | 0.246 | 0.252 | **0.278** |

### 扩展评测：SPAC-seq 免疫募集

[![SPAC-seq 免疫募集对比：相关系数、克隆排名误差及肿瘤克隆周围实测与生成的细胞分布](docs/assets/spacseq-generation-benchmark.png)](docs/assets/spacseq-generation-benchmark.png)

**SPAC-seq 生成结果。**（a）各切片内，预测与实测免疫细胞比例在不同克隆之间的 Spearman 相关系数；每个点代表一张切片。（b）归一化克隆排名误差，越低越好。（c）在一个克隆案例中，围绕克隆的 50 µm 环带内，实测免疫细胞比例为 65%，SUDOKU 生成结果为 63%，GeST 为 10%。空间图对比了相同位置上实测与生成的细胞类型。这是文章中的基准结果，不是当前发布包可运行的流程。

Spearman 相关系数为 3 张切片的平均值。当前仓库不含该评测的推理流程或专用权重。

| 方法 | Spearman r ↑ | 归一化排名误差中位数 ↓ |
| --- | ---: | ---: |
| 表达插值 | 0.11 | 0.28 |
| GeST | 0.49 | 0.20 |
| SUDOKU | **0.77** | **0.12** |

## 快速上手

使用 Python 3.10 或以上版本。在仓库根目录安装，`leiden` 扩展供默认的图聚类使用：

```bash
python -m pip install '.[leiden]'
sudoku-st --help
```

权重仓库入口在 GitHub 页面右侧的 **About**。权重目前私密；在线加载前，请在本地使用 `hf auth login`，以有访问权限的账号完成登录。不要将 Token 写进命令、笔记本或仓库。

- `tokenizer.safetensors`：表达编码器、推理用归一化统计量和两级码本。
- `spatial_model.safetensors`：空间主干、掩码嵌入和两级预测头。

指定 `--hf-repo pangjunjie/SUDOKU` 下载和缓存权重（可用 `--revision COMMIT_SHA` 固定版本），或用 `--weights-dir ./weights` 离线加载；二选一。离线目录须放入上述两个同名文件。加载时检查文件大小、SHA-256 和码本一致性，不反序列化 Python pickle。默认使用 CPU；安装支持 CUDA 的 PyTorch 后可用 `--device cuda`。

```python
from sudoku_st import load_model

model = load_model(hf_repo="pangjunjie/SUDOKU", device="cpu")
# Offline alternative:
# model = load_model(weights_dir="./weights", device="cpu")
```

SUDOKU 使用自定义架构，请用 `sudoku_st.load_model`，不要用 `AutoModel`。

## 在自己的数据上运行

### 输入要求

| 输入 | 要求 |
|---|---|
| AnnData 文件 | `.h5ad`。表征提取和聚类每次处理一张切片，掩码生成每次处理同一张切片内的一个窗口。 |
| `.X` | 原始非负整数基因计数，不要使用已经归一化的表达矩阵。建议使用 CSR 稀疏或稠密矩阵。模型丢弃未匹配基因，并按匹配到的计数做每细胞 10,000 总量归一化和 `log1p`。 |
| 基因 ID | 在 `.var_names` 中使用无版本后缀的 Ensembl ID，或通过 `--gene-id-col COLUMN` 指定 `.var` 中的列。用 `--species human` 或 `--species mouse` 指定物种。模型有 15,903 个基因槽位，默认至少匹配 50%。不建议为靶向面板随意降低 `--min-gene-coverage`，这类数据的效果尚未确认。重复映射保留首次出现的基因。 |
| 坐标 | 两列有限数值。优先读取 `.obs['x']` 和 `.obs['y']`，否则读取 `.obsm['spatial']`。`--coord-scale-um` 表示每坐标单位对应的微米数，默认 1；RoPE 默认按正最近邻距离的中位数缩放，裁剪窗口建议用 `--pitch-um` 传入整张切片的间距。 |
| 细胞 ID | `.obs_names` 必须唯一，用于输出和表间关联。 |
| 输出 | 父目录须存在，输出文件不可已存在。可选评测指标以 JSON 打印。 |

### 1. 多尺度聚类

| `--level` | 邻域半径 | 用于聚类的表征 |
|---|---:|---|
| `region` | 100 µm | 邻域平均池化表征 |
| `band` | 50 µm | 邻域平均池化表征 |
| `cell-type` | 50 µm | 带邻域上下文的中心细胞表征 |

```bash
sudoku-st cluster --hf-repo pangjunjie/SUDOKU --input mouse_brain.h5ad --species mouse --level region --n-clusters 12 --out region.csv
sudoku-st cluster --hf-repo pangjunjie/SUDOKU --input mouse_brain.h5ad --species mouse --level band --n-clusters 7 --out band.csv
sudoku-st cluster --hf-repo pangjunjie/SUDOKU --input mouse_brain.h5ad --species mouse --level cell-type --n-clusters 32 --out cell_type.csv
```

簇数是示例，请按切片实际情况设置。默认对表征建立 15 近邻图后运行 Leiden。指定 `--n-clusters` 会在所有细胞上搜索最接近目标簇数的分辨率；不指定时使用 `--resolution`。可选 `--method kmeans --n-clusters K` 是轻量替代，不是稿件中的方法。输出是**簇编号**，并不会自动为簇命名。提供 `--label-key region_label --min-class-cells 20 --min-class-fraction 0.001` 可对合格标注细胞计算 ARI/NMI，标签不参与模型推理或分辨率搜索。此入口不同于稿件在标注子集上匹配类别数、再跨 6 张切片取中位数的评测流程。

### 2. 掩码细胞状态补全

在输入窗口的 `.obs['is_target']` 中把待预测细胞标为 `true`（或用 `--mask-key` 指定其他列）。可见和目标细胞均须有坐标；只有可见细胞的原始 counts 会送入表达编码器，目标细胞的表达行可以全零。下例的 `12.5` 应替换为整张切片测量得到的间距（微米）。

```bash
sudoku-st generate --hf-repo pangjunjie/SUDOKU --input masked_window.h5ad --species human --pitch-um 12.5 --out generated_codes.csv
```

默认使用 32 步、零温度解码，窗口最多 1,000 个细胞。输出包括目标细胞 ID、两级预测编码和提交预测时的联合置信度；**不会生成新坐标或基因计数矩阵**。

如需输出**细胞类型**，用 `--code-labels` 传入包含 `code0,code1,label` 的映射表。用来自相同组织组别且带标注的独立参考切片构建映射，不要使用被评测切片。参考标注 CSV 包含 `cell_id,label`；`code-map` 为每个编码组合选取出现次数最多的标签（并列时按字母顺序），不更新模型。

```bash
sudoku-st embed --hf-repo pangjunjie/SUDOKU --input reference_section.h5ad --species human --out reference.npz
sudoku-st code-map --embeddings reference.npz --reference-labels reference_labels.csv --out code_labels.csv
sudoku-st generate --hf-repo pangjunjie/SUDOKU --input masked_window.h5ad --species human --code-labels code_labels.csv --label-key cell_type --out generated_types.csv
```

`--label-key` 只在推理结束后读取真值以评分；准确率分母包含所有有标注的目标细胞，无映射的编码视为错误，并单独报告 `mapped_fraction`。只预测不评分时省略 `--label-key`。

### 3. 表征提取与跨切片邻域检索

`embed` 导出的 NPZ 包含细胞 ID `ids`、中心细胞表征 `cell`、池化邻域表征 `niche`、量化前表达向量 `latent`、离散编码 `codes` 和邻域元数据。默认每个邻域最多 1,000 个细胞（含中心细胞），超出时保留最近的细胞并报告发生截断的邻域数。可降低 `--neighborhood-batch` 以节省注意力计算内存。

```bash
sudoku-st embed --hf-repo pangjunjie/SUDOKU --input query_section.h5ad --species human --radius-um 150 --out query.npz
sudoku-st embed --hf-repo pangjunjie/SUDOKU --input target_section.h5ad --species human --radius-um 150 --out candidates.npz
sudoku-st retrieve --query-embeddings query.npz --query-cells query_cells.csv --candidate-embeddings candidates.npz --out retrieval.csv
```

`query_cells.csv` 的 `cell_id` 列列出查询邻域的细胞。将这些细胞对应的邻域表征取平均作为查询向量，再按余弦相似度对候选排序。可用 150 µm 作为 HESTA 风格的读出半径，318 µm 作为 DLPFC 风格半径。若有 `cell_id,score` 格式的真值 CSV，二元真值用 `--truth truth.csv --metric ap`，连续真值（如预计算的图核匹配分数）用 `--metric pearson`。仓库不含原始评测的查询清单、切片划分、外部图核分数或论文级汇总流程。

## 仓库结构

```text
.
├── README.md
├── README_zh.md
├── pyproject.toml
├── examples/
│   └── smoke_test.py
└── src/sudoku_st/
    ├── cli.py           # 任务入口、输出格式
    ├── model.py         # 权重加载、表达编码器和空间主干
    ├── data.py          # AnnData 读取和基因映射
    ├── embedding.py     # 细胞和邻域表征
    ├── generation.py    # 掩码解码
    ├── readouts.py      # 聚类、检索和评测指标
    └── assets/          # 基因槽位映射和权重校验清单
```
