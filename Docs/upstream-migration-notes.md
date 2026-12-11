# 迁官方主线备忘（immortalwrt/immortalwrt master）

> 背景：原底座为 VIKINGYFY/owrt 分支（内核 6.18.60）。**已于 2026-12-11 切到 `immortalwrt/immortalwrt` master**，仓库变体 / 包 / 脚本 / files 整体不变；板级配置与已拍板口径沿用下列快照。经核对：内核 6.18，设备 `jdcloud_re-ss-01`、DTS `ipq6000-re-ss-01.dts`、variant `JDC-RE-SS-01`、eMMC ART 校准、ath11k-ahb + wpad-openssl 均与主线一致。四张 kmod 基准表需在首轮 immortalwrt 编译后实测回填。

## 已拍板口径（2026-12-02）

| 项 | 口径 | 说明 |
|---|---|---|
| RAM 容量 | **不管** | 真机批次 1GB（893.94MB）。官方 DTS 引 `ipq6018-512m.dtsi` 仅调整 Q6 无线 DSP 预留区 `q6_region`，**不限制 DDR 容量**；上游提交标注 512MiB 属另一批次。不为内存容量改 dtsi / memory 节点。 |
| 软件分区（rootfs/overlay） | 由 eMMC 分区表决定 | **实测修正**：immortalwrt master 的 `TARGET_ROOTFS_PARTSIZE` 依赖已改为 `USES_ROOTFS_PART \|\| TARGET_ROOTFS_EXT4FS`，本机型（emmc + FitImage + append-rootfs）纯 squashfs 下该符号不可见，`=2048` 被 defconfig 丢弃，已从 `Config/ax1800pro-base.txt` 移除。可写空间由刷入的 eMMC 分区表决定，需扩容时另做分区/挂载方案。 |
| eMMC 容量 | **不管** | 闪存为 64GB/128GB eMMC（非 NAND），物理空间富余；不为闪存容量做分区表 / 镜像布局适配。 |

配套 FS 口径（现行基线，随 2G 分区一起保留）：`CONFIG_TARGET_ROOTFS_SQUASHFS=y`、`CONFIG_TARGET_ROOTFS_EXT4FS=n`（rootfs 只读 squashfs，overlay 走可写层）。

## 官方 master 板级配置快照（jdcloud_re-ss-01）

- **定位**：target `qualcommax` / subtarget `ipq60xx`，SOC `ipq6000`，ARCH aarch64 / cortex-a53，内核 `KERNEL_PATCHVER=6.18`。
- **Device**（`image/ipq60xx.mk`）：`Device/FitImage`，未调 `Device/EmmcImage`；`BLOCKSIZE=64k`，**`KERNEL_SIZE=6144k`（6M 内核槽）**；`DEVICE_DTS_CONFIG=config@cp03-c2`；`DEVICE_PACKAGES=ipq-wifi-jdcloud_re-ss-01`（板级 BDF）。
- **DTS** `target/linux/qualcommax/dts/ipq6000-re-ss-01.dts`：
  - include `ipq6018.dtsi` + `ipq6018-512m.dtsi` + `ipq6018-ess.dtsi`
  - `model="JDCloud RE-SS-01"`，`compatible="jdcloud,re-ss-01", "qcom,ipq6018"`
  - 网口别名：eth1=swport2(lan1) eth2=swport3(lan2) eth3=swport4(lan3) eth4=swport5(wan)；`label-mac-device=swport2`；serial0=uart3
  - LED 别名：boot/failsafe=红，running=绿，upgrade=蓝；板载灯 红 tlmm37 / 蓝 tlmm35 / 绿 tlmm50（active high）
  - 按键：WPS tlmm8、reset tlmm9（active low）
  - MDIO：qca8075-package@0，phy1–4 @1–4，reset tlmm75
  - switch：port0 internal 连 edma（1000M 固定链路）；port2 lan1 / port3 lan2 / port4 lan3 / port5 wan，psgmii + uniphy0 ch1–4
  - WiFi：`qcom,calibration-variant="JDC-RE-SS-01"`，`qcom,ath11k-fw-memory-mode=<1>`
  - USB3 host；sdhc 8bit HS200 eMMC non-removable；uniphy0 okay；rpm disabled；`gpio-reserved-ranges=<20 1>`
- **板级 base-files**：
  - 网络（`board.d/02_network`）：`lan="lan1 lan2 lan3"`，`wan="wan"`
  - LED（`board.d/01_leds`）：无 ss-01 专用段，三色状态灯由 DTS 别名驱动，不配网口灯
  - 校准（`hotplug.d/firmware/11-ath11k-caldata`）：`caldata_extract_mmc "0:ART" 0x1000 0x10000`（eMMC ART 分区），无 MAC 改写、不移除 regdomain
- **target 默认包**（`qualcommax/Makefile`）：kmod-usb3 / dwc3 / dwc3-qcom、leds-gpio、gpio-button-hotplug、kmod-ath11k-ahb、wpad-openssl、uboot-envtools、losetup、automount、cpufreq。
- **内核**：EDMA、ESS PPE、IPQ6018 GPIO/PWM、CPR 稳压、SMD RPM；**无 NSS**（`# CONFIG_IPQ_NSSCC_QCA8K is not set`），开源 ath11k-ahb 栈。
- **无线固件**：上游标准 `ath11k-firmware-ipq6018`（快照 2024.10.14 版）。

## 现行精简仓 vs 官方上游 关键差异

| 项 | 官方上游 | 现行精简仓 |
|---|---|---|
| 内核槽 | 6144k（6M） | 12288k（12M），超限 `exit 1` 硬失败 |
| 无线固件 | `ath11k-firmware-ipq6018`（上游 2024.10） | DD-WRT 2.12-01460（q6_fw.b03=2909712） |
| rootfs 分区 | eMMC 分区表 | **不再用 PARTSIZE 钉 2G**（该符号在本配置下不可见） |
| 底座 | immortalwrt master 6.18 主线 | **已切 immortalwrt master 6.18**（原 VIKINGYFY/owrt 6.18.60） |
| 额外工具 | 上游默认 | ip-full 替 ip-tiny、dnsmasq-full、coreutils-base64、openssl-util、ucode-mod-math、flock、ca-bundle 等 |
| 主题 | 上游 argon | Argon v3.2.1（本地 `package/luci-theme-argon`，master@18aebbe）+ MaoFan 仪表盘三件；bootstrap 仅作回退 |
| NSS / 无线栈 | 无 NSS，ath11k-ahb | 一致：无 NSS，ath11k-ahb |

## 首轮 immortalwrt 编译待复核

- [x] 四张 kmod 基准表按实测回填：`target_kmod` 486 / `target_builtin` 212 / `target_module` 657；`kmod-cut-extra` 经比对无需改动（48613076059、48667142844 两轮实测）
- [ ] `files/etc/apk/repositories.d/customfeeds.list` 的 SDK 段（现 `25.12`）与架构段（`aarch64_cortex-a53`）对照 immortalwrt master 实测 `DISTRIB_ARCH` / apk 分支段复核，认不到包则需调整
- [x] 本地包与 immortalwrt luci feed 的 ucode / rpcd 接口兼容：maofan 主题外壳已撤下，改为 Argon v3.2.1（标准 `luci.mk` 包）；maofan 仪表盘三件（app / data / stun）保持裸 `package.mk`，实测可编译运行
- [ ] 无线固件落地版本（`build_dir/.../lib/firmware/IPQ6018`）实测确认沿上游默认 `ath11k-firmware-ipq6018`，未回退到第三方 DD-WRT 固件
- [x] 12M 内核槽补丁已落位（ipq60xx.mk 5 处 12288k，实测内核 6864 KiB 未超）；rootfs 可用空间由 eMMC 分区表决定，无需 `TARGET_ROOTFS_PARTSIZE`
