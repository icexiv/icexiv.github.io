#import "notist/ssg": Page;
@!Page { title: "icexiv-craft-helper", template: "project" }

#import "../components/media.not" as media;

使用 Rust 与 egui 编写的 FF14 离线 AI 生产制作桌面助手，基于 MIT 协议开源。全程纯外置、只读运行，不注入游戏进程、不读写内存，也不做键鼠模拟。

- 纯外置、零注入、不读内存：仅只读解析本地 `.DAT` / `FFXIV.cfg` 配置并配合屏幕视觉识别，自动感知当前配方、工次、耐久、进展、品质、球色与 Buff
- 510 KiB 离线 RL 求解模型：采用 `ICXV` 格式（`abi_version = 1`，128 维特征、38 个制作技能），桌面端默认 `RL+PUCT` 单线程 / 20 ms 实时推荐（无权重时回退单线程 / 180 ms 纯启发式搜索），原生覆盖常规、高难、收藏品、1.75x 肝武与 7.x 宇宙探索（含宇宙稳手）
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

当前公开权重为 `model-v1`（`craft-rl-v1.icxv`，510 KiB FP16，ICXV abi 1，128 维特征、38 动作），桌面端默认使用 `RL+PUCT` 单线程 / 20 ms 实时推荐（无权重时回退单线程 / 180 ms 纯启发式搜索）。

离线评测公开在 [icexiv/craft-solver-bench](https://github.com/icexiv/craft-solver-bench)（面向《最终幻想 14》2.0–7.55 共 56 道配方、20 个求解器配置的离线生产求解基准套件）：仅凭 510 KiB 权重与不到 11 MiB 峰值内存，`icexiv craft-rl-v1` 在离线单线程测试档位取得 97.6%–98.0% 目标达标率（高难 19 题 94.7%–95.8%），相对 4 线程 `CraftZero 192`（全集 95.8%、高难 92.7%、峰值内存 3.28 GiB）内存低约 300–430 倍且达标率统计显著领先。基准仅在完美状态下评测纯求解器（不含游戏内 OCR 与状态追踪误差），按墙钟毫秒预算搜索的成绩与耗时随 CPU 浮动（测于 AMD Ryzen 9 9950X3D2 / Linux；离线基准包含多个单线程测试档位，其中 `PUCT 20ms` 对应桌面端默认单线程 / 20 ms 配置）。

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
