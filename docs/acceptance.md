# R2 实机验收

**写盘前**，按[安装说明](R2.txt)在原厂统信 UOS 或银河麒麟 KOS 中将 BIOS 和海思固件更新至本机适用的最新版本。按提示重启，记录 `cat /sys/class/dmi/id/bios_version` 和 `hwfirmware -v` 的结果。已完成更新的机器重装时无需重复刷写。

已验证改动的历史证据见[调查记录](findings.md)。以下是 R2 全新安装以后的待测项，不假定已通过。现场只保留必要状态，提交仓库前去除设备号、网络名、用户名和私人路径。

| 顺序 | 操作 | 通过标准 | 当前状态 |
|---|---|---|---|
| 1 | 首次启动，创建普通账户，登录后看 `cat /etc/l420-release`、`uname -r` | R2，`5.4.96-40-kr9a0`，首次向导、登录和桌面正常 | 待测 |
| 2 | 打开一个 X11 窗口，执行 `l420-xwayland status`、`l420-status` 和 `l420-x11` | 私有 Xwayland 的会话日志记录 Mali-G78，Zink 单独验证。检查 `~/.local/state/l420-native/` | 待测 |
| 3 | 从菜单分别打开文件、终端、编辑器、设置、计算器、时钟、图像、磁盘用量、字体 | 每个窗口可交互。对比 GTK 渲染器、CPU 和帧间隔。终端子进程不应被强制指定私有库 | 待测 |
| 4 | Wi-Fi 切换，休眠恢复，关机后再开机 | wlan0 工作，wlan1 未托管，DNS 和网络图标正常，关机没有约 90 秒等待 | 待测 |
| 5 | 提示音、扬声器、耳机、蓝牙、麦克风、摄像头 | 无 Histen 导致的异常重启，实际听到声音，录音和连续画面正常。蓝牙可配对、重连 | 待测 |
| 6 | 冷启动查看 `biometric-auth-client get-device-list` | 可列出 gdxfp。录入和验证须由机主在本机完成，保留密码登录和 sudo | 待测 |
| 7 | 开启均衡模式后检查 CPU 服务，播放本地可信 H.264/HEVC 文件 | 三簇策略满足条件时启用。带 B 帧走软件回退，音画同步 | 待测 |
| 8 | 查看 `apt-mark showhold`，运行 `apt -s full-upgrade` 预演 | 预期 130 项保护。没有自动换内核、改写引导或批量删除桌面组件 | 待测 |

## 回退

- 若 GUI 异常，在能进入的控制台用**创建的普通用户**执行 `l420-xwayland disable`，然后重新登录。必要时使用内置安装版的 Console recovery。新用户模板不包含已有测试账户。
- GTK 菜单可用 `touch ~/.config/l420-gtk-off` 停止注入兼容库。Vulkan 列表位于 `~/.config/vulkan/loader_settings.d/vk_loader_settings.json`。若有自定义内容，先备份，仅撤销本项目添加的应用条目。
- CPU 参数需回退时执行 `sudo systemctl disable --now l420-kos-cpu.service`。保留温控和电源服务。
- 指纹时序和视频 ACL 为独立配置。需要回退时仅撤销新加的 `30-l420-wait.conf` 和 `70-l420-vdec.rules`，重启后复测。勿修改通用 PAM、全局库或设备的全局读写权限。
- 安装器执行期间出现错误需保留屏幕输出，不要重复覆盖目标盘。重装属于清除操作，旧镜像不能恢复个人资料。
