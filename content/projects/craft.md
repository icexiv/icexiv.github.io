#import "notist/ssg": Page;
@!Page { title: "icexiv-craft-helper", template: "project" }

#import "../components/media.not" as media;

使用 Rust 与 egui 编写的 FF14 离线 AI 生产制作桌面助手，基于 MIT 协议开源。全程纯外置、只读运行，不注入游戏进程、不读写内存，也不做键鼠模拟。

- 纯外置、零注入、不读内存：仅只读解析本地 `.DAT` / `FFXIV.cfg` 配置并配合屏幕视觉识别，自动感知当前配方、工次、耐久、进展、品质、球色与 Buff
- 510 KiB 离线 RL 求解模型：采用 `ICXV` 格式（`abi_version = 1`，128 维特征、38 个制作技能），桌面端默认 `RL+PUCT` 4 线程 / 50ms 实时推荐（无权重时回退 4 线程 / 180ms 纯启发式搜索），原生覆盖常规、高难、收藏品、1.75x 肝武与 7.x 宇宙探索（含宇宙稳手）
- 游戏内轻浮层：贴合制作窗的紧凑横条 HUD 与迷你走势图、热键栏亮格提示下一步技能，以及本地制作历史与走势复盘
- 跨平台原生桌面端：提供 Windows、Linux 与 macOS（实验）构建，支持免游戏 `--sim` 离线调试模式

#media.screenshot[
![icexiv-craft-helper 实时制作主界面（浅色模式），展示左侧精简三区边栏、高难配方实时状态、AI 技能推荐与进展品质胜率走势](../assets/craft-live.webp)
]

### 本地制作复盘与深色主题

每次制作自动记录工次明细、球色变化与终局结果，支持按满品或炸炉筛选，并回放进展、品质、胜率、耐久与 CP 走势；客户端同时提供浅色与深色两套界面。

#media.spread[
![icexiv-craft-helper 本地制作历史复盘界面，展示多曲线走势回放与逐工次技能明细表](../assets/craft-history.webp)

![icexiv-craft-helper 实时制作主界面（深色模式），展示高难配方状态、AI 推荐技能与胜率走势](../assets/craft-live-dark.webp)
]

### 游戏内轻浮层

浮层默认关闭，按需开启后以点击穿透方式叠在游戏画面上方，自动贴合制作窗上方或下方显示紧凑横条 HUD 与迷你走势图，并在热键栏亮格标出推荐技能位置。

#media.screenshot[
![icexiv-craft-helper 游戏内轻浮层简洁模式预览，展示贴合制作窗上方的紧凑横条决策 HUD、迷你走势图、关键识别读数与热键栏亮格提示](../assets/craft-overlay.webp)
]

### 从源码运行

已安装 Rust 工具链时，可直接从 [icexiv/icexiv-craft](https://github.com/icexiv/icexiv-craft) 源码编译运行，或加 `--sim` 免游戏体验离线模拟界面：

```sh
git clone https://github.com/icexiv/icexiv-craft.git
cd icexiv-craft
cargo run --release -p icexiv-craft-helper
```

---

### 模型与离线基准

当前公开权重为 `model-v1`（模型 ID `craft-rl-v1`，文件 `craft-rl-v1.icxv`，509.8 KiB / 522,032 字节，FP16），采用 `ICXV` 格式（`abi_version = 1`），结构为 128 维特征、192 维隐藏层、3 个残差块、8 个价值头、257,518 参数，覆盖全部 38 个制作技能（含最终确认、工匠的神速技巧、奇迹之材与宇宙稳手）。桌面端默认实时求解引擎为 `RL+PUCT` 4 线程 / 50ms（无权重时回退 4 线程 / 180ms 纯启发式搜索）。

离线评测公开在 [icexiv/craft-solver-bench](https://github.com/icexiv/craft-solver-bench)——面向《最终幻想 14》（FFXIV）的离线生产求解算法基准测试套件，覆盖 2.0（ARR, Lv50）到 7.55（DT, Lv100）共 56 道互异配方（37 道常规与秘籍、19 道高难）与 20 个求解器配置（来自 11 个开源/社区项目），在统一同期毕业属性 `era_bis`、30 普通 / 50 高难、`max_steps = 250` 零触顶与同域分离随机流下运行。以下为离线基准单线程测试档位实测（AMD Ryzen 9 9950X3D2 / Linux，不等同于桌面端默认 4 线程 / 50ms 配置）：

- 仅凭 510 KiB 权重与不到 11 MiB 峰值内存，`icexiv craft-rl-v1` 在 56 道 2.0–7.55 配方（含 19 道高难）上取得 97.6%–98.0% 目标达标率（高难 94.7%–95.8%），相对第三方最强基线 4 线程 `CraftZero 192`（全集 95.8%、规则分 96.6%、高难 92.7%、完工 100.0%、峰值内存 3.28 GiB）内存低约 300–430 倍，达标率经 Holm-Bonferroni 校正后统计显著领先
- `icexiv craft-rl-v1 (SH-Det 50ms, 1T)`：全集目标达标 98.0% / 规则分 98.7% / 高难 19 题 95.8% / 完工 99.9% / 峰值内存 10.2 MiB（相对 `CraftZero 192` 全集 `p_holm = 0.0040`、高难 `p_holm = 0.0210`）
- `icexiv craft-rl-v1 (SH-Det 20ms, 1T)`：全集 97.6% / 规则分 98.4% / 高难 94.9% / 峰值内存 7.9 MiB（全集 `p_holm = 0.0060`、高难 `p_holm = 0.0450`）；`icexiv craft-rl-v1 (PUCT 20ms, 1T)`：全集 97.6% / 规则分 98.3% / 高难 94.7% / 峰值内存 7.8 MiB / 局均 CPU 235.8 ms（内存比 `CraftZero 192` 省约 430 倍、局均 CPU 省约 3.8 倍）
- `icexiv craft-rl-v1 (Pure RL, 0ms)`：全集 95.2% / 规则分 97.5% / 高难 91.6% / 峰值内存 5.4 MiB / 单步 0.03 ms

评测边界：基准仅在完美状态下评测纯求解器，不覆盖游戏内截屏 OCR 或状态追踪误差；按墙钟毫秒预算搜索的成绩与耗时也会随 CPU 性能浮动。

#media.charts[
#media.chart[
[![全量 20 个求解器 × 56 道配方支持与达标全景矩阵（2.0 → 7.55）](../assets/craft-bench-matrix.png)](../assets/craft-bench-matrix.png)

全量 20 求解器 × 56 配方三态全景矩阵：逐配方呈现全部 20 个求解器的有效支持达标率、静默失效（B 标记）与明确不支持状态，右侧并列汇总有效覆盖题数、品质规则得分、高难均值与峰值内存（点击查看原图）。
]

#media.chart[
[![高难求解器多维成本 Pareto 前沿与 19 题步数分布（max_steps=250）](../assets/craft-bench-pareto.png)](../assets/craft-bench-pareto.png)

高难多维成本 Pareto 前沿与 19 题步数分布：分别从峰值内存、单局等效 CPU 核时、有效高难平均步数三个成本维度绘制高难达标率前沿，并展示头部求解器在 19 道高难配方上的步数盒须分布（点击查看原图）。
]
]
