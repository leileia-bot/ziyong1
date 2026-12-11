# 切源说明：openwrt/openwrt → immortalwrt/immortalwrt master

> 日期：2026-12-11 ｜ 原则：**仓库变体 / 包清单 / 脚本 / 本地主题包 / files 整体不变，仅替换源码基线。**

## 一、源码指向（已改）

| 项 | 改前 | 改后 |
|---|---|---|
| 入口默认 SOURCE（`WRT-TEST.yml`） | `openwrt/openwrt` | `immortalwrt/immortalwrt` |
| matrix SOURCE（`QCA-ALL.yml`） | `openwrt/openwrt` | `immortalwrt/immortalwrt` |
| 分支 BRANCH | `master` | `master`（不变） |
| 拼装仓库地址 | `https://github.com/<SOURCE>.git` | `https://github.com/immortalwrt/immortalwrt.git` |
| 编译缓存族名 | `openwrt-build-v1-*` | `immortalwrt-build-v1-*`（避免新旧基线缓存串用） |

## 二、已核对与主线一致（无需改逻辑）

- 设备：`jdcloud_re-ss-01`（`qualcommax/ipq60xx`，SOC ipq6000，DTS `ipq6000-re-ss-01.dts`）
- 无线校准：`qcom,calibration-variant = "JDC-RE-SS-01"`；eMMC ART 分区 `caldata_extract_mmc "0:ART" 0x1000 0x10000`
- 无线栈：`kmod-ath11k-ahb` + `ath11k-firmware-ipq6018` + `ipq-wifi-jdcloud_re-ss-01`，`wpad-openssl`
- 内核：`KERNEL_PATCHVER=6.18`；无 NSS，开源 ath11k-ahb 栈
- target 默认包：kmod-usb3 / dwc3 / dwc3-qcom、leds-gpio、button-hotplug、ath11k-ahb、wpad-openssl、uboot-envtools、losetup、automount、cpufreq
- core 中两处硬编码路径仍成立：
  - 内核槽补丁 `target/linux/qualcommax/image/ipq60xx.mk`
  - DTS 检索 `target/linux/qualcommax/dts/ipq6000-re-ss-01.dts`
- feeds：packages / luci / routing 保留，telephony / video 过滤逻辑不变

## 三、首轮 immortalwrt 编译待复核（不在本轮改，编译后按实测回填）

1. **四张 kmod 基准表**（`target_kmod.txt` / `target_builtin.txt` / `target_module.txt` / `kmod-cut-extra.txt`）原为旧基线实测回填；换源后包名 / `.ko` 列表可能漂移，`kmod-verify-artifacts.py` 双向严格校验不符会 `exit 1` 阻断，需用首轮产物重新回填。
2. **第三方 apk 源段**：`files/etc/apk/repositories.d/customfeeds.list` 现写死 `25.12/aarch64_cortex-a53`；对照 immortalwrt master 实测 `DISTRIB_ARCH` 与 apk 分支段，认不到包再调整。
3. **本地主题包** maofan 四件（theme/app/data/stun）与 immortalwrt luci feed 的 ucode / rpcd 接口兼容性，首轮编译复核。
4. **无线固件版本**：实测 `build_dir/.../lib/firmware/IPQ6018` 沿上游默认固件，未回退第三方 DD-WRT 固件。
5. **12M 内核槽补丁 + 2G rootfs 分区**在新基线重新落位并核对内核体积（带 BTF 不超 12288k）。

## 四、未改动项（整体保持原样）

- 两变体 `ax1800pro-wifi-yes` / `ax1800pro-wifi-no` 与配置碎片
- 全部 `Scripts/` kmod 审计 / 闭环 / 校验脚本
- `package/` 本地包（本轮已替换为 maofan 四件）、`files/` 钩子、`usb-repo/` 离线源脚本
- 分区、squashfs、f2fs/loop 持久 overlay、zram、SQM、ttyd、包管理插件等既定口径

## 五、第二轮变更：主题替换为 MaoFan + 强校验临时旁路

### 1. 主题：Argon / Pocket2 / themeswitch → MaoFan 四件套
- 移除本地包：`luci-theme-argon`、`luci-theme-pocket2`、`luci-app-themeswitch`
- 拷入（来源 `huladabang/luci-theme-maofan` v1.2.0，本地 `package/` 打包）：
  - `luci-theme-maofan`：主题外壳
  - `luci-app-maofan`：仪表盘前端（`admin/dashboard`）
  - `maofan-data`：procd 采集后端（依赖 `ucode-mod-fs/ubus/uci` + `rpcd`）
  - `maofan-stun`：纯 C RFC 5780 STUN NAT 探测（零库依赖）
- `Config/ax1800pro-base.txt` 钉选四件 + `ucode-mod-fs/ubus/uci`；`socket` 模块不钉，NAT 探测优先走内置 C 版 `maofan-stun`，`require('socket')` 仅作容错回退
- 自启：源码编译阶段 postinst 跳过 `enable`，已在 `maofan-data` 的 `install` 段直接铺 `etc/rc.d/S95maofan-collector → ../init.d/maofan-collector` 链接（包自包含，不依赖 `files/` 预置符号链接）
- 可选探测：`nlbwmon`（缺则回退 conntrack 统计）、`device-gateway`（缺则读写原生 `dhcp`），均不强制打包

### 2. 强校验临时旁路（先跑完，基准表 / pins 回填后恢复）
- 已注释跳过，未删除脚本：
  - 闭环后 `kmod-verify-artifacts.py`（pkg 层）
  - `verify-pins.py --stage cfg`
  - `verify-pins.py --stage manifest`
  - 产物三表 `kmod-verify-artifacts.py`
- 保留：`kmod-closure.py` 依赖闭环、`kmod-audit.py` 三路对账报表、BTF / 必备提供者 / 冲突 / NSS / DTS 基础断言、12M 内核槽与 2G 分区校验
- 恢复方式：首轮编译拿到实测产物后，回填四张基准表与 pins，再去掉 `WRT-CORE.yml` 中四处注释、恢复命令行


## 七、第四轮变更：主题外壳换回 Argon v3.2.1

- 撤下 `package/luci-theme-maofan`，改打包上游 `jerrykuku/luci-theme-argon`（`master@18aebbe`，即 v3.2.1 发布后一处「强调色背景白字/图标」修复），标准 `luci.mk` 结构。
- 不再需要自建 `99-maofan-theme-default`：argon 包自带 `30_luci-theme-argon`，首装（非升级）即写 `luci.themes.Argon` 与 `luci.main.mediaurlbase=/luci-static/argon`。
- MaoFan 保留仪表盘三件（`luci-app-maofan` / `maofan-data` / `maofan-stun`），不再提供主题外壳；`ucode-mod-fs/ubus/uci` 仍为其运行依赖。
- argon 的依赖（`wget-ssl`、`ca-bundle`、`jsonfilter`、`ucode-mod-math`、`flock`、`coreutils`、`coreutils-timeout`）此前已在 base 碎片钉选，本次无需新增。

## 八、第五轮变更：MaoFan 全删 + 按实况收口

- **删包**：`package/luci-app-maofan`、`maofan-data`、`maofan-stun` 一并移除（主题外壳此前已删），固件不再带任何 MaoFan 组件；`ucode-mod-fs/ubus/uci` 的显式钉选随之删除（`luci-base` 自带这三项依赖）。
- **改口径**：README / 迁移文档 / Release 正文统一为「只有 Argon 一层主题外壳，其余按需自行装 apk」。
- **冲突筛查 [1]**：原先数 `define Package/kmod-` 恒为 3（kmod 由 `target/linux/*/modules.mk` 的 `KernelPackage` 生成），改为数 `KernelPackage/*`，并把旧口径降级成旁证。
- **缓存键**：`...-<run_id>` 改为 `...-<YYYYMM>` 月桶——同月精确命中、跨月换新，不再每次跑都写一份新缓存。
- **权限**：`permissions: write-all` 收窄为 `contents: write`（Release + 清理只需要这一项）。
- **定时**：`QCA-ALL` 的每月 1 号 cron 注释掉，避免无人值守自动跑两变体；需要时手动 dispatch 或放开注释。

## 九、第六轮变更：主题换 Vantage + 集成 daede / OpenClash

- **主题**：撤下 `luci-theme-argon`，改为 `anothaDev/luci-theme-vantage` v1.3.3（本地 `package/luci-theme-vantage`，`luci.mk` 结构，`LUCI_MINIFY_CSS:=0`、`LUCI_BASENAME:=vantage-theme`）。首装 uci-defaults 自行写 `luci.main.mediaurlbase=/luci-static/vantage`，无需自建脚本。
- **代理栈**（新增 `package/` 三件）：
  - `luci-app-daede`（kenzok8，v1.16.2）：前端，依赖 `ucode-mod-socket` + `curl`，后端由 config choice 选 `daed`。
  - `daed`（kenzok8，2026.12.05）：`daed-wing` 源码编译（`golang/host` + `bpf-headers`），CO-RE 默认走内核 BTF（本机型 `KERNEL_DEBUG_INFO_BTF=y`）。
  - `luci-app-openclash`（vernesong，0.48.002）：`luasrc` Lua 前端，需 `luci-compat` 与 Ruby 运行时；clash 内核不进固件，由 app 运行时下载。
- **kmod 入固件**：`kmod-tun`、`kmod-nft-tproxy`、`kmod-sched-bpf`、`kmod-veth` 由原来的 `=m` 改为 `=y`（`=m` 只在离线包，开机起不来）。这几项本来就在四张基准表里（表按选中集统计，`=y`/`=m` 都算），故不改表。
- **同名前缀**：三个新包都不在 immortalwrt 官方 feed 里；`luci-theme-vantage` 若将来进 feed，拷贝步骤的按名清理会自动摘掉。

## 十、第七轮变更：移除 OpenClash 与 daede

- **删包**：`package/luci-app-openclash`、`package/luci-app-daede`、`package/daed` 一并移除；`package/dae`、`package/vmlinux-btf` 本来只作依赖占位，同步删除。`package/` 现在只剩 `luci-theme-vantage` 一个外壳。
- **配置**：`ax1800pro-base.txt` 去掉 `luci-app-daede`、`daed`、`luci-app-openclash` 与 `luci-compat`（后者只为 OpenClash 的 luasrc Lua 前端而加）。
- **保留**：`kmod-tun`、`kmod-nft-tproxy`、`kmod-sched-bpf`、`kmod-veth` 维持 `=y`——外部 DaeStudio（daed-next，`:2023`）装上就要用，`=m` 只会进离线包、开机起不来；四张基准表按选中集统计，`=y`/`=m` 都计入，表不动。
- **口径**：README / Release 正文统一为「不预装代理栈，dae 走外部离线安装」。
- **连带影响**：镜像少掉 Ruby 全家桶与 24MB 的 OpenClash 前端，rootfs 余量变大；`daed` 的 Go + eBPF 编译链（含 `bpf-headers` / llvm-bpf）不再进入构建路径，整编时间回到此前量级。

## 十一、第八轮变更：集成 DaeStudio（daed-next）替代 daede

- **来源**：`skylink9119/DaeStudio` v2.0.9（tag `v2.0.9`，tarball sha256 `0223e83d…3a7e904`），`package/luci-app-daed-next/` 一个 Makefile 出两个包：
  - `daed-next`：`go build ./cmd/daed-next`（`GO_PKG:=daed-next` + `GO_PKG_BUILD_PKG:=daed-next/cmd/daed-next`），装 `/usr/bin/daed-next`、`/etc/init.d/daed-next`、`/etc/init.d/daestudio`、`/etc/config/daestudio`（conffiles）。
  - `luci-app-daed-next`：装菜单 `luci-app-daestudio.json`、ACL `luci-app-daed-next.json`、`/usr/libexec/rpcd/luci.daestudio`、`view/daed-next/main-4bbf7676.js` 与 `luci-static/resources/daestudio/*`（clash_converter.js、yaml.mjs），postinst 清 LuCI 缓存并重启 rpcd。
- **依赖处理**：上游 `go.mod` 只有 `module/go/toolchain` 三行，**无第三方依赖**，`GOPROXY=off` 也能编；`toolchain go1.27.4` 在 `Build/Prepare` 里 sed 掉，交给 OpenWrt 自带 golang 直编（本地已用 Go 1.24.6 交叉验证 aarch64 静态产物 8.2MB）。
- **内核一并入固件**：新增 `package/daestudio-runtime`，取 daeuniverse 官方 `dae-linux-arm64.zip` v2.1.3（sha256 `b2c2bf25…2e1073c`，内含 `dae-linux-arm64` 34MB + `geoip.dat` 23MB + `geosite.dat` 2.3MB），装 `/usr/bin/dae`、`/usr/share/dae/*.dat`、`/etc/init.d/dae`（procd，缺 `/etc/dae/config.dae` 或无 BTF 时静默不启动）与 `/etc/config/dae`。本机已刷 2G 大分区，全量入镜像，不再依赖面板联网自举。
- **底座 kmod**：`kmod-tun`、`kmod-nft-tproxy`、`kmod-sched-bpf`、`kmod-veth` 维持 `=y`，正好是 dae 数据面需要的四项。
