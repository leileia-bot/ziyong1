#!/usr/bin/env python3
"""全量内核模块入离线包（=m）。

职责单一：把校准表 target_kmod.txt 中、源码 mk 实际定义、尚未内建(=y) 的 kmod
写成 =m 独立模块包，供 Collect 收进 U 盘离线包。

排除不在这里做：cut-extra / blacklist / trim 族 / NIC 族仍由 WRT-CORE.yml 现有
函数在本脚本之后统一压成 not set；No 变体的无线族在本脚本跳过（不写 =m）。

- 已 =y 内建的保留不动；已 =m 的不动。
- 源码 mk 里查不到定义的包跳过（避免写无效 Kconfig）。
"""
import re, glob, os, sys

cfg = '.config'
WIFI = os.environ.get('KMOD_WIFI', 'yes')
# 多个 glob 冒号分隔；覆盖内核模块目录、mac80211 无线栈与平台包 Makefile（与 closure/verify 同口径）
MK_GLOBS = os.environ.get(
    'KMOD_MK_GLOB',
    ':'.join([
        'package/kernel/linux/modules/*.mk',
        'package/kernel/mac80211/*.mk',
        'package/kernel/mac80211/Makefile',
        'package/kernel/*/Makefile',
    ]),
)

# --- 读 .config 选中态（y/m 都算选中）---
sel = {}
for ln in open(cfg, errors='ignore'):
    m = re.match(r'^CONFIG_PACKAGE_([A-Za-z0-9_.+-]+)=([ym])$', ln.strip())
    if m:
        sel[m.group(1)] = m.group(2)

# --- 源码 mk 实际定义的 kmod 包名 ---
defined = set()
for g in MK_GLOBS.split(':'):
    for f in glob.glob(g):
        txt = open(f, errors='ignore').read()
        for blk in re.split(r'\n(?=define KernelPackage)', txt):
            m = re.match(r'define KernelPackage/([A-Za-z0-9_.+-]+)', blk)
            if m:
                defined.add('kmod-' + m.group(1))

# --- 候选校准表 ---
cand = []
for ln in open('../Config/target_kmod.txt', errors='ignore'):
    ln = ln.strip()
    if ln and not ln.startswith('#'):
        cand.append(ln)

# No 变体无线/总线族：不写 =m（No 碎片已显式 n，这里再拦一道）
WIFI_KMOD = re.compile(
    r'^kmod-(ath|ath10k|ath11k|ath12k|cfg80211|mac80211|iwlwifi|'
    r'mwifiex|rsi91x|qrtr|mhi|wifi)'
)

written, keep_y, keep_m, unknown, wifi_skip = [], [], [], [], []
lines = open(cfg, errors='ignore').read().splitlines()

for p in cand:
    if p not in defined:
        unknown.append(p)
        continue
    # No 变体无线/总线族优先跳过（无论当前 y/m 都不写 =m）
    if WIFI == 'no' and WIFI_KMOD.match(p):
        wifi_skip.append(p)
        continue
    if p in sel:
        if sel[p] == 'y':
            keep_y.append(p)
        else:
            keep_m.append(p)
        continue
    written.append(p)

def set_m(name):
    global lines
    pat = rf'^# CONFIG_PACKAGE_{re.escape(name)} is not set$'
    if any(re.match(pat, l) for l in lines):
        lines = [re.sub(pat, f'CONFIG_PACKAGE_{name}=m', l) for l in lines]
    else:
        lines.append(f'CONFIG_PACKAGE_{name}=m')

for p in written:
    set_m(p)

open(cfg, 'w').write('\n'.join(lines) + '\n')

print(f"候选表 {len(cand)} 个；源码已定义 {len(defined)} 个")
print(f"  保留内建 =y : {len(keep_y)}")
print(f"  已是 =m     : {len(keep_m)}")
print(f"  新写 =m     : {len(written)}")
print(f"  No 跳过无线 : {len(wifi_skip)}")
print(f"  源码未定义(跳过): {len(unknown)}")
if unknown:
    print("  未定义样例:", ' '.join(unknown[:10]))
