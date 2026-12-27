#import "notist/ssg": Page;
@!Page { title: "icexiv-craft-helper", template: "project" }

#import "../components/media.not" as media;

使用 Rust 与 egui 编写的 FF14 离线 AI 生产制作桌面助手，基于 MIT 协议开源。全程纯外置、只读运行，不注入游戏进程、不读写内存，也不做键鼠模拟。

- 纯外置、零注入、不读内存：仅只读解析本地 `.DAT` / `FFXIV.cfg` 配置并配合屏幕视觉识别，自动感知当前配方、工次、耐久、进展、品质、球色与 Buff
- 959 KB 离线 RL 求解模型：纯 CPU 毫秒级决策（50ms 实时推荐），原生覆盖常规、高难、1.75x 肝武与 7.x 宇宙探索（含宇宙稳手）
- 游戏内轻浮层：热键栏直接亮格提示下一步技能、紧凑决策卡片，以及本地制作历史与走势复盘
- 跨平台原生桌面端：提供 Windows、Linux 与 macOS（实验）构建，支持免游戏 `--sim` 离线调试模式

#media.screenshot[
![icexiv-craft-helper 实时制作主界面（浅色模式），展示高难配方状态、50ms 实时技能推荐、热键提示与进展品质胜率走势](../assets/craft-live.webp)
]

### 本地制作复盘与深色主题

每次制作自动记录工次明细、球色变化与终局结果，支持按满品或炸炉筛选，并回放进展、品质、胜率、耐久与 CP 走势；客户端同时提供浅色与深色两套界面。

#media.spread[
![icexiv-craft-helper 本地制作历史复盘界面，展示多曲线走势回放与逐工次技能明细表](../assets/craft-history.webp)

![icexiv-craft-helper 实时制作主界面（深色模式），展示高难配方状态、AI 推荐技能与胜率走势](../assets/craft-live-dark.webp)
]

### 游戏内轻浮层

浮层默认关闭，按需开启后以点击穿透方式叠在游戏画面上方，在热键栏亮格标出推荐技能位置，同时提供完整与紧凑两种决策卡片。

#media.screenshot[
![icexiv-craft-helper 游戏内轻浮层决策卡片，左侧为带走势图的完整卡片，右侧为紧凑提示与炸炉预警卡片](../assets/craft-overlay.webp)
]

### 从源码运行

已安装 Rust 工具链时，可直接从 [icexiv/icexiv-craft](https://github.com/icexiv/icexiv-craft) 源码编译运行，或加 `--sim` 免游戏体验离线模拟界面：

```sh
git clone https://github.com/icexiv/icexiv-craft.git
cd icexiv-craft
cargo run --release -p icexiv-craft-helper
```
