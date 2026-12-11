# ziyong

> **本仓库为个人自用，不提供对外支持，不保证兼容性与可用性。**

京东云亚瑟 AX1800 Pro（qualcommax / ipq60xx，`jdcloud_re-ss-01`，IPQ6018，1GB RAM / eMMC / 1×USB3）的固件仓库，源码基线为 **ImmortalWrt `immortalwrt/immortalwrt` master**。单一栈路线：无 NSS、开源 ath11k-ahb 栈、nftables/fw4、dnsmasq-full。

预装中文语言与 LuCI 环境、软件包管理插件、网页终端、SQM 限速；主题用 **Vantage v1.3.3**（`anothaDev/luci-theme-vantage`，本地 `package/` 打包，首启即生效）。代理栈用 **DaeStudio**（`skylink9119/DaeStudio` v2.0.9 源码编译的 `daed-next` 面板 + `luci-app-daed-next` 入口，监听 `:2023`）；`luci-app-daede` / `daed` / `luci-app-openclash` 已整体移除。内核也一起进固件：`daestudio-runtime`（daeuniverse 官方 v2.1.3 arm64 包，`/usr/bin/dae` + geoip/geosite + `/etc/init.d/dae`）。本机已刷 2G 大分区，全量入镜像。

## 两套变体

| 变体 | 配置名 | 说明 |
|---|---|---|
| WiFi-YES | `ax1800pro-wifi-yes` | 无线栈完整，无线固件用上游默认 `ath11k-firmware-ipq6018`，`wpad-openssl` 作 AP/STA 提供者 |
| WiFi-NO | `ax1800pro-wifi-no` | 窄裁只剔 WiFi 驱动族 / 无线固件 / 板级校准；保留 cfg80211、mac80211 空协议栈与 iw/regdb 等用户态链，不产生无线设备；有线、USB、存储、代理链一律不动 |

## 已定栈

| 项 | 选择 |
|---|---|
| 源码 | `immortalwrt/immortalwrt` `master`（非 NSS）；内核随源码浮动，不钉 commit |
| 加速 | 纯软件，`qca-nss-*` / `kmod-nss-wifi-drv` / NSS 固件全关 |
| 防火墙 | nftables / fw4（`firewall4` + `nftables-json`），不用 iptables-legacy / fw3 |
| DNS | `dnsmasq-full` 独占 53，`dnsmasq` 不选 |
| 包后端 | apk（非 opkg）；`apk-openssl` 钉 openssl 后端，剔 mbedtls / wolfssl 变体 |
| iproute2 | `ip-full` 替换上游默认 `ip-tiny`（二者互斥，同 PROVIDES=ip）；tc 保持默认不动 |
| 主题 | **Vantage v1.3.3**（`luci-theme-vantage`，包内 uci-defaults 首装即把 `luci.main.mediaurlbase` 指向 `/luci-static/vantage`）；`luci-theme-bootstrap` 作为 LuCI 元依赖保留作回退 |
| 代理栈 | **DaeStudio**（`daed-next` v2.0.9 源码编译）+ LuCI 入口 + `daestudio-runtime`（dae v2.1.3 内核与 geoip/geosite）；`:2023` procd 托管。`kmod-tun`、`kmod-nft-tproxy`、`kmod-sched-bpf`、`kmod-veth` 以 `=y` 入固件（dae 数据面必需） |
| U盘 | ext4 + vfat + exfat + ntfs3（含 UAS、usb-storage） |
| 分区 | 内核槽 12M（12288k，workflow 打补丁）、rootfs 走 squashfs、可用空间由 eMMC 分区表决定（PARTSIZE 在 master 该配置下不可见） |
| 内存 | `zram-swap`（默认内存一半，1GB RAM → 512MiB，不写死小值） |
| BTF | 保留完整调试信息 + `.BTF` 段，`DEBUG_INFO_REDUCED` 必须关 |
| 无线固件 | 上游默认 `ath11k-firmware-ipq6018`，不固定第三方 / DD-WRT 固件 |
| Feeds | 精选 packages / luci / routing；不拉 telephony / video / pon |
| 诊断底座 | `xdp-sockets-diag`、`inet-diag`、`netlink-diag`（dae/daed 等 eBPF 与连接诊断用）；`xdp-sockets-diag` 需连 `CONFIG_KERNEL_XDP_SOCKETS=y` 一起钉，否则被 defconfig 静默丢弃 |

## 预装清单（base 碎片，YES/NO 共用）

- **中文 / LuCI**：`luci-i18n-base-zh-cn`、`LUCI_LANG_zh_Hans`、`luci`、`luci-ssl`、`luci-theme-bootstrap`、`luci-app-firewall`
- **包管理**：`luci-app-package-manager`（图形安装 / 卸载 / 升级 / 源管理）
- **主题**：`luci-theme-vantage`（Vantage v1.3.3 外壳）
- **代理栈**：`daed-next`（面板 `/usr/bin/daed-next` + `/etc/init.d/daed-next` + `/etc/config/daestudio`）、`luci-app-daed-next`（服务 → DaeStudio 面板 + ubus `luci.daestudio`）、`daestudio-runtime`（`/usr/bin/dae` + `/usr/share/dae/*.dat` + `/etc/init.d/dae`）；底座 kmod `=y`：`kmod-tun`、`kmod-nft-tproxy`、`kmod-sched-bpf`、`kmod-veth`（`kmod-sched-core`、`kmod-inet-diag` 原本就在）
- **网页终端**：`ttyd`、`luci-app-ttyd`、`luci-i18n-ttyd-zh-cn`
- **QoS**：`luci-app-sqm`、`sqm-scripts`（纯用户态 + tc + cake + ifb，不靠 sched-connmark 分流）
- **命令行工具**：`wget-ssl`、`ucode-mod-math`、`flock`、`coreutils`(+`timeout`)、`jsonfilter`、`ca-bundle`、`openssl-util`、`coreutils-base64`
- **存储 / 内存**：`block-mount`、usb-storage(+uas)、ext4/vfat/exfat/ntfs3、`e2fsprogs`、`zram-swap`

## 工作流

编译逻辑全在公用核心，入口只做选配置 / 矩阵。**无 push / pull_request 触发，推送 main 不会自动编译，也没有定时任务**；两个入口都是手动 `workflow_dispatch`。

- **`WRT-TEST`**：单选入口，下拉选 YES 或 NO，单独编一个；可只出 `.config` 做冲突筛查（`TEST`）。
- **`QCA-ALL`**：并行入口，matrix 同时跑 YES + NO 两个 job，一次出两套；原来的月度 cron 已注释掉（避免无人值守占 runner）。
- **`WRT-CORE`**：`workflow_call` 公用核心，不在 Actions 页面直接运行，被上面两个入口调用。

入口参数：

- `CONFIG`：变体配置（仅 `WRT-TEST` 下拉；`QCA-ALL` 内置在 matrix）
- `SOURCE` / `BRANCH`：源码 owner/repo 与分支，默认 `immortalwrt/immortalwrt` / `master`
- `PACKAGE`：手动追加包，换行或逗号分隔；逐行写成 `CONFIG_PACKAGE_<pkg>=y` 进 `.config`，留空不追加
- `TEST`：只生成 `.config` 并打印冲突检查，不编译

## Release 策略

- 每个变体（YES / NO）分别发布 Release，tag 格式 `{config}-YYYYMMDD-HHMMSS`（北京时间）。
- **每变体仅保留最近 2 个时间戳 Release**；早于 2 个的旧 Release 与对应 tag 由工作流自动清理。
- `{config}-latest` 为浮动标签，始终指向最新一批对应 commit，不计入 2 个保留位。

## 目录结构

```
.github/workflows/WRT-CORE.yml        公用编译核心（workflow_call）
.github/workflows/WRT-TEST.yml       单选入口（下拉 YES/NO，可 TEST）
.github/workflows/QCA-ALL.yml        并行入口（matrix 双变体，无定时）

Config/ax1800pro-base.txt             共用基线（平台/设备/分区/U盘/ZRAM/SQM…）
Config/ax1800pro-wifi-yes.txt         WiFi 变体碎片（wpad-openssl）
Config/ax1800pro-wifi-no.txt           NoWiFi 窄裁碎片（剔无线族，留空协议栈）
Config/kmod-cut-extra.txt              无硬件驱动精确剔除名单
Config/target_builtin.txt              内建包基准表（首轮编译复核）
Config/target_kmod.txt                 kmod 包名基准表
Config/target_module.txt               独立模块基准表
Config/kmod-audit-guide.md             kmod 隐式依赖与 .ko 对账体系说明

Scripts/kmod-allmods.py                候选 kmod 展开 =m 入离线包
Scripts/kmod-closure.py                包级闭环：救回保护链 / 剔孤儿
Scripts/kmod-exports.py                从 .ko 反提外置模块导出符号并入 symvers
Scripts/kmod-audit.py                  三路 .ko 清单对账
Scripts/kmod-screen.py                 包级正反向依赖图筛查（只读报表）
Scripts/kmod-verify.py                 包名 / 内建 / 独立三表强校验（.mk 反推口径）
Scripts/kmod-verify-artifacts.py       产物实测三表强校验（CI 阻断，基准表已按实测回填）
Scripts/verify-pins.py                 显式钉选包两层落地校验（.config / manifest，CI 阻断）
Scripts/kmod-symbol-audit.py           符号级隐式边对账

package/luci-theme-vantage             Vantage 主题外壳（本地打包，v1.3.3）
package/luci-app-daed-next              DaeStudio（daed-next v2.0.9）面板 + LuCI 入口（源码编译）
package/daestudio-runtime               dae v2.1.3 内核 + geoip/geosite + /etc/init.d/dae（官方 arm64 包）

files/etc/config/fstab                 p27 数据盘开机自动挂载预置（/dev/mmcblk0p27 → /mnt/mmcblk0p27）
files/etc/apk/repositories.d/customfeeds.list  第三方 dllkids apk 源（单行指向 packages.adb）
files/etc/apk/keys/dllkids-feed.pub.pem        第三方源验签公钥（ECDSA P-256）
files/etc/rc.local                     空壳（无线落参已挪到 init.d/wifi-default）
files/etc/init.d/wifi-default          首启无线预置（START=98，延迟等 AP up、一次；no 变体剔除）
files/etc/init.d/usb-repo              U 盘离线源开机入口（S96）
files/etc/rc.d/S96usb-repo / S98wifi-default  开机入口软链（no 变体删 S98）
files/usr/sbin/usb-repo-scan           U 盘自动化核心：挂载 + 扫描写离线源
files/etc/hotplug.d/block/20-usb-repo  运行中拔插触发（add 挂载写源 / remove 卸载清源）

Tools/pack-repo.sh                     旧分层打包参考（Collect 实际平铺单层 packages/，本脚本未被 workflow 调用）
usb-repo/check-repo.sh                 旁路离线源体检脚本（只读诊断，不进固件主链路）
Docs/reference-WRT_autocompile.md      外部参考库调研（模板结构 / 流程 / 可借鉴与不可照搬项）
Docs/upstream-migration-notes.md        迁官方主线备忘（板级配置快照与定制口径）
```

## U 盘离线源
- 预置链路：`usb-repo-scan` 被开机 init（S96）与 hotplug 钩子复用；插盘 / 开机自动挂载 `/dev/sdX` 并写 `/etc/apk/repositories.d/local-usb.list`（apk 新体系，不覆盖线上源）。
- 识别单层 `packages/`（`.apk` + `packages.adb` 同目录），兼容分层 `repo/{base,libs,luci,packages,kmods/<ver>}`。
- **源 URL 必须直接指向索引文件** `file://<挂载点>/packages/packages.adb`；只写到目录会被 apk 按老规则探测 `APKINDEX.tar.gz`，认不到 `packages.adb`。
- kmod 与固件同批产出，换固件后需重下；跨固件版本 vermagic 不匹配会 `invalid module format`。

## 第三方源（dllkids）

固件内已预置 dllkids 的 apk 源，开机即可 `apk update && apk add <包>`（LuCI 软件包页同源）：

| 项 | 值 |
|---|---|
| 源清单 | `files/etc/apk/repositories.d/customfeeds.list` → 单行 `https://down.dllkids.xyz/openwrt-feed/25.12/aarch64_cortex-a53/packages.adb` |
| 公钥 | `files/etc/apk/keys/dllkids-feed.pub.pem`（ECDSA P-256，随固件预装，`apk` 据此验签） |
| SDK 段 | `25.12`（apk-tools v3 分支，与官方 setup 脚本判定口径一致） |
| 架构段 | `aarch64_cortex-a53`（本机 `DISTRIB_ARCH`；官方脚本在 `aarch64_generic` / `all` 上另有回退） |

- 这套配置等价于 `wget -qO- https://down.dllkids.xyz/openwrt-feed/openwrt-feed-setup.sh | sh` 的静态落地版：源与公钥都进镜像，不依赖首启联网跑脚本，也不改线上 distfeeds。
- 与 U 盘离线源并存：`local-usb.list` 走本地 `file://`，`customfeeds.list` 走远端，互不覆盖。
- **BTF 不预装**：官方脚本会按 `uname -r` 从 `kenzok8/vmlinux-btf` 装 `vmlinux-btf-<内核版本>`。这个包与内核版本强绑定，镜像里预装容易与运行内核错位，需要时再手动装：
  `apk update && apk add vmlinux-btf`（或按发布页文件名装对应版本）。
- **换源/撤源**：删掉 `customfeeds.list` 即回退官方源；架构段若上游没发 `aarch64_cortex-a53`，改用 `aarch64_generic` 那一段。

## 脚本接入说明

- **编译核心自动调用**：`kmod-allmods.py`（候选 kmod 展开 `=m`）、`kmod-closure.py`（包级闭环，按 `KMOD_WIFI` 跳过 NoWiFi 无线命根断言）、`kmod-exports.py`（反提外置模块导出符号）、`kmod-audit.py`（三路 .ko 对账）、`kmod-verify-artifacts.py`（产物实测三表强校验，不符 exit 1 阻断；NO 豁免无线族）。
- **离线复核，不挂自动流程**：`kmod-screen.py`（依赖图筛查）、`kmod-verify.py`（.mk 反推口径三表复核）、`kmod-symbol-audit.py`（符号级对账）。
- 两层依赖口径、四张基准表、数据流与离线复跑命令见 `Config/kmod-audit-guide.md`。
- **pin 两层校验**：`verify-pins.py` 把 `Config/*.txt` 里显式 `=y` 的包当契约——配置定型后查 `.config`（`--stage cfg`），产物落地后查固件 `manifest`（`--stage manifest`），任一不落地即 `exit 1`。挡的是「包名不存在 / `@KERNEL_xxx` 依赖不满足」这类 defconfig 静默丢弃。

## 注意事项与已知项

- **apk 体系**：固件包后端是 apk（APKv2，魔数 `ADBd`），本地无 apk-tools / zstd 时解不开，不要按 opkg 老包格式取 control。
- **本地包与 feed 同名**：`immortalwrt/luci` 自带 `luci-theme-argon`，`feeds install -a` 会在 `package/feeds/luci/` 建同名符号链接；workflow 在拷入本地包前按包名清掉同名 feed 条目，否则同一包名定义两次直接报 duplicate package。
- **Makefile 打包**：recipe 里避免 shell `for` / `while` 循环变量（`$$f`），用逐文件显式 `INSTALL_BIN` / `CP`；历史上循环变量在打包流程落空导致 rpcd 文件缺失。
- **内核槽硬阻断**：内核镜像超 12M 槽会实测失败并阻断发版，不在本轮自动重编；BTF 保留下需先瘦身内核或裁功能。
- **持久 overlay 依赖 f2fs + loop 栈**：无独立 rootfs_data 分区时，fstools 在 rootfs 尾部空闲区建 loop 镜像兜底持久 overlay，默认格式 f2fs；需预装 `kmod-loop`（loop 设备）、`kmod-fs-f2fs`、`f2fs-tools`（mkf2fs / f2fsck / libf2fs）。缺任一环 loop 建不起来，overlay 降级 tmpfs `/tmp/root`，装包与改动重启即丢。
- **NoWiFi 空栈**：保留 cfg80211 / mac80211 空协议栈是为保住 LuCI 网络页 / 状态页的 iwinfo 链；空栈不产生无线设备，首轮 manifest 需复核无 ath11k 残留。
- **无线口径**：不固定第三方 / DD-WRT 无线固件；NoWiFi 变体不带 AP/STA 提供者（`wpad-openssl` 剔除），`hostapd-common` 公共库保留。
- **本地包结构**：argon 为标准 `luci.mk` 包（`htdocs` / `root` / `ucode` / `po` 走 luci 打包规则）；并行主日志下若复现编译失败，需单包 `V=s -j1` 留存子 make 日志排查。
- **基线浮动**：源码跟随 immortalwrt master，内核大版本 / 包名可能浮动；`generic/config-6.*` 基线找不到或必备提供者缺失时，编译步骤会显式报错退出。
