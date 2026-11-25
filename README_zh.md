<p align="center"><a href="README.md">English</a> &nbsp;|&nbsp; <strong>简体中文</strong></p>

<h1 align="center">Cyto.Spatial (SUDOKU)</h1>

<p align="center">基于空间转录组的组织表征与掩码细胞状态预测</p>

<p align="center">
  <img src="docs/assets/readme-badges.svg" alt="Python 3.10+, inference and evaluation, human and mouse">
</p>

## 项目简介

Cyto.Spatial (SUDOKU) 利用基因计数和空间坐标分析人和小鼠组织里的细胞分布。数据完整时，模型提取细胞和邻域表征，用于聚类和跨切片检索；部分细胞被遮蔽时，模型根据周围可见的细胞，预测**给定坐标**上的细胞状态。

本仓库**仅提供推理和下游评测**，不含训练或微调代码、优化器状态、模型权重、研究数据或评测划分。发布的空间模型权重使用配套表达编码器的第二级码本，修正了旧版缓冲区；空间主干和预测头的已学习参数不变。

## 模型架构

[![SUDOKU 模型架构：两级表达编码与感知空间坐标的 Transformer 支持表征和掩码细胞补全](docs/assets/sudoku-architecture.png)](docs/assets/sudoku-architecture.png)

1. **表达编码与量化（左上）。** 表达编码器将每个细胞的基因计数转换为连续向量，再通过两级向量量化，用一个粗粒度编码和一个残差编码描述细胞状态。图中的重构解码器用于训练表达编码器，不参与本仓库的推理流程。
2. **空间主干（左侧）。** 去噪 Transformer 接收可见细胞的连续向量，通过二维旋转位置编码（2D-RoPE）引入空间坐标。对被遮蔽的细胞，模型用可学习的掩码向量替代其表达向量，但保留坐标。两个预测头分别预测粗粒度编码和残差编码。图中的随机掩码比例和交叉熵损失仅用于说明预训练。
3. **表征（右上，`t = 0`）。** 所有输入均可见时，空间主干输出包含邻域上下文的细胞表征。对邻域内的表征做池化，可得到用于聚类、跨切片检索等下游任务的邻域表征。
4. **生成（右下，`t > 0`）。** 推理逐步补全掩码位置，优先确定置信度较高的编码对，并将已补全的状态作为后续步骤的上下文。当前发布版只预测**给定坐标**上的细胞状态，不生成新的坐标，也不提供图中所示的克隆条件生成流程。

## Key Benchmark Results

下表为文章中的基准结果，粗体只比较两列零样本结果。当前发布包不含任务微调权重和完整评测数据。

| 任务 / 指标 | SUDOKU 零样本 | 最佳零样本基线 | SUDOKU 微调 |
| --- | ---: | ---: | ---: |
| HESTA 邻域检索：8 个器官平均 AUPRC | **0.486** | 0.303 (scGPT-spatial) | 0.496 |
| DLPFC 邻域检索：7 类皮层交界平均 Pearson r | **0.490** | 0.223 (TERRA) | 0.687 |
| 小鼠脑多尺度聚类：3 个层级平均 ARI | **0.408** | 0.255 (scGPT-spatial) | 0.452 |
| 掩码生成：全部 972 道问题的细胞类型准确率 | 0.355 | **0.385** (距离加权 300-NN) | 0.401 |

### 表征：跨切片邻域检索

[![HESTA 心脏和 DLPFC 皮层交界检索示例：参考标注、SUDOKU 与 CellPLM 的相似度图和评测指标](docs/assets/niche-retrieval-benchmark.png)](docs/assets/niche-retrieval-benchmark.png)

**检索案例。**（a）用 HESTA 的一个心脏邻域查询另一张切片中的对应区域，SUDOKU 和 CellPLM 的 AUPRC 分别为 0.99 和 0.61。（b）用 DLPFC 的 L4/L5 交界处作为查询，将相似度图与根据皮层标签得到的参考分数比较，Pearson r 分别为 0.87 和 0.24。图中数值为单个案例，不是评测平均值。

### 生成：掩码细胞状态补全

[![四种掩码形状在 40% 遮蔽比例及三个难度的脑组织窗口中的示例](docs/assets/masked-generation-benchmark.png)](docs/assets/masked-generation-benchmark.png)

**评测输入，不是预测结果。** 四列是遮蔽比例为 40% 时的四种掩码形状，三行对应三个难度。灰色表示模型可见的细胞，彩色表示待补全细胞的真实类型；这些标签不提供给模型。在 972 道题上，SUDOKU 的零样本准确率为 0.355，低于距离加权 300-NN（0.385），微调后为 0.401。

### 生成：SPAC-seq 免疫募集

[![SPAC-seq 免疫募集对比：相关系数、克隆排名误差及肿瘤克隆周围实测与生成的细胞分布](docs/assets/spacseq-generation-benchmark.png)](docs/assets/spacseq-generation-benchmark.png)

**实测与生成的细胞分布。**（a）比较不同克隆的预测与实测免疫细胞比例，计算 Spearman 相关系数。（b）归一化克隆排名误差，越低越好。（c）图中克隆周围环带的实测免疫细胞比例为 65%，SUDOKU 的生成结果为 63%，GeST 为 10%。当前发布包不包含 SPAC-seq 流程。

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
