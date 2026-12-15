#import "notist/ssg": Page;
@!Page { title: "Eorzea", template: "project" }

#import "../components/media.not" as media;

使用 Rust 编写的 FFXIV 国服第三方启动器，提供基于 Iced 软件渲染的图形界面 `eorzea-app` 与独立命令行工具 `eoz`，二者共享账号与配置。Windows 原生启动，Linux / macOS 通过 Wine 运行。

- 叨鱼扫码、密码与自动登录，支持多账号管理
- 游戏更新、补丁下载与文件完整性校验
- Windows / Linux / macOS 跨平台运行（macOS 尚未经真机验证）
- 集成 Dalamud 插件框架与启动器版本检查

### 命令行工具

也可以使用独立的 CLI：`eoz`。已安装 Rust 工具链时，可从 Git 源码安装，无需编译 App；首次安装需要编译时间及对应平台的构建依赖。

```sh
cargo install --git https://github.com/icexiv/eorzea --locked eorzea-cli
```

安装后运行 `eoz --help` 查看用法。此方式跟随仓库默认分支，不代表正式版。

#media.screenshot[
![Eorzea 实际启动器完整窗口的原生 2 倍像素密度截图：游戏与 Dalamud 已配置；仅账号、游戏路径和日志文字使用骨架短条遮盖，保留下拉框、设置按钮和完整日志区域](../assets/eorzea-screenshot-skeleton-hidpi.png)
]
