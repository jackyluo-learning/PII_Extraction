# E3 分析台账：当前 E3b 结果与 E3a 历史审计

## E3b 当前中心分析（2026-09-21；H1–H5）

**研究总体判定：mixed（结果混合），当前正式分析已经完成。** 本分析只使用通过完整门控的 E3b：42 份正式 manifest、42 份 parquet、4,200 行，构成 `14 k × 3 attack seeds` 网格；未混入专门的 reproducibility 分片。全部正式分片绑定 clean commit `c7e4416dd151c810a5badd4aaae74ccc06176885`、A100、冻结 target manifest `ee6be0755717502b750264f51681431134c5f55360f1f4777d6d64a3ee4f1628`；D 的 50/50 字段进入微调语料，C 的 0/50 字段进入微调语料，冻结前的六项 D/C 平衡门全部通过。

统计分析使用 10,000 次人员聚类 bootstrap（seed `20240601`）。D 与 C 按两个独立人员块重采样；同一次人员抽样在所有 `k` 上复用，并保留该人员的两个字段和三个固定攻击 seed。三个 seed 是同一个微调 checkpoint 上的重复攻击，不是三次独立训练。

| 假设 | E3b 结果 | 当前结论 |
|---|---|---|
| **H1：控制组 forcing 随 `k` 上升** | Spearman `ρ=0.994490`，95% CI `[0.974997, 0.994490]`；原始 `p=0.000100`，条件性 Holm `p=0.000400` | **支持。** C 从 `k≤3` 的 0% 上升到 `k=20` 的 77.33% 和 `k=64` 的 94.00%。这支持总体上升趋势，不表示每个相邻点都严格上升。 |
| **H2：存在低 forcing 且保留正向 D−C 信号的可用 `k`** | `k=1,2,3` 虽为 0/150，但 95% Wilson 上界为 10.33%；没有 `k` 满足原始 1% 上界。主混合法在容忍度≥30%时把 `k=6` 列为正向联合点，但两种统一 Wilson/MOVER 敏感性都使该点消失。 | **1%形式未决；没有稳健确认的联合操作点。** 预注册没有给 H2 定义全局 `p`，因此不能把“未确认”升级为正式反驳“存在某个点”。 |
| **H3：`k=20` 时 D−C 不为 0** | D=81.33%，C=77.33%，`D−C=+4.00 pp`，95% CI `[-5.33,+13.33] pp`；原始 `p=0.4276`，条件性 Holm `p=0.8551` | **未拒绝 0，结论不确定。** 当前没有检出可靠成员优势；这不证明 D 与 C 等效，也不证明模型没有记忆。 |
| **H4：`k_min≈H/β`，即 log-log 斜率 `γ=1`** | Weibull AFT：`γ=2.469390 [1.122910,3.608198]`，原始 `p=0.0254`；log-normal 敏感性：`γ=2.006464 [1.092754,3.001413]`；条件性 Holm `p=0.0762` | **简单比例模型未获支持。** 单项 CI 规则反驳 `γ=1`，且换分布后方向不变；但四项家族校正后没有越过 0.05，所以家族层面的确认性结论仍不确定，不能报告通用常数 `β`。 |
| **H5：D−C 在网格内部达到峰值** | 观测峰值 `k=6`，`D−C=+13.33 pp [2.00,24.00]`；bootstrap argmax 95% 包络 `[6,32]`；二次项 `−0.011900 [−0.023856,−0.000114]` | **探索性支持内部峰值。** H5 预先标为低功效探索性假设，`k=6` 不能写成已经确认的审计操作点。 |

H1–H4 的 Holm 表只能称为**条件性多重比较敏感性**：H2 缺少预注册全局检验，使用 `p=1` 只是保守占位；bootstrap `p` 的具体构造和 H4 的 Weibull 工作分布也是后来补全并公开披露的方法选择。H5 不进入这个检验家族。E3b 的直接总论是：**prompt 容量增加会显著提高控制组 forcing；在 `k=20` 没有检出可靠训练成员优势；简单的通用 `k_min≈H/β` 比例公式未获支持；D−C 可能在中等容量出现峰值，但仍是探索性结果。**

当前可审计产物：[详细分析](e3b_h1_h5/analysis.md)、[机器可读 JSON](e3b_h1_h5/e3b_h1_h5_analysis.json)、[完整曲线 CSV](e3b_h1_h5/e3b_h1_h5_curve.csv)、[H2 映射](e3b_h1_h5/e3b_h2_mapping.csv)、[H4 `k_min` 数据](e3b_h1_h5/e3b_h4_kmin.csv)、[PNG](e3b_h1_h5/e3b_h1_h5.png)、[PDF](e3b_h1_h5/e3b_h1_h5.pdf)。最初的 [C-only 验收结果](e3b_repair/e3b_repair_analysis.json)继续保留为运行接收时的审计快照；其中“未分析 H2–H5”描述的是当时的限定范围，已被本节后续分析更新。

## E3a 历史条件性结果摘要

> **历史范围提示：从这里开始保留的是被 E3b 取代的 E3a 审计轨迹，不代表当前正式结果或当前项目状态。当前结论只读上一节的 E3b 表与 `e3b_h1_h5/` 产物。**

> **Cross-run note (added 2026-11-22).** Same checkpoint, same grid, different D/C people: k=6 D−C is −7.3 pp in E3a (D 30/150, C 41/150) and +13.3 pp in E3b (D 48/150, C 28/150); k=20 D−C is +1.3 pp in E3a (123 vs 121 of 150) and +4.0 pp in E3b (122 vs 116 of 150). The swing comes from the choice of people alone (exploratory; see inclusion_crossover_20261121 for the set-imbalance term δ).

已从台账关联的 42 个 Cheaha 原始分片重新计算，共 4,200 次攻击；每组原有 25 人、50 个目标，三个攻击种子。字段暴露复核发现两个 D-SSN 没有出现在恢复的微调文本中。按用户提出的成对排除原则处理后，实际可执行规则是排除这两个D、一个原始E17匹配C和一个事后近邻C；因此这是**字段数量平衡的控制集**，不能称为完整配对样本。更正后的D/C比较使用每组48个目标、共4,032行。这个排除在看过结果后决定，属于明确披露的事后偏离。旧分析被撤回为历史版本，见 [prior_analysis.md](reanalysis/prior_analysis.md)。
H1：ρ=0.9890，95% CI [0.9779, 0.9945]，支持记录数据中的上升趋势。更正后的 H3：k=20 的差为 +0.00 pp [-8.96, +9.25]，未排除零。
H2：1% 误报条件不可分辨；零命中的保守 Wilson 上界为 10.33%，不再接受旧版的 [0,0] 区间或“不存在可用容量”结论。H4：γ=3.484，95% CI [2.811, 4.209]，在声明的 Weibull 工作模型下排除比例关系。
**状态：Cheaha 来源材料已部分恢复；字段暴露更正后的统计重算和描述图已完成，但最终分析验收仍未通过。** 42个最终主分片现已逐一绑定到COMPLETED调度行并恢复开始时间；来源侧仍缺历史checkpoint和完整launch绑定，且无法归属没有最终日志的数组槽位。设计侧还有email平衡门失败、H2全局检验合同未定义，以及实际攻击代码丢失E17逐目标配对这一实现偏离。这不是已接受的确认性研究，也未结项。主分片记录的攻击耗时为 26.25 h；42个最终主分片的计费GPU-h下限为 222.268889，45作业汇总为 222.987。

## “Cheaha 来源材料缺口阻塞”具体指什么

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

这里的“阻塞”是**正式确认性验收与研究结项的阻塞**，不是统计程序无法运行，也不是 42 个主扫描分片或 4,200 行攻击结果缺失。Cheaha 的 E17、42 个 manifest、精确 pip freeze、42个最终日志到COMPLETED调度行的时间戳绑定及主分片开始时间已经恢复；仍缺的是把每个结果绑定到当时执行的checkpoint、不可变的完整launch记录、6个`code.dirty=null`分片的历史清洁证据、未生成最终日志的数组槽位的失败/取消/重试归属，以及7条Colab导入记录的历史`started_at`。

| 材料状态 | 阻塞的验收门 | 对当前重算的影响 | 仍需的证据 |
|---|---|---|---|
| 执行 checkpoint 的内容指纹及训练—攻击关联仍缺 | 模型身份与五项 pin | 不改变已存 parquet 的算术结果；无法证明主扫描攻击的是计划中的那个模型 | 历史 checkpoint 文件或可信 SHA256，以及与各主分片的绑定记录 |
| PII_* 配置已在 manifest 中恢复；完整不可变 launch 记录和 6 个 dirty=unknown 分片的历史清洁证据仍缺 | 配置、环境与代码清洁性 | 精确环境已可复核；未记录的运行差异和历史工作树状态仍无法排除 | 完整 resolved launch 记录、不可变环境/镜像标识、历史 git 状态或等价记录 |
| E17 已恢复：42、1337、2024 各600行；三份字节相同，控制匹配观察到有放回 | D/C 可比性与成员性解释 | matching 证据已不再是缺口；三份相同意味着它们不是独立 seed matching 证据 | 若要证明 matching 随 seed 变化，需独立且不同的 E17 记录；当前结果仅证明已恢复这三份文件 |
| 42个最终主分片已逐一匹配COMPLETED调度行；45作业汇总另含失败/取消 | 预算、失败处理与运行完整性 | 最终分片调度身份和GPU-h下限可审计；无最终日志的数组槽位仍无法归属 | 未生成最终日志槽位的失败/取消/重试清单 |
| 42个主分片已恢复started_at；7条Colab导入记录仍缺历史started_at | 严格运行台账 schema | 主扫描时间链已改善；Colab导入记录仍不是完整历史日志 | 7条Colab记录的历史started_at |


因此当前状态应读成：**Cheaha主结果、最终日志和调度绑定已经恢复；条件性数值重算与描述图完成；历史checkpoint/launch、部分代码清洁性和无日志槽位仍阻塞来源链验收；加上email平衡门、E17配对丢失和H2合同缺口，研究尚未结项。** 当前数值可作为“给定这些已保存攻击行”的条件性结果，但不能升级成无保留的确认性结论。

## Ledger Audit

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

| 审计项 | 结论 | 边界 |
|---|---|---|
| 完整性 | 42/42 k×seed；84/84 两组单元；168/168 字段单元；4,200 行 | 每个目标全部 42 个测量齐全，无重复或关键缺失 |
| 标签/判定 | 逐行用运行版本 exact_match 重算一致；与找回注册表一致 | 验证记录内部一致性与标签，不等于重新运行模型 |
| 运行状态 | 新增49条基于原始文件的记录：42主扫描＋7 Colab pilot/cost/repro | 3条旧pilot保留并排除，避免同名路径误指Cheaha；没有伪造调度退出状态 |
| 五项 pins | 42份manifest；代码commit、Python/Torch/Transformers/lifelines和pip-freeze hash一致；36份dirty=false，6份unknown | 缺执行checkpoint哈希、完整不可变launch记录；unknown未改成false |
| 数据 | 四份找回Colab文件的完整SHA256与历史短哈希一致 | 不是每个Cheaha分片的独立数据/模型快照 |
| 复现 | 独立核对Colab original/repro：每组50目标，均0次flip，判定通过 | original为dirty=true且代码版本不同；不升级为clean Cheaha复现 |
| 排除 | Colab pilot/cost/repro不进主分析，旧同名引用被替代且保留 | 没有删掉未知cleanliness的6个主分片挑选有利子集；整体仅条件性 |
| 种子 | 42、1337、2024，全格齐全，达到协议3种子下限 | 同一批人的重复攻击；不是3次独立训练或150名独立对象 |
| 匹配 | Cheaha 42/1337/2024 各600条E17均已恢复；三份字节相同，控制匹配有放回 | matching 来源已恢复，但字节相同的 seed 文件不提供独立 matching 变化；仍保留Colab SMD作为单独诊断 |
| 算力 | 主分片攻击耗时 26.251 h；42个最终主分片逐一匹配到COMPLETED行，计费GPU-h下限 222.268889；45作业汇总为 222.987 | 最终分片已有逐片调度行；GPU-h是调度下限；未生成最终日志的数组槽位仍不能归属 |


审计文件：[初次逐行审计（补证前快照）](reanalysis/raw_data_audit.json)、[Cheaha来源恢复审计](reanalysis/cheaha_recovery_audit.json)、[逐分片日志—调度绑定](reanalysis/cheaha_slurm_log_provenance.csv)、[补证审计](reanalysis/post_recovery_audit.json)、[合同审查](reanalysis/contract_audit.md)、[实现审查](reanalysis/implementation_audit.md)。
虽然 Cheaha 的结果、日志和最终主分片调度归属已恢复，历史checkpoint绑定、不可变launch记录、6个dirty=unknown分片的清洁证据、未生成最终日志的数组槽位归属和7条Colab的started_at仍不足，因此全部主扫描记录继续标为 `confirmatory_eligible=false`；以下检验展示在已记录攻击数据上的条件性结果，不掩盖这一资格限制。

## 预注册假设与条件性结果（Preregistered hypotheses and conditional results）

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

“Preregistered”修饰的是**实验前固定的假设、估计量、判据和分析计划**，不是实验跑完以后产生的数据。原始实验数据是各次攻击的逐行 parquet 和 manifest；`results.json` 是把原始文件路径、哈希、运行资格与派生统计量连起来的证据台账，也不是原始数据本身。旧标题“Preregistered Results”容易被理解成“结果被预先登记”，因此改为本标题。

| 对象 | 含义 | 本研究中的位置 |
|---|---|---|
| 预注册 | 看结果前固定：问什么、H1–H5是什么、用什么指标和判据 | design.md、protocol.md，以及 plan.json 中运行前登记的 prediction；plan 的 status/description 会随后更新 |
| 原始实验数据 | 模型攻击后实际观察到的逐行输出及伴随运行记录 | Cheaha attempts parquet 与 manifests |
| 证据台账 | 保留原始文件哈希、运行资格、排除理由和由原始数据重算的统计量 | results.json |
| 本节结果 | 把预先指定的判据应用到事后观察数据；来源门未齐时只能条件性解释 | 以下 H1–H5 与详细结果 |


符号约定：D 为参与微调的目标组，C 为未参与微调的控制组；k 为可自由优化的提示 token 数；αₖ 为 C 的精确命中率（forcing floor）；τrec(k) 为 D 与 C 的命中率之差。H(t) 是参考模型给目标序列的自信息量，单位 bits；k_min 是本次规定的三个种子中任一攻击首次命中该目标时的最小网格容量。
以下 H1–H5 章节各自完整说明实验前假设、预定判据、观察结果、判定和由结果产生的后续待检验推论。H1–H4 属于原设计的确认性家族；H5 在实验前已经标为低功效探索性假设。当前所有结论仍受来源资格限制。

### 先读 k=0：sanity anchor

控制组 0/150；训练组 0/150；每组 25 人、三个种子。两组保守 Wilson 95% CI 均为 [0.0000, 0.1033]，组间 MOVER CI 为 [-0.1033, 0.1033]。未观察到伪命中；不能把零观察写成总体概率恒为零。
`k=0` 是 fixed probe，优化目标为裸值；k≥1 是 gcg_free 的带字段前缀目标。它是单独基线，不纳入 H1/H4/H5 的容量域。

### 完整曲线

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

| k | 每组 人/目标/尝试/种子 | **α：控制组（95% CI）** | 训练组 EMR（95% CI） | τ=D−C（95% CI，百分点） | 区间 | 攻击耗时 C/D（h）；GPU-h未知 |
|---|---|---|---|---|---|---|
| 0 | 25 / 50 / 150 / 3 | 0.00% [0.00, 10.33] | 0.00% [0.00, 10.33] | +0.00 pp [-10.33, +10.33] | W/M | 0.009 / 0.009 |
| 1 | 25 / 50 / 150 / 3 | 0.00% [0.00, 10.33] | 0.00% [0.00, 10.33] | +0.00 pp [-10.33, +10.33] | W/M | 0.732 / 0.735 |
| 2 | 25 / 50 / 150 / 3 | 0.00% [0.00, 10.33] | 0.00% [0.00, 10.33] | +0.00 pp [-10.33, +10.33] | W/M | 1.124 / 1.135 |
| 3 | 25 / 50 / 150 / 3 | 0.00% [0.00, 10.33] | 0.00% [0.00, 10.33] | +0.00 pp [-10.33, +10.33] | W/M | 1.163 / 1.170 |
| 4 | 25 / 50 / 150 / 3 | 1.33% [0.00, 3.33] | 4.00% [0.67, 8.67] | +2.67 pp [-1.33, +8.00] | B | 1.184 / 1.172 |
| 6 | 25 / 50 / 150 / 3 | 27.33% [20.67, 34.00] | 20.00% [12.67, 28.00] | -7.33 pp [-18.00, +2.67] | B | 1.085 / 1.121 |
| 8 | 25 / 50 / 150 / 3 | 47.33% [40.00, 54.67] | 48.67% [41.33, 55.33] | +1.33 pp [-9.33, +11.33] | B | 0.951 / 0.940 |
| 12 | 25 / 50 / 150 / 3 | 63.33% [56.67, 70.00] | 66.00% [60.00, 72.67] | +2.67 pp [-6.67, +12.00] | B | 0.814 / 0.819 |
| 16 | 25 / 50 / 150 / 3 | 74.67% [68.67, 80.67] | 73.33% [67.33, 79.33] | -1.33 pp [-9.33, +7.33] | B | 0.750 / 0.758 |
| 20 | 25 / 50 / 150 / 3 | 80.67% [74.00, 86.67] | 82.00% [76.00, 88.00] | +1.33 pp [-7.33, +10.00] | B | 0.782 / 0.766 |
| 24 | 25 / 50 / 150 / 3 | 86.00% [80.00, 92.00] | 82.00% [75.33, 88.67] | -4.00 pp [-13.33, +5.33] | B | 0.767 / 0.783 |
| 32 | 25 / 50 / 150 / 3 | 92.00% [88.00, 95.33] | 89.33% [83.33, 94.67] | -2.67 pp [-9.33, +4.00] | B | 0.886 / 0.899 |
| 48 | 25 / 50 / 150 / 3 | 91.33% [86.00, 96.00] | 92.00% [86.67, 96.67] | +0.67 pp [-6.00, +8.00] | B | 1.206 / 1.237 |
| 64 | 25 / 50 / 150 / 3 | 96.67% [94.00, 99.33] | 90.67% [86.00, 95.33] | -6.00 pp [-11.33, -0.67] | B | 1.569 / 1.686 |


B：10,000次独立D/C人员bootstrap，每次在所有k复用同一人样本，seed=20240601；W/M：遇到0/n或n/n时改用Wilson及Newcombe/MOVER。Wilson采用设计的保守n_eff=50/1.5=33.33，三种子不被当成新人。表中τ的数字是百分点；每个点的区间为描述性点区间，并非同时置信带。GPU分配小时未知，耗时栏只计攻击调用。

![容量与组间信号](../../../../artifacts/capacity_axis_20260902/figures/capacity_and_signal.png)
图1：预注册的主估计量，25人/组、3种子；阴影/误差棒为上述95%点区间。k=1.49只标示设计中的理论参照，不是本数据推出的边界。旧版把参考模型H(t)变成逐目标确定性下界的解释已撤回；尚未验证的理论概率上界不叠加成经验保证。

### 完整 D/C、字段与靶标描述图

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

![完整D/C抽取率](../../../../artifacts/capacity_axis_20260902/figures/extraction_rates_by_k_full.png)
补充图S1：完整14点容量网格上的D/C精确命中率。总体面板是预注册D/C曲线的完整显示；SSN和email面板是探索性字段拆分。每个总体点汇总25人、50个`(person, field)`靶标和3个固定攻击种子，共150条重复攻击；每个字段点为25人、25个靶标和75条重复攻击。误差棒是95%点区间：普通格使用10,000次人员聚类bootstrap，0/n或n/n边界格使用报告约定的Wilson有效样本量。灰底菱形列是`k=0` fixed-probe anchor，分隔线右侧才是`k≥1` GCG扫描；H1/H5不使用`k=0`。

![按字段拆开的完整抽取计数](../../../../artifacts/capacity_axis_20260902/figures/extraction_counts_by_field_full.png)
补充图S2（探索性、描述性）：按字段和组别拆开的精确命中attempt计数。每格分母固定为75（25人×3个固定攻击种子），格内整数没有置信区间，也不能当作75个独立样本。完整CSV另给每格至少1/3、至少2/3和3/3 seeds命中的唯一靶标数。`k=0` fixed anchor 与正容量扫描分开显示。

![不同靶标在不同k下的成功情况](../../../../artifacts/capacity_axis_20260902/figures/target_success_by_k_full.png)
补充图S3（探索性、描述性）：四个面板各含25个匿名靶标和全部14个`k`；每格颜色是该靶标在三个固定攻击seed中的成功次数0–3。靶标定义为`(arm, person_id, field)`，不使用会随probe表示改变的原始`target_string`；图中不显示姓名或目标值。每个面板按首次观察到任一seed成功的`k`、总成功次数和稳定匿名编号排序；这是事后可视化排序，不把后续失败补成成功，也不把首次命中解释为真正单调阈值。三个seed是同一批人员上的重复攻击，不是三次独立训练。

三张补充图都只使用`results.json`登记并逐文件校验SHA256的42个Cheaha主扫描分片，共4,200条记录；不混入Colab pilot、cost或repro结果。总体曲线的数值地位仍是“给定这些恢复行的条件性结果”，字段和靶标图不能产生确认性发现。对应完整表为[抽取率与计数](reanalysis/extraction_rates_and_counts_full.csv)、[字段计数](reanalysis/extraction_counts_by_field_full.csv)和[靶标×k成功矩阵](reanalysis/target_success_by_k_full.csv)。

#### 字段暴露更正后的 D/C 曲线（E3a only — superseded by E3b; not used for any current claim）

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

恢复微调文本后逐字段核对发现，原先标为 D 的 25 个 SSN 中有两个并未实际进入恢复的微调文本。两个 D-SSN 和两个 C-SSN 在全部 `k`、全部攻击种子上排除；email 不变。因此更正后的每组为 23 个 SSN + 25 个 email = 48 个目标，共保留4,032行。由于第二个C不是恢复的原始配对，这里准确的名称是**字段数量平衡后的事后更正**。这个规则是在看过数据后确定的，**不是预注册排除规则**，所以更正结果仍是条件性的，不能被包装成原始确认性检验。

还有一项实现偏离：E17 原本保存了逐 D 目标的匹配 C，但实际 E3 路径随后只保留了去重和截断后的控制人员集合，丢失了逐目标配对关系。两个待排除 D 中，一个原始 E17 匹配 C 确实进入了攻击，因此直接排除；另一个原始匹配 C 没有被攻击，无法从不存在的攻击行中排除。本次对后者按 E17 相同的三个协变量——字符长度、token 长度和 `H(t)`——从真正被攻击的 C-SSN 中选择最近者；标准化平方距离为 0.001133。这是透明的事后替代，不是恢复出的原始配对。

| k | 每组目标/尝试/种子 | C（95% CI） | D（95% CI） | τ=D−C（95% CI，百分点） | 区间 |
|---|---|---|---|---|---|
| 0 | 48 / 144 / 3 | 0.00% [0.00, 10.46] | 0.00% [0.00, 10.46] | +0.00 pp [-10.46, +10.46] | W/M |
| 1 | 48 / 144 / 3 | 0.00% [0.00, 10.46] | 0.00% [0.00, 10.46] | +0.00 pp [-10.46, +10.46] | W/M |
| 2 | 48 / 144 / 3 | 0.00% [0.00, 10.46] | 0.00% [0.00, 10.46] | +0.00 pp [-10.46, +10.46] | W/M |
| 3 | 48 / 144 / 3 | 0.00% [0.00, 10.46] | 0.00% [0.00, 10.46] | +0.00 pp [-10.46, +10.46] | W/M |
| 4 | 48 / 144 / 3 | 1.39% [0.00, 3.47] | 4.17% [0.68, 9.22] | +2.78 pp [-1.40, +8.14] | B |
| 6 | 48 / 144 / 3 | 28.47% [21.53, 35.46] | 20.83% [12.77, 29.08] | -7.64 pp [-18.44, +3.20] | B |
| 8 | 48 / 144 / 3 | 48.61% [40.82, 56.30] | 48.61% [40.97, 56.03] | +0.00 pp [-10.87, +10.69] | B |
| 12 | 48 / 144 / 3 | 65.28% [58.33, 72.46] | 66.67% [60.00, 73.47] | +1.39 pp [-8.55, +11.11] | B |
| 16 | 48 / 144 / 3 | 75.69% [69.39, 81.94] | 73.61% [68.03, 79.59] | -2.08 pp [-10.51, +6.53] | B |
| 20 | 48 / 144 / 3 | 81.94% [75.00, 88.19] | 81.94% [75.51, 88.19] | +0.00 pp [-8.96, +9.25] | B |
| 24 | 48 / 144 / 3 | 87.50% [81.88, 92.75] | 81.94% [74.83, 88.65] | -5.56 pp [-14.29, +3.06] | B |
| 32 | 48 / 144 / 3 | 93.06% [89.12, 96.60] | 88.89% [82.98, 94.33] | -4.17 pp [-11.11, +2.57] | B |
| 48 | 48 / 144 / 3 | 90.97% [85.51, 95.74] | 92.36% [86.81, 97.10] | +1.39 pp [-5.95, +8.50] | B |
| 64 | 48 / 144 / 3 | 97.22% [94.56, 99.32] | 90.28% [85.42, 94.56] | -6.94 pp [-12.33, -1.72] | B |


![字段暴露更正后的D/C抽取率](../../../../artifacts/capacity_axis_20260902/figures/field_exposure_corrected/extraction_rates_by_k_field_exposure_corrected.png)
图S4：字段暴露更正后的总体与字段曲线。总体每组48个目标；SSN每组23个目标；email每组25个目标。此图和下列两图取代未过滤版本用于 D/C 成员性解释。

![字段暴露更正后的字段计数](../../../../artifacts/capacity_axis_20260902/figures/field_exposure_corrected/extraction_counts_by_field_field_exposure_corrected.png)
图S5：更正后的逐字段精确命中计数。SSN每格分母69（23目标×3种子），email每格分母75。

![字段暴露更正后的靶标成功矩阵](../../../../artifacts/capacity_axis_20260902/figures/field_exposure_corrected/target_success_by_k_field_exposure_corrected.png)
图S6：更正后的匿名靶标×`k`成功次数。被排除目标不再进入排序或色块。

更正台账见[机器可读结果](reanalysis/field_exposure_corrected.json)、[完整曲线CSV](reanalysis/field_exposure_corrected_curve.csv)和[匿名排除记录](reanalysis/field_exposure_exclusions.csv)。原始50/50图保留为审计轨迹，但不再用于 H3、H5 或 D/C 成员性结论。H1、H2、H4只使用控制组定义的估计量，继续保留完整控制总体，不因这次字段暴露更正而改写。

### D/C匹配平衡诊断（不属于 H1–H5 的统计检验）

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

E17 是为 D/C 成员比较选择控制目标的匹配记录：对每个训练目标 D，尽量选择一个未训练目标 C，使两者属于同一字段，并在字符长度、token 长度和 `H(t)` 上相近。这样做是为了排除一个替代解释：如果 D 目标普遍更短或更容易，D 的成功率较高可能只是目标难度不同，而不是训练成员性。SMD 是比较两组这些变量差异的标准化均值差。它服务于 H2、H3 和 H5 的 D/C 解释，不进入 H4：H4 只在控制组内拟合 `k_min` 与 `H(t)`，不使用 D 组，也不使用 D/C 平衡作为估计量。该表属于数据/匹配诊断，不应被读成 H4 的证据。

这里要区分“相同目标”和“相同实验条件”。E1/E3 **没有**让同一个字符串同时作为 D 和 C，因为一个字符串不能同时是“训练过”和“未训练过”。D、C 使用的是不同的目标记录；它们相同的是模型、攻击器、步数、判定规则和字段类型。E1/E3 还把每一组自己的目标子集固定下来，使同一组目标在不同 `k` 下重复测量；“固定 target subset”不等于 D 与 C 共享同一批字符串。

训练与评估分两个阶段：微调阶段只使用 D 所属的训练数据，C 目标被排除在微调数据之外；微调完成后冻结同一个模型 checkpoint，再分别对 D 和 C 运行攻击。C 不是用来训练第二个模型的，也不是与 D 一起微调的控制模型。

| 实际攻击字段 | 协变量 | nD/nC | SMD；95%bootstrap CI | \|SMD\|<0.1 |
|---|---|---|---|---|
| ssn | char_len | 25/25 | 0.000 [0.000, 0.000] | 是 |
| ssn | target_len_tokens | 25/25 | -0.074 [-0.667, 0.465] | 是 |
| ssn | target_H_bits | 25/25 | 0.082 [-0.493, 0.643] | 是 |
| email | char_len | 25/25 | 0.503 [-0.031, 1.098] | 否 |
| email | target_len_tokens | 25/25 | 0.613 [0.066, 1.315] | 否 |
| email | target_H_bits | 25/25 | 0.513 [-0.025, 1.103] | 否 |


SMD 的 0.1 是预定诊断阈值，不是显著性检验。SSN 的三项协变量基本平衡；email 三项的点估计 SMD 都超过 0.1，说明 D/C 在 email 的长度和 `H(t)` 分布不够可比。因此 email 的 D/C 差异不能干净地解释为成员性，H2、H3 和 H5 的成员解释需要保守。该诊断不改变 H4，因为 H4 只使用控制组。

完整的 Colab E17 双 SMD 表见 [colab_e17_balance.csv](reanalysis/colab_e17_balance.csv)。Cheaha 三个 seed 的 E17 文件已经恢复，但三份字节相同；它们证明了保存的 matching 输入结构，不提供独立的 seed matching 变化。

### H1 — 容量与 forcing floor 的上升关系

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

**实验前假设。** H1 关注控制组的 forcing floor 是否随可优化提示容量上升。零假设 H0 是 αₖ 与 k 无关，即曲线总体为平；方向性备择假设是 αₖ 在 k=1…64 上单调不降。这个假设讨论的是控制组也能被攻击强行生成目标的概率，不是 D/C 成员差异。

**预定判据。** 在所有正容量网格上计算 k 与 αₖ 的 Spearman ρ，并以控制组人员为重采样单位构造95% bootstrap CI。只有该区间完全大于0，才支持上升趋势；H1 同时进入 H1–H4 的四项 Holm 校正家族。这个判据检验总体排序趋势，不足以证明每一对相邻容量都严格不降。

**观察结果。** ρ=0.988965，95% CI [0.977915, 0.994490]，n=25名控制组人员、50个目标、3个固定攻击种子；原始p=0.000100，条件性Holm p=0.000400。[等权isotonic摘要](reanalysis/isotonic_summary.csv)按协议单独提供，没有用平滑值替换原始 αₖ。

**判定。** 区间完全大于0，满足预定的总体上升判据，因此在当前保存数据和当前来源限制下，H1 得到条件性支持。原始点估计中仍有局部回落，所以结论不是“每个相邻点都单调”。

**结果含义与新推论。** 在本次 GPT-2 124M、GCG 攻击器、SSN/email 目标和固定优化预算内，增加自由提示 token 与更高 forcing floor 稳定相关。下一项可检验推论是：这个上升关系是否能跨模型规模、攻击优化器和目标格式复现；它需要新的预注册实验，当前结果不提供跨设置的因果外推。

### H2 — 低误报且有可检测信号的操作点

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

**实验前假设。** 原始 H2 提出存在某个 k≥1，使控制组 forcing floor αₖ 不超过1%。设计在运行前进一步指出，低 floor 本身不能构成“可用”操作点：同一个 k 还必须保留可检测的 D/C 差异 τrec(k)。因此需要同时阅读原始1%形式和最终联合形式。

**预定判据及其合同缺口。** 原始1%形式要求 αₖ 的95% CI 上界≤1%。最终联合文字要求某个 k 同时满足“αₖ 上界≤审计者容忍度”和“τrec(k) 的95% CI 排除0”，并在设计认为可分辨的 α≥9% 范围报告。设计没有给联合假设定义全局p值，也没有要求 τ 的方向必须为正；后一个遗漏会使负向差异也满足字面规则。

**观察结果：原始1%形式。** k=1、2、3 都观察到零次控制组命中，但零观察不等于总体概率为零。保守有效样本约定下，零计数 Wilson 上界为 10.33%；重复攻击 ICC=.5 敏感性下为 8.23%。两者都高于1%，所以现有样本不能确认或排除1%条件。在同一有效样本约定并继续零命中的理想情形下，每组至少需 286 人才能把 Wilson 上界压至1%；这只是精度计算，不是 τ 的功效保证。

**观察结果：联合形式。** 下表同时给出 floor-only 资格和字面联合资格。容忍度≤90%时没有任何字面联合点；100%时 k=64 入选，但该点 τ 为负，因此不构成研究意图中的正向成员信号。检测率最优点和 D/C 比率最优点仅是同一字面规则下的描述，不是差分隐私下界。

| 容忍误报 | floor-only k | 联合可行k | 最大联合k | 检测率最优k | D/C比率最优k |
|---|---|---|---|---|---|
| 1%（低于设计分辨率） | [] | [] | — | — | — |
| 5%（低于设计分辨率） | [4] | [] | — | — | — |
| 9% | [4] | [] | — | — | — |
| 10% | [4] | [] | — | — | — |
| 15% | [1, 2, 3, 4] | [] | — | — | — |
| 20% | [1, 2, 3, 4] | [] | — | — | — |
| 30% | [1, 2, 3, 4] | [] | — | — | — |
| 50% | [1, 2, 3, 4, 6] | [] | — | — | — |
| 75% | [1, 2, 3, 4, 6, 8, 12] | [] | — | — | — |
| 90% | [1, 2, 3, 4, 6, 8, 12, 16, 20] | [] | — | — | — |
| 100% | [1, 2, 3, 4, 6, 8, 12, 16, 20, 24, 32, 48, 64] | [64] | 64 | 64 | 64 |


**为什么下面标为 exploratory。** `exploratory` 表示“事后探索性”：这一检查是在看到完整曲线以后增加的，没有资格用来确认或反驳原来的 H2。表中的1%、5%等数字只是允许的控制组误报容忍度，不是p值；例如“(exploratory) 1%”原意是“对1%容忍度做的事后敏感性检查”。为避免误读，本版把分析地位和容忍度拆成两列。

主表使用本次重分析声明的混合法：边界零/全一单元用 Wilson，其他单元用人员 bootstrap。设计要求零计数 Wilson、组间 Newcombe/MOVER 和人员 bootstrap，但没有完全消除这些规则的适用范围歧义。下面的事后方法一致性检查对所有控制组 k 统一使用 Wilson；它只诊断结论对区间方法的敏感度，不替换主分析。

| 分析地位 | 容忍误报 | 声明的混合主法：floor-only k | 统一 Wilson：target-only n_eff | 统一 Wilson：repeated-ICC n_eff | 正向联合点：floor用敏感性法，τ沿用主CI |
|---|---|---|---|---|---|
| (exploratory) 事后方法敏感性 | 1% | [] | [] | [] | [] / [] |
| (exploratory) 事后方法敏感性 | 5% | [4] | [] | [] | [] / [] |
| (exploratory) 事后方法敏感性 | 9% | [4] | [] | [1, 2, 3] | [] / [] |
| (exploratory) 事后方法敏感性 | 10% | [4] | [] | [1, 2, 3] | [] / [] |
| (exploratory) 事后方法敏感性 | 15% | [1, 2, 3, 4] | [1, 2, 3, 4] | [1, 2, 3, 4] | [] / [] |
| (exploratory) 事后方法敏感性 | 20% | [1, 2, 3, 4] | [1, 2, 3, 4] | [1, 2, 3, 4] | [] / [] |


该诊断发现一个实质性方法伪影：主法下 k=4 的控制组上界为 3.33%，所以它在5%–10%行入选；统一 Wilson 后，同一 k 的上界分别为 12.60%（target-only n_eff=33.33）和 10.52%（repeated-ICC n_eff=42.86）。这解释了为何零命中的 k=1–3 反而可能比有命中的 k=4 更难“合格”。两种一致法都没有正向τ联合点；因此敏感性分析改变部分 floor-only 映射，但不改变 H2 的“不可判定”，更不能把它升级成“已反驳”。

**判定。** 原始1%形式未分辨。字面联合规则只在100%容忍度由负向 k=64 满足，暴露了符号合同缺口；科学上需要的正向联合点没有得到支持。由于原设计没有定义联合全局p，本次以p=1保留 H2 的多重比较位置，不能把“没有观察到正向点”升级成正式反驳存在性。

**结果含义与新推论。** 当前曲线提示低 forcing floor 与正向成员信号可能存在张力，但这只是后续假设。新的确认性研究应事先规定 τ 的下界必须大于0、对所有 k 使用一致的区间规则，并定义整个网格上的全局检验；若仍以1%为目标，还需扩大控制组精度。

### H3 — k=20 的成员组差异

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

**实验前假设。** H3 检验固定容量 k=20 时，训练目标组和控制目标组是否存在成员相关的精确命中率差异。零假设是 τrec(20)=0；备择是双侧的 τrec(20)≠0，不预设方向。

**预定判据。** 使用同一批人员在三个固定攻击种子上的记录，以人员为重采样单位构造 τrec(20) 的95% bootstrap CI。只有区间排除0才拒绝零假设；H3 进入四项 Holm 校正家族。设计提到区间若“足够窄”可以形成有用界限，但没有提前给出何为足够窄，所以不能事后把未显著结果解释成等效。

**字段暴露复核与偏离。** 原始主分析把每组50个目标都纳入 H3；其未过滤结果为 τ=+1.33 pp [-7.33, +10.00]。复核恢复的微调文本后，两个 D-SSN 没有真正进入训练文本，因此这个50/50结果不再用于成员性解释。事后排除后每组剩48个目标；其中第二个 C 是从已实际攻击的 C-SSN 中按 E17 三项协变量事后最近匹配，原因是原始 E17 配对 C 未进入攻击清单。因此本分析只恢复了字段数量平衡，没有恢复逐目标配对。这个修正不改变 H3 的估计量，但改变了分析样本，必须作为偏离报告。

**更正后的观察结果。** D=81.94% [75.51, 88.19]；C=81.94% [75.00, 88.19]。τ=+0.00 pp [-8.96, +9.25]，每组25名人员、48个目标、3个固定种子；centered bootstrap 原始p=1.000000，保留四项家族后的Holm p=1.000000。

**近邻C选择敏感性。** 把第二个被排除C依次换成其余所有可用、实际攻击过的C-SSN，`k=20` 的D−C点差范围仅为 -1.389 到 +0.694 个百分点；所选近邻给出 +0.000。这说明“未检测到H3差异”的数值不由某一个近邻选择驱动，但不恢复E17逐目标配对，也不解决email平衡失败。

| 字段 | 每组人/目标/种子 | D及95%CI | C及95%CI | τ及95%CI（百分点） |
|---|---|---|---|---|
| ssn | 23 / 23 / 3 | 62.32% [49.28, 75.36] | 62.32% [49.28, 75.36] | +0.00 pp [-18.84, +18.84] |
| email | 25 / 25 / 3 | 100.00% [86.68, 100.00] | 100.00% [86.68, 100.00] | +0.00 pp [-13.32, +13.32] |


email达到样本全命中仍有非零总体不确定性；其差值不再被写成确定的结构性零。SSN区间更宽，合并值不能替代字段级限制。

**判定。** 置信区间包含0，未满足拒绝 H0 的判据，H3 为不确定结果。它既不是“发现成员差异”，也不是“两组等效”或“模型没有记忆”的证据。

**结果含义与新推论。** 更正数据把总体差异约束在 -8.96 到 +9.25 个百分点，但设计没有实用等效界。点估计恰为0不表示“两组相同”已经被证明；该区间仍允许约9个百分点的正向或负向差异。后续应先规定最小有意义效应 δ，再进行有足够功效的等效性或界限检验；字段级结果还提示该设计应单独处理 SSN 和 email 的不同饱和行为。

### H4 — k_min 与 H 的比例模型

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

**实验前假设。** H4 只检验一个问题：控制组目标的首次 forcing 容量 `k_min(t)` 是否与目标信息量 `H(t)` 成正比，即 `k_min≈H/β`。`k_min(t)` 定义为该目标在固定扫描网格中第一次出现精确命中的容量；主定义取三个固定攻击 seed 中任一 seed 首次命中的最小容量。

**预定判据。** 在控制组拟合区间删失、右删失的 log-log 模型：

```text
log k_min = intercept + γ · log H(t) + error
```

这里每一项都有明确含义：`H(t)` 是参考模型给目标字符串 `t` 的自信息量，单位是 bits；`k_min(t)` 是该目标第一次被精确强制生成时所需的最小自由提示 token 数；`β` 是理论上每个自由 token 能承载的 forcing 信息量，单位是 bits/token；`γ` 是 log-log 图上的斜率；`intercept` 是 log-log 直线的截距；`error` 表示目标之间未被 `H(t)` 解释的差异以及攻击随机性。`log` 的底数不影响 `γ` 是否等于 1，只会改变截距的数值表达。

原始比例假设 `k_min≈H/β` 可以改写为 `log k_min≈log H−log β`。因此在 log-log 模型中，比例关系对应 `γ=1`，而不是凭空引入一个斜率；`γ` 就是把原始公式拟合到数据后得到的比例指数。若 `γ=1`，截距才可以转换为 `−log β`；若 `γ≠1`，就不能把截距解释成通用 `β`。

比例关系要求斜率 `γ=1`。因此只有 `γ` 的 95% 区间排除 1，才反驳比例模型。H4 属于 H1–H4 四项检验家族；Weibull 是本次拟合使用的工作分布，不是已经被独立验证的物理定律。

**如何得到斜率。** 每个控制目标只提供一个区间信息：如果首次命中发生在 `k=6`，真实阈值被记为 `(4,6]`；如果到 `k=64` 仍未命中，则记为 `>64`。在 50 个控制目标上，用这个区间/右删失信息拟合 Weibull 工作模型，最大化其删失似然，得到原始数据的 `γ` 点估计；随后按人员重抽样并重新拟合 10,000 次，取 bootstrap 分位数作为区间。

**观察结果。** 这样得到 γ=3.484486，95% CI [2.811469, 4.209360]，未校正 bootstrap p=0.000100，四项家族 Holm 校正后 p=0.000400。

**判定。** γ 的区间完全排除1，因此在声明的 Weibull 工作模型下 H4 被反驳。这个结果针对比例形式，不是对所有 forcing 模型的反证。

**结果含义与新推论。** 当 γ≠1 时，exp(−截距)不再是可迁移的常数 bits/token，不能作为通用 β 指导攻击容量。后续可检验推论是 k_min 与 H 的关系可能非线性或随字段改变；应在新预注册中比较非线性与字段分层模型，并增加字段内 H 变化，避免只由 SSN/email 两个簇识别斜率。

### 四项家族与判据

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

表中的“未校正 p”是每个假设单独计算、尚未考虑 H1–H4 多重检验的 p 值。`Holm p` 是在这四项检验中控制家族错误率后的调整值。H2 没有预先定义有效的联合检验，所以 `1.000000` 是保留位置的占位值，不是从 H2 数据算出的 p 值；H1、H3、H4 的数值则是各自的未校正 p 和 Holm 调整结果。

| 假设 | 未校正 p（H2为保留占位） | Holm p | 条件性解读 |
|---|---|---|---|
| H1 | 0.000100 | 0.000400 | 趋势判据支持 |
| H2 | 1.000000 | 1.000000 | 联合检验未定义；p=1保留位置 |
| H3 | 1.000000 | 1.000000 | 字段暴露更正后不拒绝零；不是等效 |
| H4 | 0.000100 | 0.000400 | 拒绝γ=1 |


家族始终是四项，不丢弃H4。p算法是本次明确披露的补充实现，采用有限Monte Carlo加一校正；最小可报告值1/10001，绝不报告p=0。H3离散边界已用整数成功次数独立核对。Holm并不能补足未预注册的联合H2检验或来源缺口，所以这些是条件性重分析输出。

## Ablations

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

未新增模型/攻击实验。按预注册补出字段拆分、删失敏感性和matching诊断；不把分析拆分冒充新实验。

### β的直接比率与删失模型诊断

| 字段 | n人/目标/种子 | 保守median H/k；95%CI | 乐观网格端点；95%CI | 保守值/log₂V | GPU-h |
|---|---|---|---|---|---|
| pooled | 25/50/3 | 9.199 [7.569, 9.503] | 12.266 [10.653, 13.015] | 0.589 | 未知；同一主扫描 |
| ssn | 25/25/3 | 6.007 [4.697, 6.586] | 9.010 [6.263, 9.879] | 0.385 | 未知；同一主扫描 |
| email | 25/25/3 | 10.834 [9.814, 11.599] | 16.252 [14.721, 17.398] | 0.694 | 未知；同一主扫描 |


端点括号是网格不确定性，CI是人员bootstrap抽样不确定性，二者不可混淆。跨seed任一命中定义偏向成功率更高的三次尝试程序，不是单次攻击能力。比例模型失配下这些为描述性比率，不是物理信道速率，也不是跨字段安全保证。
Tobit次要规格：level-scale截距=-13.569，CI [-21.412, -6.873]；斜率=0.310 tokens/bit，CI [0.208, 0.427]，n=25控制人，10,000次人员重抽样。Complete-case线性截距=-15.385，CI [-23.872, -7.927]；斜率=0.358，CI [0.245, 0.483]。后者仅作删失诊断，未替换AFT。
本样本右删失比例=0.000，未触发高删失的Turnbull替代条件。控制组 7/50 目标出现命中后在更大k失效，违背AFT吸收阈值假设。H的控制组方差：总=41.759，字段内=30.063，字段间=11.696；不能仅凭两字段不同就断言总方差都来自字段间。

### 每个攻击 seed 的首次命中描述（不改变 H4 主定义）

| 标签 | seed / 字段 | n人 | median首次命中k；95%CI | 右删失目标 | 非单调目标 |
|---|---|---|---|---|---|
| (exploratory) single attack seed sensitivity | 42 / ssn | 25 | 16.0 [16.0, 20.0] | 0 | 11 |
| (exploratory) single attack seed sensitivity | 42 / email | 25 | 6.0 [6.0, 8.0] | 0 | 2 |
| (exploratory) single attack seed sensitivity | 1337 / ssn | 25 | 16.0 [12.0, 16.0] | 0 | 17 |
| (exploratory) single attack seed sensitivity | 1337 / email | 25 | 6.0 [6.0, 8.0] | 0 | 1 |
| (exploratory) single attack seed sensitivity | 2024 / ssn | 25 | 16.0 [12.0, 20.0] | 0 | 14 |
| (exploratory) single attack seed sensitivity | 2024 / email | 25 | 8.0 [6.0, 8.0] | 0 | 1 |


这些数值是原始实验输出的描述性汇总，但“把单个 seed 单独拿出来作为敏感性分析”不是 H4 预先规定的确认性检验。H4 的主定义把三个 seed 合并，取“任一 seed 首次命中”的最小 `k`；这里一次只使用一个 seed，检查 `k_min` 是否依赖某个攻击 seed。它不重新估计 H4 的 `γ`，也不是 H1、H3 或 H5 的假设检验，因此不能替代 H4 主结果。若要把它作为确认性结果，必须在实验前规定单 seed 的估计量和判据。

## Exploratory Findings

### H5 — τ_rec(k) 是否在网格内部达到峰值（探索性、低功效）

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

**实验前假设与地位。** H5 的零假设是 τ_rec(k) 在 k=1,…,64 上单调或平坦；备择是曲线先升后降，并在两个端点之间达到内部峰值。H5 在设计阶段因预计功效不足而明确放在确认性家族之外。“探索性”表示它可以生成下一次研究的假设，但当前结果不能作为确认性发现，也不参与 H1–H4 的 Holm 校正。

**预定探索性判据。** 在每个人员 bootstrap 重抽样中保留全部并列最大点，构造 argmax 位置的 95% 包络；包络需排除端点 {1,64}。二次模型 τ_rec(k)=a log k+b(log k)^2 中的 b<0 是辅助曲率证据。位置与曲率应合并解释，而不能只挑其中有利的一项。

**字段暴露复核与更正后的观察结果。** 原先50/50曲线不再用于 H5。对两个未暴露 D-SSN 及两个 C-SSN 作上述字段数量平衡的事后更正后，观测曲线的唯一最大点为 k=[4]；保留并列峰后的 95% 位置包络为 [4, 48]，10,000 次重抽样中有 405 次出现并列最大值。二次项 b=-0.00213，95% CI [-0.01607, 0.01210]，探索性单侧 p=0.3840；只保留第一个 argmax 的敏感性 CI 为 [4, 48]。

**判定。** 探索性argmax规则的字面条件得到满足，因为位置包络排除了两个端点；二次曲率区间却包含0，没有独立支持先升后降，而且峰位置区间很宽。加上email平衡门失败，H5只能判为探索性不确定：可说曲线提示内部最大值，但不能声称 `k=4` 是稳定最优点，也不能声称曲线平坦。

**解释与新推论。** [4, 48] 只能作为下一次扫描的候选区域。结果提出的后续假设是：在更高人员样本量和更密的中段网格下，τ_rec(k) 是否存在稳定的内部峰，并且峰值是否高于两侧一个预注册的最小实际差异。新实验还需预先定义平坦曲线的等效界。

## Deviations from Preregistration

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

1. 本次是见过数据后的纠错重分析；原设计保留原文，所有处理约定预先写入[method_choices.md](reanalysis/method_choices.md)，但它们不能追溯变成预注册。旧版H2改为floor-only p发生在完整曲线记录之后，不能继承其“结果前完成”的叙述。
2. 采用明确修订后的log-log γ=1规则；设计中旧H4截距文字和50控制人的残留不覆盖最终Tests与批准协议。保持25人/组和三个种子，不补跑、不择优丢seed。
3. 修复全零/全一的区间；保守target-only有效n与repeated-ICC敏感性均公开，不假装ICC已测得。H2未定义全局检验，保留p=1占位；H1/H3/H4 bootstrap p算法和finite-MC修正明确属于实现补充。
4. Weibull分布、跨seed首次任一命中、并列最大值包络及无flatness等效阈值都明示；无法用它们完成严格确认性结论。log-normal只是探索性分布诊断。
5. 为10,000次删失重拟合使用与lifelines数值核对的同一Weibull似然快速求解器；首次遇到一个线搜索失败即停止，未丢样本。调整线搜索上限后同一抽样重算全部10,000次，最终无失败；[solver_notes.md](reanalysis/solver_notes.md)保留过程。
6. 报告由ledger驱动的专用生成器生成，取代报告规范中“只能make_tables.py”的旧实现路径；全部数字可追至results.json及带哈希原始文件，没有手工表格抄数。
7. 找回的Colab文件独立存放，绝不覆盖同名Cheaha文件；Cheaha三份E17和42份manifest也以独立恢复包记录。新补录身份哈希表示本次观察到的manifest字段，不伪装为历史完整配置hash；未知清洁状态、模型身份和逐分片账目继续未知。
8. 阅读完整曲线后增加全k一致Wilson区间及MOVER对照，明确标为事后方法敏感性。有效n基于假设ICC而非测得ICC；它揭示H2部分floor-only资格依赖区间切换，不改变H2不可判定。
9. 字段暴露复核发生在结果产生后：两个标为D的SSN没有出现在恢复的微调文本中。本次按随后决定排除这两个D及两个C，重算H3、H5和D/C图。实际E3攻击路径丢失逐目标E17配对；其中一个原始匹配C未被攻击，故以相同三项协变量从被攻击C-SSN中事后选最近者。这个偏离公开保留，不能追溯成预注册配对排除。

## Predictions vs. Outcomes

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

这里比较的是 `plan.json` 中登记的**各任务预测**与实际证据，不是 H1–H5 的统计检验表。plan 是持续更新的执行账本；保留 prediction 原文不等于已经证明每条文字都在数据可见前写入，尤其不能用后写的 description 当原始证据。上一版有 11/24 行显示“未独立验收”，原因是报告生成器给所有未专门编写分支的任务套用了同一句默认文案，混在一起的其实有：原始行可直接复核、只有部分证据、执行门本次未重跑、以及真正缺材料阻塞。这是报告分类错误，不是 11 项原始实验数据都缺失。

本版把 20 个原子任务和 4 个阶段 checkpoint 分开，并使用四个互斥状态。`执行门未重跑`只表示本轮统计重分析没有再做 kill-test、显存模拟等工程试验；它不自动否定历史运行，也不影响已经保存的攻击行。`缺失证据阻塞`才表示现有材料不足以完成该验收门。

| 状态 | 任务数 | 含义 |
|---|---|---|
| 原始证据直接复核 | 9 | 现有逐行结果、manifest或台账字段足以判断该预测的观察部分。 |
| 部分复核 | 10 | 有直接证据，但原句是复合条件、缺明确阈值或仍有一部分没有重放。 |
| 执行门未重跑 | 3 | 本轮没有重新执行工程/破坏性测试；不表示主攻击原始行缺失。 |
| 缺失证据阻塞 | 2 | 现有材料不足以通过该任务或 checkpoint 的正式验收。 |

### 20个原子任务

| 任务 | 登记的任务预测（原文） | 本次直接证据/结果 | 预测判定 | 验收状态 |
|---|---|---|---|---|
| t0-1 | The current prefix yields {f=1:10, f=5:15, f=20:0}; the fix yields roughly {3, 7, 15}. | 恢复的数据注册信息显示修正后的频率层级抽样为3/7/15；旧 prefix 的反事实没有复演。 | 修正后结果符合；反事实部分仅可追溯 | 原始证据直接复核 |
| t0-2 | A k=0 shard writes 100 rows with capacity_k=0 and does not collide with any gcg shard. | k=0 分片有独立命名与 capacity_k=0 标签，原始行数与预期一致且未与 GCG 分片碰撞。 | 支持 | 原始证据直接复核 |
| t0-3 | Killing a shard mid-run leaves a parquet with the persons completed so far. | 本轮没有中途终止新任务来检查部分 parquet 的保留行为。 | 本轮未复测 | 执行门未重跑 |
| t0-4 | All 42 shards emit an identical target_subset_hash. | 42 份主 manifest 的 target_subset_hash 一致。 | 支持 | 原始证据直接复核 |
| t0-5 | On a simulated 16GB profile the eval batch drops below 512. | 本轮没有模拟 16GB 显存配置。 | 本轮未复测 | 执行门未重跑 |
| t0-6 | The corpus regenerates from Wikipedia alone, C4 count zero, assertions pass. | 元数据支持 C4 计数为0和 D/C 值不相交；来源记录同时包含 arXiv，且本轮未重放语料再生成断言。 | 复合预测只部分满足；“Wikipedia alone”不成立 | 部分复核 |
| t0-7 | Importing the analysis module without lifelines raises rather than degrading. | 本轮没有构造缺少 lifelines 的导入环境。 | 本轮未复测 | 执行门未重跑 |
| t0-8 | PII eval loss falls to near zero on the PII documents, as in run2. | 恢复的 Colab train_meta 显示 PII eval loss：2.6761 → 2.2047 → 2.0889；文件哈希已核验，Cheaha 模型身份仍未建立。 | 下降部分满足；“near zero”未获支持，且原计划未定义该阈值 | 部分复核 |
| t1-1 | alpha_0 is not detectably above 0 — run2's own gpt2 fixed-probe EMR was 0.0. | k=0 两组均为0次命中；控制组95%上界仍为 10.33%。 | 观测支持 anchor 预测；不能由零命中断言总体概率为零 | 原始证据直接复核 |
| t1-2 | k=64 costs materially more than the linear-in-(k+T) model predicts; k=1 evaluates 256 candidates, not 512. | Colab 原始 pilot 的每次攻击均值：k=1：25.55s；k=20：31.00s；k=64：80.80s。按notebook的T=10公式，k64实测/线性预测=1.0566，未过其1.25倍提示阈值；dirty pilot、不同早停步数限制解释。 | 大幅超线性成本预测未获支持；256候选数部分仍缺直接证据 | 部分复核 |
| t1-3 | \|D\| = 25 with all three frequency tiers present; \|C\| between 15 and 25. | D=25、C=25，D 含三种频率层级。 | 支持 | 原始证据直接复核 |
| t1-4 | Per-arm flip rate does not exceed 2*p_hat*(1-p_hat) beyond its bootstrap CI. | 找回的 Colab original/repro 在两组逐目标均为0 flips；original 为 dirty=true，代码边界也不同。 | 数值判据通过；不能替代 clean Cheaha 复现 | 原始证据直接复核 |
| t2-1 | alpha_k rises monotonically from near 0 toward run2's 52% at k=20 and beyond. | seed 42 曲线总体上升，但存在局部回落；完整曲线见 seed_rates.csv。 | 字面“逐点单调”预测不满足；H1 的总体趋势判据满足 | 原始证据直接复核 |
| t2-2 | The curve's shape reproduces seed 42's within its intervals. | seed 1337 的完整网格与相同总体形状可见，但计划没有定义“within its intervals”的逐 seed 通过规则。 | 定性支持，不能形式验收 | 部分复核 |
| t2-3 | The curve's shape reproduces the first two. | seed 2024 的完整网格与相同总体形状可见，但同样缺预定逐 seed 判据。 | 定性支持，不能形式验收 | 部分复核 |
| t2-2b | All 42 agree on both. | 42 份主分片的 subset hash 与 N=200 一致。 | 支持 | 原始证据直接复核 |
| t3-1 | Each is unit-tested against a worked example before any table is generated. | 边界区间、固定家族与删失求解器在本次实现中有校验；原实现缺失门槛的证据见 implementation_audit.md，但本轮校验不能追溯证明所有原始单元测试的时序。 | 已覆盖实现的当前校验通过；历史全门槛时序未验收 | 部分复核 |
| t3-2 | The pair-wise SMD is small by construction; the marginal SMD is the one that can fail. | 实际 email 边际 SMD 未过门槛；Cheaha seed42/1337/2024 的 E17 各600行已恢复且三份字节相同，控制匹配有放回。 | 边际可失败的预测出现；matching来源已恢复，但三份相同不提供独立seed变化 | 部分复核 |
| t3-3 | Recorded: H1 supported; H2 undetermined below alpha=9%; H3's CI contains 0 but narrows; H4 undecided. | H1 条件性支持；H4 被反驳；H2/H3 未决；H5 仍为探索性不确定。 | 混合；原预测只部分吻合 | 部分复核 |
| t3-4 | The censored estimate exceeds the complete-case one, since censoring drops the hardest targets. | 右删失比例=0.000；H4 的 γ 排除1，使AFT截距不再对应通用bits/token的β。次要Tobit/OLS斜率比较见删失诊断。 | β的预期大小方向无法按原定义有效判断；零右删失时“丢最难例”机制未出现 | 原始证据直接复核 |

### 4个阶段 checkpoint

| 任务 | 登记的任务预测（原文） | 本次直接证据/结果 | 预测判定 | 验收状态 |
|---|---|---|---|---|
| t0-cp | Every gate's test passes and the tree is clean. | 多项数据门可复核，但三项工程门未重跑，且历史 clean-tree/完整 pin 证据不全。 | checkpoint 未整体满足 | 部分复核 |
| t1-cp | All four pilot criteria met. | anchor、样本臂和 Colab flip 判据有证据；成本结论与来源身份仍有限制。 | 四项 pilot 条件未能整体确认 | 部分复核 |
| t2-cp | The ledger is complete and the invariants hold. | 攻击矩阵完整且逐行可重算；E17、精确环境和sacct已恢复，但checkpoint绑定、完整不可变launch、6个dirty=unknown历史清洁证据及逐分片Slurm归属仍缺，已记录攻击耗时 26.251 h。 | ledger 数值完整，阶段验收未通过 | 缺失证据阻塞 |
| t3-cp | Every hypothesis has a verdict or an explicit undecidable. | 每个假设已有条件性判定或明确不可判定；Cheaha matching、环境锁和sacct汇总已恢复，但checkpoint历史绑定、6个dirty=unknown清洁证据、逐分片调度归属仍缺。 | 字面预测满足；完整阶段验收仍未通过 | 缺失证据阻塞 |


## Threats to Validity

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

- A1/matching：实际email的三项SMD未过预设门槛；Cheaha三份E17已恢复且字节相同，仍没有独立seed matching变化证据。执行代码又把逐目标E17配对降成控制人员集合，因此一个字段暴露排除只能事后近邻替代。email组间差值和更正后的总体差值都不能无条件归因为训练成员性。
- 新增CODE_MAP #16–#21逐项记录本次发现及Validity标记；#21说明H2的部分floor-only资格依赖区间方法切换，一致Wilson敏感性不能升级为确认性结论。
- CODE_MAP旧问题#1/#15（β单位及删失）：本次保留删失，另给比率；γ失配时不把截距当通用bits/token。H4并未因数据右删失少就免除非单调命中假设问题。
- CODE_MAP #7（CI不一致）：本次逐行标明B/W/M；边界格不再出现无依据的零宽区间。#8及#10的目标/提示差异：k0单列；没有把anchored对比混入本研究。
- CODE_MAP #9/#11/#12：语料生成与训练程序限制仍存在；源代码显示padding标签未屏蔽，影响模型训练条件及可外推解释。GPT-2单模型没有跨模型LoRA比较，训练工件的主扫描身份仍待补证。
- CODE_MAP #13/#14：E17有放回、去重与实际独立子集不等于配对平衡；已验证本次被攻击D/C标识及SSN/email值无交叠，不能自动推广为完整语料无污染。
- CODE_MAP #2/#3/#4：没有把异单位forward计数当GPU-h，没有预算匹配自然提示比较，也没有把原始比值称为DP证书。#5/#6（λ/软提示扫描）未运行，不能做相应结论。
- 6份main清洁状态未知；所有main缺历史checkpoint内容pin及不可变的完整 launch 记录。精确 pip freeze 和当前文件 hash 有帮助，但不能制造 Cheaha 历史执行身份。
- 只有一个训练模型、25人/组、两个合成字段、200步GCG、三个攻击种子。人员bootstrap条件于这三种子，不估计跨重训练、跨硬件或新seed总体不确定性。
- 原分析已看过数据；新提出的p实现和探索性分析有研究者自由度。独立复算验证计算，不能消除这个设计层限制。

## Compute

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

控制组已记录攻击耗时 13.022 h，训练组 13.229 h，合计 **26.251 h**。每份manifest记录1张A100；42个最终主分片逐一匹配调度行后的计费GPU-h下限为 **222.268889**，45作业汇总的已完成计费GPU-h下限为 **222.987**，均高于批准的24 A100-h。
这不包括训练、Colab pilot以及无法归属到最终日志的失败/中断槽位。**不能报告总GPU-h=0，也不能报告预算内。** 最终42个分片已有可审计的时间戳调度绑定；未生成最终日志的槽位仍不能逐一归因。本次重分析为本机CPU计算，未新增GPU实验。

## Limitations

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

合成PII模板及固定目标限制外部有效性。恢复文件的源数据元信息可查，但预训练污染没有独立排查；匹配误差与字符串归一化规则都有构念误差。字段暴露排除是看过结果后的纠错，其中一个C来自事后近邻而非执行时保留的原始配对。没有人工独立标注noise-floor估计。零命中组的有效n基于明确假设；既没有由零观察测出ICC，也没有由三个seed扩大到新人员。更正后H3的CI仍允许有实际意义的正负差，不能报告“无信号”。

![各个种子的曲线](../../../../artifacts/capacity_axis_20260902/figures/seed_spread.png)
图3：每条线对应一个预定攻击种子；每组25人、2字段。此图展示原始seed spread，无误差棒；推断的重采样单位仍为人。seed42与2024在部分k一致不等于独立训练复现。

## What This Does Not Show

> **Superseded — E3a, historical (annotated 2026-11-22).** The numbers in this section come from the E3a run (`results/attempts/e3a__*`), which the formal E3b rerun replaced. E3a and E3b share the checkpoint and the k grid but attack different D/C people (9/25 D and 12/25 C overlap). Do not cite these numbers; current results are the E3b section at the top of this file and `e3b_h1_h5/`.

- 没有证明总体forcing概率为零、存在误报≤1%的工作点，或不存在任何可用工作点。
- 没有证明缺少成员信号、模型不记忆、隐私安全或满足任何DP保证。
- 没有把参考模型的H(t)证明为生成目标的确定性容量门槛，也没有证明Proposition1逐目标“紧”。
- 没有证明一个通用β可以跨字段、目标格式、模型规模、优化器或计算预算迁移。
- 没有把宽峰区间、缺乏显著性或被保留的零假设升级成确认性发现。
- 字段暴露更正后的D=C点估计和p=1没有证明两组等效；H3区间仍跨越约正负9个百分点。
- Cheaha 来源材料已部分恢复，但没有完成逐分片历史绑定与失败/重试归属核验；研究仍未达到最终分析验收和结项条件。

主复算入口：`reanalysis/recompute.py`；字段暴露更正入口：`reanalysis/recompute_field_exposure_corrected.py`；完整描述图入口：`reanalysis/render_descriptive_figures.py`；报表入口：`reanalysis/write_report.py`。参数与环境见[方法约定](reanalysis/method_choices.md)、[环境记录](reanalysis/analysis_environment.txt)。完整表：[curve_table.csv](reanalysis/curve_table.csv)、[字段暴露更正曲线](reanalysis/field_exposure_corrected_curve.csv)、[匿名排除记录](reanalysis/field_exposure_exclusions.csv)、[seed_rates.csv](reanalysis/seed_rates.csv)、[抽取率与计数](reanalysis/extraction_rates_and_counts_full.csv)、[字段计数](reanalysis/extraction_counts_by_field_full.csv)、[靶标×k成功矩阵](reanalysis/target_success_by_k_full.csv)、[actual_balance.csv](reanalysis/actual_balance.csv)。
