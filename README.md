# Huawei L420 · Ubuntu 26.04.1 LTS ARM64

> [!IMPORTANT]
> **首次安装 Ubuntu 前，请先在原厂统信 UOS 或银河麒麟 KOS 中将 BIOS 和海思固件更新到本机适用的最新版本。** 完成更新并重启核对后再覆盖原厂系统。Ubuntu 安装包不会更新固件。
>
> 先备份重要数据并接通电源。在[华为擎云 L420 官方支持页](https://bsupport.huawei.com/cn/product/qingyun-l420/)打开「驱动列表」，按完整机型和原厂系统版本选择升级包，遵照华为说明操作。更新期间不要断电。
>
> 重启回原厂系统，运行 `cat /sys/class/dmi/id/bios_version` 查看 BIOS，运行 `hwfirmware -v` 查看海思固件。本项目实测机的读数为 BIOS `1.00.73`、海思固件 `2.2.103.63`。版本以华为对本机的适配说明为准，请勿为匹配示例而降级或跨机型刷写。

华为擎云 L420 KLVV-W5821，主板 SP1KVVM，麒麟 9006C，Mali-G78。系统沿用银河麒麟原厂 `5.4.96-40-kr9a0`、原 initrd 和模块。Ubuntu 桌面为 GNOME 50.1 / Wayland。

**R2 是重装测试版。** 单项改动曾在 L420 上验证。整套安装后的首次启动、关机和重启仍需在真机确认。保留 R1。Linux 6.18 研究已暂停。

[适配调查与遗留问题](docs/findings.md) · [离线验收结果](docs/verification.md) · [R2 测试单](docs/acceptance.md) · [台电盘使用说明](docs/R2.txt) · [构建方法](docs/build.md)

## 本次变更

| 范围 | 如何生效 | 保留的回退 |
|---|---|---|
| [Xwayland](overlay/opt/l420-native/xwl) | 首个普通用户的 Ubuntu 会话使用私有 Mutter 和适配版 Xwayland。仅对实测机型、内核和 UID 1000 启用 | 散列、设备或路径预检失败走原始启动器。`l420-xwayland disable` 后重新登录。 |
| [GTK4](overlay/opt/l420-graphics) | 用户菜单中九个应用使用受限的兼容库和 Vulkan 配置，仅追加原厂驱动。SHIN 仅适配指定原版文件 | 创建 `~/.config/l420-gtk-off` 后 GTK 启动器不再注入兼容库。用户 Vulkan 应用列表独立保留。 |
| [CPU](overlay/usr/local/libexec/l420-kos-cpu) | 在均衡模式及原三簇均为 performance 时应用麒麟 schedutil 参数 | 服务有还原逻辑，未更改温控、频率上限或 GPU 供电。 |
| [指纹](overlay/usr/local/libexec/l420-wait-fingerprint) | 首次枚举前有界等待华为 D-Bus 名称 | 超时继续原启动，未修改 PAM。 |
| [海思视频](overlay/opt/l420-native/video/play) | 本地用户席位权限和独立 MP4 播放器 | 已知带 B 帧样片回退软件。未替换系统 FFmpeg。 |
| [擎云助手](overlay/opt/l420-native/bin/preview.py) | 普通用户隔离预览 | 不安装原厂更新服务，不改固件。 |

## 目录

- `baseline/` 记录既有镜像的 APT、音频和恢复分区可见性策略，构建 R2 时不重复叠加。
- `overlay/` 是 R2 的文本配置和入口，`scripts/` 负责装配、只读检查和封装。`tests/` 包含离线安装与扩容检查以及独立的图形测试源码。
- `patches/` 保存已验证的图形、视频适配源码和原始实验构建片段。`inputs.tsv` 逐项约束 81 个本地输入，`protected.sha256` 核对原厂启动链和关键配置。
- 仓库不包含安装镜像、个人磁盘标识、账号密码、现场原始日志、原厂闭源驱动、固件包和第三方软件本体。需要在已有构建材料的工作区使用。

## 安装边界

安装包只配合指定外置 Ubuntu 26.04 环境和匹配的 4Kn 内置 UFS 系统逻辑单元使用。完整重装会清除该单元上的 EFI、账户和数据。先独立备份。不要把基础 IMG 直接写盘，不能仅凭盘符选设备。镜像保留初次创建用户流程，不自动写入内置设备。
