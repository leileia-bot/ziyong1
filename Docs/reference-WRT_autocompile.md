# 参考库调研：jessehoo89/WRT_autocompile

> 调研日期：2026-11-29　仓库：https://github.com/jessehoo89/WRT_autocompile
> 用途：通读后沉淀这套通用 immortalwrt 云编译模板的结构、流程、用法与可借鉴点，避免遗忘后重新扒库。本文件只做客观记录，不等于本库照搬其方案。

## 1. 一句话定位

一套**通用多机型云编译模板**：机型差异用 `ini + config` 声明，编译流程一条线走到底；全量铺 kmod 打离线源。三方插件源自 [kenzok8/small-package](https://github.com/kenzok8/small-package.git)。
与本库同源点：京东云 IPQ60xx 机型同样基于 `VIKINGYFY/immortalwrt`（`owrt` 分支）。

**它没有的东西**（对照本库的 kmod 对账体系）：无 kmod 依赖基准表、无包级正反依赖闭环图、无符号级隐式边对账、无三路 .ko 采集对账；它的 `verify.sh` 只检查 LuCI 插件目录是否装上，不管内核模块依赖。

## 2. 目录结构

```
.github/workflows/          6 个 workflow（见第 3 节）
build.sh                    主编译入口（本地/CI 都调它）
wrt_core/
  compilecfg/*.ini          机型源码 / 分支 / 构建目录 / 配置片段声明
  deconfig/*.config         机型主 .config 片段
  deconfig/fragments/       公共片段：nss / nssppe / docker_deps / proxy
  modules/*.sh              分阶段职责脚本（见第 5 节）
  patches/                   补丁、预置脚本、二进制（lucky 包、主题迁移等）
  update.sh                 模块装载 + 阶段编排主入口
  pre_clone_action.sh       预克隆源码、写 repo_flag
  setup_ci_environment.sh    装编译依赖（要求 Ubuntu 24.04 amd64）
  build_container.sh
  extract_kmod_repo.sh      打包 kmod 离线源（第 6 节）
```

## 3. Workflow 清单与职责

| Workflow | 触发 | 职责 |
|---|---|---|
| `Build WRT` | 手动 `workflow_dispatch`（下拉选机型） | 清磁盘 → checkout → 装环境 → 时区/日期 → pre_clone → 恢复 cache → 刷新 stamp → 机器快照 → `build.sh` → 成功存 cache → 失败传 logs/.config → 上传 firmware artifact（**不发 Release**） |
| `Release WRT` | 手动 | 同 Build，外加：取内核版本 → n1 机型走 `unifreq/openwrt_packit` 打包 → 生成 release body（源码 / Kernel / WIFI 密码 / 插件清单）→ `softprops/action-gh-release` 发版，tag = `日期_机型` |
| `Scheduled Build` | cron `0 0 * * *` + 手动 | matrix 列定时机型，经 `octokit/request-action` 反向 dispatch `release_wrt.yml` |
| `Cleanup Cache` | Build/Release 完成后触发 | 成功且手动触发时，清掉被取代的旧源码缓存（cache family `openwrt-build-v1-`） |
| `Debug single package` | 手动 | 指定 `make target`（如 `package/qca-nss/qca-nss-ecm/compile`）单独编一个包调试 |
| `Delete Old Workflows` | 定时 `0 3 * * *` + 手动 | `Mattraks/delete-workflow-runs` 删旧运行记录，保留 2 天 |

### 编译内通用步骤（Build/Release 一致）

1. **Free Disk Space**：删 android/dotnet/ghc/swift/ghcup/toolcache，`docker system prune`，apt autoremove/clean。
2. **Setup CI**：`setup_ci_environment.sh` 拉 immortalwrt 官方 `init_build_environment.sh`（去掉 full-upgrade），补 dos2unix/libfuse-dev，校验 gcc/g++/clang/go/node/yarn/gh/ccache/upx/padjffs2/po2lmo 在。
3. **Cache**：恢复 `.ccache`、`staging_dir/host`、`staging_dir/toolchain-*`；编译前 `touch` 各 stamp 刷新时间戳；成功才存。
4. **机器快照**：编译前后各打一次 CPU/内存/磁盘/工作目录/ccache/staging/firmware 体积。
5. **失败留证**：`if: failure()` 上传 `action_build/logs` + `.config`，artifact 保留 3 天。

## 4. build.sh 编译主流程

1. **收集机型**：扫描 `compilecfg/*.ini`，同名 `deconfig/<机型>.config` 存在才算支持；无参数进交互选择机型 + normal/debug 模式。
2. **读 ini**：`REPO_URL / REPO_BRANCH / BUILD_DIR / COMMIT_HASH / CONFIG_FRAGMENTS`。
3. **`update.sh` 克隆源码**（模块阶段编排，见第 5 节）。
4. **`apply_config` 套配置**：
   - 拷机型主 `.config`；
   - NSS 片段：机型名含 `nowifi` → `nss-wifi-off.config`，否则 `nss.config`（仅 `ipq60xx/ipq807x` 才套）；
   - 追加 `compile_base.config`；
   - 片段：ini 的 `CONFIG_FRAGMENTS` 逗号分隔优先；未声明则默认 `docker_deps.config` + `proxy.config`。
5. **去 uhttpd 依赖**：选了 `luci-app-quickfile`(nginx) 时，从 luci Makefile 删 `luci-light`(uhttpd) 依赖。
6. `make defconfig` → `make download -j$(nproc*2)` → `make -j$(nproc+1)`。
7. **失败排障 `dump_build_failure`**：不 `-j1 V=s` 全量复现（省 runner 磁盘、防日志截断），直接从 `logs/package/*/*` 挑最新 3 个 txt + 含 error 的 `compile.txt`，tail 40/30 行并写 `::error` annotation。
8. **收产物**：拷 `bin/targets` 下固件到 `firmware/`；调 `extract_kmod_repo.sh` 打 kmod 源；复制 `kmod-repo-*.tar.gz`；`action_build` 模式末尾 `make clean`。

## 5. modules 分层职责（update.sh 固定顺序 source）

| 脚本 | 职责 |
|---|---|
| `network.sh` | 网络相关前置 |
| `repo.sh` | 上游源码拉取、清理、复位 feeds.conf |
| `feeds.sh` | 上游 feeds 工作树生成与 install |
| `custom_feed.sh` | 第三方 feed 同步、注册、路径辅助 |
| `feed_source_fixes.sh` | install_feeds **前**的 feed 工作树修正 |
| `package_source_updates.sh` | install_feeds **前**的软件包源码替换与补齐 |
| `target_fixes.sh` | target / kernel / base system 源码修正 |
| `default_settings.sh` | 系统默认设置、主题依赖、Wi-Fi 初始化修正 |
| `luci_fixes.sh` | LuCI 展示、菜单、前端相关修正 |
| `service_fixes.sh` | 服务包与运行时默认配置修正 |
| `passwall_fixes.sh` | passwall / smartdns 链路修正 |
| `docker.sh` | docker 栈组件 Makefile 定位与补齐（最大模块 935 行） |
| `cups.sh` | 打印服务相关 |
| `verify.sh` | 构建树一致性检查：只验第三方 LuCI 插件目录在不在（adguardhome/mosdns/netwiz/geodata/easytier/passwall/nikki/mihomo-meta/emmc-health），**不验 kmod 依赖** |
| `custom_local.sh` | **本仓库独有**修正集合，merge 上游不会被覆盖；含 gettext-full 1.0 缺 `stdcountof.h` 时回退 0.24.2 的锚点 |

> 阶段顺序不可乱：feeds install 前后依赖的目录不同。

## 6. kmod 离线源打包（extract_kmod_repo.sh）

- **体系：opkg / ipk**（`Packages` / `Packages.gz` / `Packages.manifest` / `index.json` + `usign` 签名）。**注意：本库是 APK 体系（`.apk` + `packages.adb`），两者包格式与索引不通用，脚本不能直接搬。**
- 流程：复制 `kmod-*.ipk` → jq/awk 按 `kmod-` 前缀过滤 index.json/Packages/Packages.manifest → `gzip` 出 `Packages.gz` → 复制 `key-build.pub` 并用 `staging_dir/host/bin/usign` 签 `Packages.sig` → 打 `kmod-repo-YYYYMMDD-HHMM.tar.gz`。
- 路径硬编码 `qualcommax/ipq60xx`，只适配 IPQ60xx。
- README 口径：带 `_kmod` 后缀的选项 `CONFIG_ALL_KMODS=y` 全量编目标平台 kmod 并出源。
  - ⚠️ **本库源码线调研结论：`CONFIG_ALL_KMODS` 这个 Kconfig 不存在（GitHub 代码搜索 0 命中、编译日志 0 命中），属无效开关。** 本库走的是 `target_kmod.txt` 名单 + `kmod-allmods.py` 把候选写成 `=m` 的方案，不要在新库配置里写 `CONFIG_ALL_KMODS=y`。

## 7. 机型配置两段式

### ini（`compilecfg/<机型>.ini`）

```ini
REPO_URL=https://github.com/VIKINGYFY/immortalwrt.git
REPO_BRANCH=owrt
BUILD_DIR=imm-nss
CONFIG_FRAGMENTS=nssppe,docker_deps,proxy
# COMMIT_HASH=none   # 可固定源码 commit
```

### config（`deconfig/<机型>.config`）

标准 OpenWrt `.config` 片段：目标平台 / 设备树 / `DEVICE_PACKAGES` / kmod 与服务包选择。示例 `jdcloud_ipq60xx` 同时声明 `jdcloud_re-ss-01`(亚瑟) / `re-cs-02`(雅典娜) / `re-cs-07`(太乙) / `redmi_ax5-jdcloud` 多设备。

### nowifi 模式

- 判定：机型名含 `nowifi`；仅高通 NSS 平台。
- 原理：跳过 `nss.config`，改套 `nss-wifi-off.config`；保留 NSS 核心驱动（offload/加速），八层关无线：内核子系统 → NSS 卸载 → ath 驱动 → 固件 → 用户态工具 → 脚本 → ucode → LuCI 界面。
- 新建 nowifi 选项：建同名 `.ini` + `.config`，`build.sh` 自动识别关键字。

### 覆盖机型（README）

京东云 雅典娜(02)/亚瑟(01)/太乙(07)/AX5(JDC)/百里；阿里 AP8220；领势 MX4200v1/v2/MX4300；奇虎 360v6；红米 AX5/AX6/AX6000；CMCC RAX3000M；斐讯 N1；兆能 M2；Gemtek W1701K；X64。

## 8. 刷机通道约束（README 顶部，踩坑教训）

| 通道 | 只接受 | 进入方式 |
|---|---|---|
| U-Boot 网页 | `.ubi`（factory/nand-factory） | 断电按住 RESET 上电，网线接 **LAN**，电脑设 `192.168.1.2/24`，访问 `http://192.168.1.1` |
| LuCI | `.bin`（sysupgrade） | 系统内「备份/刷写」或 `sysupgrade -n` |

- `factory.ubi` 只能 U-Boot 网页刷；LuCI 上传会写坏分区（只能 U-Boot 救回）。`sysupgrade.bin` 在 U-Boot 上传无效。
- ipq60xx：紧挨 RESET 的 WAN 口进不去 U-Boot 网页；原机 256MB 内存时 U-Boot 上传上限约 95MB。
- 小分区镜像可刷大分区（UBI 首启自动扩容 `rootfs_data`）；**大分区镜像刷小分区必砖**。

## 9. 与本库（jdcloud_ax1800-pro-kmod）对比

### 可借鉴

- **Workflow 骨架**：清磁盘、cache 恢复/刷新 stamp、编译前后机器快照、失败留 logs/.config、Release body 自动生成（源码/内核版本/插件清单）。
- **职责分层**：源码/feeds/包源码/target/LuCI/服务/第三方 feed 分模块，阶段顺序固化。
- **失败日志导出思路**：并行构建失败不 `-j1` 复现，直接挑最新失败包日志 + annotation，省磁盘防截断。
- **机型两段式配置**：ini 管源码/分支/片段，config 管包选择；新增机型只加一对文件。

### 不可照搬

- **包体系**：它 opkg/ipk，本库 APK（`.apk` + `.adb`），离线源打包脚本与索引格式不通用。
- **`CONFIG_ALL_KMODS=y`**：本源码线无效开关，已被本库名单 + allmods 方案取代。
- **插件链路补丁**：passwall/smartdns/adguardhome/mosdns/docker/cups 等修复面向带插件固件；本库零插件口径，不引入。
- **它的 kmod 对账是空白**：不要误以为模板里有依赖/符号校验。

### 定位差异（一句话）

模板那条路适合「先出固件、多机型复用、全量铺包」；本库这套对账适合「单机型底座、精裁 kmod、可复现防误剔」。新平台起步先搬模板骨架跑通固件，走到精裁阶段再回本库这套闭环/对账。

## 10. 关键事实速查

- 同源源码：`VIKINGYFY/immortalwrt`，`owrt` 分支（`_kmod` 选项 ini 用 `main`）。
- CI 基线：Ubuntu 24.04 amd64；cache family `openwrt-build-v1-`。
- Release tag：`BUILD_DATE(yy.mm.dd_HH.MM.SS)_<机型>`。
- kmod 源产物：`kmod-repo-YYYYMMDD-HHMM.tar.gz`，opkg 索引 + usign 签名。
- 本库对应物：`Tools/pack-repo.sh`（APK 离线仓分层打包）、`Scripts/kmod-*.py`（对账六脚本）、`Config/target_*.txt`（基准表）。
