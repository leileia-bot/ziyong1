# kmod 隐式依赖与 .ko 对账体系（新库基准）

> 适用机型：京东云亚瑟 AX1800 Pro（`qualcommax/ipq60xx/jdcloud_re-ss-01`）
> 源码：`immortalwrt/immortalwrt` `master`（非 NSS），内核随源码浮动。
> 本文件把老库 L0 沉淀的「包级 / 符号级」两层依赖对账口径、四张基准表、九个脚本的分工固定下来，作为后续校准与排障的基准。

## 1. 两层隐式依赖

kmod 依赖分两层，包级脚本看不到符号级边，必须分别兜：

| 层 | 依据 | 看得见什么 | 兜什么底 | 对应脚本 |
|---|---|---|---|---|
| **包级（显式 DEPENDS）** | 各 `KernelPackage/*.mk` 的 `DEPENDS` + `AddDepends` 宏 | 包 A 声明依赖包 B 的显式边 | 砍包后保留包运行时缺依赖 .ko | `kmod-closure.py`、`kmod-screen.py` |
| **符号级（隐式符号）** | 真实 `.ko` 的未定义符号（UND）→ `Module.symvers` 导出方 | 包级抓不到的内核符号引用边 | 砍掉某模块后，保留 .ko 运行时缺符号 | `kmod-symbol-audit.py` |

符号级分类（`kmod-symbol-audit.py`）：

- `builtin`：符号由 vmlinux 内建导出，一直在，安全。
- `module`：符号由某独立 .ko 导出，且该 .ko 在产物集内，正常。
- `dropped`：导出方模块不在产物集（疑似被剔/丢失），重点排查。
- `unresolved`：symvers 查不到导出方（外部库 / 编译器符号 / 真缺模块，人工区分）。
  - 限制：unresolved 仅在 Module.symvers 已有覆盖范围内可信；无线栈（cfg80211/mac80211/ath11k）导出符号若没被抓取，跨驱动引用会被误报 unresolved，不能直接判缺；dropped 结论不受此影响。

## 2. 四张基准表（`Config/`）

基准表是「标准答案」，脚本不自动增删；要调清单先改表再重编。

| 表 | 口径 | 条目数 | 复核状态 |
|---|---|---|---|
| `target_kmod.txt` | kmod 包名全集候选（`kmod-xxx`），包名层强校验 + allmods 展开源 | 486 | ✅ run 48613076059 实测回填（6.18.66：+`kmod-fs-ntfs`、+`kmod-nft-fullcone`） |
| `target_builtin.txt` | 内建层 `=y`：模块名去 `.ko` 后缀（编进内核，无独立 .ko） | 212 | ✅ 实测 `modules.builtin` 212 条，diff 为空 |
| `target_module.txt` | 独立层 `=m`：`.ko` 文件名（含后缀，生成独立 .ko 进离线包） | 657 | ✅ run 48613076059 实测回填（+`ntfs.ko`、+`nft_fullcone.ko`）；与 builtin 集零重叠 |
| `kmod-cut-extra.txt` | 本机无硬件驱动精确剔除名单 | 230 | ✅ 与 L0 一致 |

### 表间边界

- 内建模块编进内核、无独立 .ko，所以 builtin / module 两张表分开核对。
- 包名对上但 ko 没编出来（内核开关关闭）的情况，由 module / builtin 层兜住。
- `target_kmod.txt`（486）与 YES 实测选中集（486 = 85 `=y` + 401 `=m`）当前完全重合；NO 变体是它的子集，差异部分按 `EXEMPT_PKGS` / `EXEMPT_BUILTIN` / `EXEMPT_KO` 三张豁免表忽略（双向忽略：既不算缺失也不算多余）。

## 3. 九个脚本（`Scripts/`）

| 脚本 | 职责 | 输入 | 输出 / 动作 | 自动流程 |
|---|---|---|---|---|
| `kmod-allmods.py` | 把候选表中源码 mk 实际定义、尚未内建的 kmod 写成 `=m` 进离线包；已 `=y`/`=m` 不动；mk 查不到定义的跳过 | `.config`、`target_kmod.txt` | 回写 `.config` | ✅ WRT-CORE 调用 |
| `kmod-closure.py` | 包级闭环 v2：先以保护清单为根救回依赖链（加回 `=y`），再剔没人引用的孤儿包，迭代到不动点 | `.config` | 回写 `.config` | ✅ WRT-CORE 调用 |
| `kmod-screen.py` | 包级正反向依赖图筛查：建图 → 保护根正向闭包标必留 → 反向校验；分必留 / 可剔 / 存疑（存疑一律保留） | 全部 KernelPackage DEPENDS | 只读报表（`--apply` 才回写） | ⏸ 离线复核 |
| `kmod-audit.py` | 三路 .ko 清单对账：A 源码树 / B 安装树 / C 产物树；按 basename 去重，报交集差集 | `ko.A/B/C.list`、`ko.list` | `audit/ko-audit.txt` | ✅ WRT-CORE 调用 |
| `kmod-exports.py` | 落表反提：从产物集 .ko 用 readelf 提本模块定义型 GLOBAL 导出符号，并入 `Module.symvers`；外置 backports 模块（cfg80211/mac80211/ath11k/qmi_helpers/michael-mic/compat）导出符号未必落进可汇总的 symvers，由此补齐；同 basename 多副本取符号并集，避开 strip 副本 | `ko.list` | 补充 symvers 行并入 `Module.symvers` | ✅ WRT-CORE 调用 |
| `kmod-verify.py` | 三表强校验（离线 .mk 反推口径）：包名层 / 内建层 / 独立层，按 `.mk` FILES 反推 ko 名与基准表差分；多余 + / 缺失 -；不一致退出 1 | `.config`、`.mk` FILES、三张基准表 | 校验报表 | ⏸ 离线复核 |
| `kmod-verify-artifacts.py` | 三表强校验（**产物实测口径，CI 阻断**）：直接对落表采集的 `.config` / `modules.builtin` / `ko.list` 与基准表差分，不依赖 .mk 反推；双向严格，NO 变体豁免 YES 独有无线族；不一致退出 1 | `.config`、`modules.builtin`、`ko.list`、三张基准表 | 不符即 exit 1 阻断发版 | ✅ WRT-CORE 调用 |
| `kmod-symbol-audit.py` | 符号级隐式边对账：扫 .ko 未定义符号，对照 Module.symvers 分四类；写 `audit/symbol-audit.{txt,json}` | `Module.symvers`、`mods.tar.gz`、`ko.list`、`target_kmod.txt` | 符号对账报表 | ⏸ 离线复核 |

### NoWiFi 适配

`closure / screen / verify / verify-artifacts` 四个脚本读环境变量 `KMOD_WIFI`：

- `yes`（默认）：断言无线命根包 `kmod-mac80211 / kmod-cfg80211 / kmod-ath11k / kmod-ath11k-ahb` 必须在。
- `no`：跳过整组无线命根断言（NoWiFi 变体不含无线栈）。

NO 变体的两层豁免（都在 `kmod-verify-artifacts.py`，只覆盖包名层与独立层）：

| 豁免表 | 内容 |
|---|---|
| `EXEMPT_PKGS` | 15 个 YES 独有的 kmod 包（ath / ath11k / mhi / qrtr / qmi / michael-mic / thermal） |
| `EXEMPT_KO` | 14 个对应 `.ko` |

> 内建层**不豁免**：run 47388500672 的 NO 实测 `modules.builtin` 212 条与 YES 完全一致
> （`qcom_q6v5` / `qcom_q6v5_wcss_sec` / `qcom_pil_info` / `mdt_loader` 都在，来自 target 内核配置而非
> ath11k backports），所以这一层保持双向严格。
>
> 豁免语义为「双向忽略」：豁免项既不算缺失也不算多余，避免 NO 里因 defconfig 差异仍存在的件被误报成多余。

## 4. 数据流

编译期（WRT-CORE「落内核符号依赖表」步骤，`!inputs.WRT_TEST` 时执行）：

1. 三路采集 .ko：A = KDIR 源码树，B = `root-*/lib/modules` 安装树，C = staging_dir + bin/targets 产物树。
2. 汇总 `Module.symvers`（KDIR + build_dir 各模块）。
3. 复制 `modules.dep / modules.builtin / modules.builtin.modinfo / modules.symbols / modules.alias` 与 `kernel-config.txt`。
4. `ko.list` = build_dir + staging_dir 全部 .ko（剔 README 占位）；打包 `mods.tar.gz`；按 `modinfo -F depends` 出 `ko-depends.txt`。
5. 调 `kmod-exports.py` 从产物集 .ko 反提本模块导出符号并入 `Module.symvers`（补齐外置 backports 模块未被 symvers 采集的导出边），再 `sort -u`。
6. 调 `kmod-audit.py` 出三路对账。
7. 调 `kmod-verify-artifacts.py` 三表强校验：`.config` 包名层 / `modules.builtin` 内建层 / `ko.list` 独立层与基准表双向差分，不符 exit 1 阻断发版；NO 变体豁免 YES 独有无线族。
8. 产物进 `kmod-deps-<run_id>-<config>` artifact（保留 30 天）。

离线复核（编译结束、取回 artifact 后）：

- 包级：`kmod-screen.py` 出正反向图报表；`kmod-verify.py`（.mk 反推口径）对三张基准表复核。
- 符号级：`kmod-symbol-audit.py <OUT>` 扫符号边；`--strict` 存在 dropped / 高危 unresolved 时退出 1。

## 5. 已复核结论（上轮 run 46205455978，固件 b61c76d）

- `.config` kmod：`=y` 108 包 / `=m` 377 包，合计 485 选中。
- 固件 rootfs 内建 .ko 138 个（=y 包打进固件），集中在 netfilter / 无线栈 / 加密 / 存储 / USB / 调度 / PPP / LED / qca 交换串口。
- `target_builtin.txt` 214 条与实测 `modules.builtin` 214 条完全一致。
- `target_kmod.txt` 545 条覆盖全部 485 选中包，无漏收。
- `target_module.txt` 回填 514 个实测 `=m` 独立 .ko（staging 安装集 652 − 固件 =y 集 138），与 builtin 集零重叠；旧 L0 声音 / 打印 / 背光 / Intel 网卡族残留候选已清。
- 无线命根：cfg80211 / mac80211 / ath11k / ath11k_ahb 均在 =y 集。
- 符号采集缺口（已修）：上轮 `Module.symvers` 中无线栈导出符号 0 条——外置 backports 模块的导出符号没落进可汇总的 symvers，导致 ath11k 对 cfg80211/mac80211、qmi/michael/compat 的引用被误报 unresolved。已由 `kmod-exports.py` 在落表阶段从产物集 .ko 反提导出符号并入 symvers 修复；历史轮回放对账：module 4105→5160，unresolved 1055→0，dropped 仍为 0。

## 6. 待成功轮回填 / 待复核清单

- [x] **回填 `target_module.txt`**：已以上轮 `ko.list` 实测回填 514 个 `=m` .ko，旧 L0 声音 / 打印 / 背光 / Intel 网卡族残留已清（见第 5 节）。
- [x] **符号级对账补无线栈（机制已修，strict 复核通过）**：落表阶段新增 `kmod-exports.py`，从产物集 .ko 反提 cfg80211 / mac80211 / ath11k / qmi_helpers / michael-mic / compat 等外置模块导出符号并入 `Module.symvers`；历史轮回放 unresolved 1055→0、dropped 0。本轮 run 46245055272（内核 6.18.60）按新口径反提并入后跑 `--strict`：产物集/扫描 656，builtin 24115 / module 4162 / dropped 0 / unresolved 0（含噪音 0），EXIT=0。对照旧采集（未反提）：unresolved 250，全在无线族（mac80211 142 / ath11k 68 / ath11k_ahb 38 / cfg80211 1 / ath 1），module 3912；反提后 250 条全部转 module，无新增 dropped。**闭环确认（run 46688767704，@762f6aa，内核 6.18.x）**：产物集/扫描 656，builtin 24121 / module 4162 / dropped 0 / unresolved 0（含噪音 0），`--strict` EXIT=0，符号边闭环通过。
- [x] **三表对本轮产物 diff（run 46245055272，内核 6.18.60）**：包名层选中 485（=y 108 / =m 377）全部在候选 545 内、零漏收；builtin 214/214 一致；module 独立层 514/514 一致（C 652 − B 138）；相对基准表零漂移。
- [x] NoWiFi 变体复核（并发轮 run 46245055272 通过）：ath11k / 无线固件 / 板级剔净，空栈 cfg80211/mac80211/regdb/iw 保留进 manifest，有线、USB、代理链未动。
- [x] `kmod-xdp-sockets-diag`（`xsk_diag.ko`，AF_XDP 套接字 ss 诊断接口，观测件非数据面）：已在 `ax1800pro-base.txt` 钉 `=y`，与 inet-diag / netlink-diag 同属 dae/daed 连接诊断保护链。

## 7. 离线复跑命令

```bash
# 进入解包的 kmod-deps 落表目录（含 Module.symvers / mods.tar.gz / ko.list）
cd <kmoddeps>

# 包级正反向筛查（只读）
python3 <repo>/Scripts/kmod-screen.py

# 三表基准强校验（KMOD_DIR 指向 Config）
KMOD_CFG=.config KMOD_DIR=<repo>/Config KMOD_WIFI=yes \
  python3 <repo>/Scripts/kmod-verify.py

# 符号级隐式边对账（只读）
python3 <repo>/Scripts/kmod-symbol-audit.py .

# 符号级严格模式（dropped / 高危 unresolved 退出 1）
python3 <repo>/Scripts/kmod-symbol-audit.py . --strict
```
