#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kmod-verify-artifacts.py — 编译产物实测清单三表强校验（CI 阻断用）。

与 kmod-verify.py 的区别：本脚本不依赖 .mk FILES 静态反推，直接对落表阶段
采集的实测产物清单做差分：
  - 包名层：.config 选中的 kmod 包名          ↔ target_kmod.txt
  - 内建层：产物 modules.builtin（剥 .ko）    ↔ target_builtin.txt
  - 独立层：产物 ko.list 的 .ko 文件名        ↔ target_module.txt

不符即报错终止（exit 1），逐条列出 + 多余（当前有、基准无）/ - 缺失（基准有、当前无）。

环境变量：
  KMOD_CFG    .config 路径（包名层）
  KMOD_OUT    kmoddeps 落表目录（含 modules.builtin / ko.list）
  KMOD_DIR    基准表目录（Config/）
  KMOD_WIFI   yes / no；no 变体豁免 YES 独有的无线族包与 .ko

口径：基准为 YES/NO 并集；NO 变体先把无线族从期望基准中剔除再双向比对。
"""
import os, re, sys, glob

CFG = os.environ.get('KMOD_CFG', '.config')
OUT = os.environ.get('KMOD_OUT', 'upload/kmoddeps')
CONF_DIR = os.environ.get('KMOD_DIR', 'Config')
WIFI_MODE = os.environ.get('KMOD_WIFI', 'yes')
ONLY = os.environ.get('KMOD_ONLY', 'all')  # all / pkg

# NO 变体豁免：YES 独有的无线 / MHI / qrtr / qmi / michael-mic / thermal 族
EXEMPT_PKGS = {
    'kmod-ath', 'kmod-ath11k', 'kmod-ath11k-ahb', 'kmod-crypto-michael-mic',
    'kmod-mhi-bus', 'kmod-mhi-net', 'kmod-mhi-pci-generic',
    'kmod-mhi-wwan-ctrl', 'kmod-mhi-wwan-mbim', 'kmod-qcom-qmi-helpers',
    'kmod-qrtr', 'kmod-qrtr-mhi', 'kmod-qrtr-smd', 'kmod-qrtr-tun', 'kmod-thermal',
}
EXEMPT_KO = {
    'ath.ko', 'ath11k.ko', 'ath11k_ahb.ko', 'mhi.ko', 'mhi_net.ko',
    'mhi_pci_generic.ko', 'mhi_wwan_ctrl.ko', 'mhi_wwan_mbim.ko',
    'michael_mic.ko', 'qmi_helpers.ko', 'qrtr-mhi.ko', 'qrtr-smd.ko',
    'qrtr-tun.ko', 'qrtr.ko',
}
# 内建层不额外豁免：run 47388500672 的 NO 产物实测 modules.builtin 212 条与 YES 完全一致
# （qcom_q6v5 / qcom_q6v5_wcss_sec / qcom_pil_info / mdt_loader 都在，来自 target 内核配置而非
# ath11k backports），所以内建层可以保持双向严格，不给自己留后门。


def read_baseline(fname):
    path = os.path.join(CONF_DIR, fname)
    if not os.path.exists(path):
        return set()
    return {l.strip() for l in open(path, errors='ignore') if l.strip() and not l.startswith('#')}


def load_cfg_pkgs():
    sel = {}
    if not os.path.exists(CFG):
        return sel
    for ln in open(CFG, errors='ignore'):
        m = re.match(r'^CONFIG_PACKAGE_([A-Za-z0-9_.+-]+)=([ym])$', ln.strip())
        if m:
            sel[m.group(1)] = m.group(2)
    return {k: v for k, v in sel.items() if k.startswith('kmod-')}


def read_lines(path, strip_ko=False):
    if not os.path.exists(path):
        return set()
    out = set()
    for ln in open(path, errors='ignore'):
        s = ln.strip()
        if not s:
            continue
        if strip_ko and s.endswith('.ko'):
            s = s[:-3]
        out.add(s)
    return out


def diff(name, baseline, current, ignore=frozenset()):
    # 豁免项两边都不算：既不算缺失，也不算多余。
    # 只从基准里减掉是不够的——若该件在 NO 里因为内核/defconfig 差异仍然存在，
    # 会被当成「多余」误阻断，而它本来就在可变范围内。
    extra = sorted(current - baseline - ignore)
    missing = sorted(baseline - current - ignore)
    print(f'--- {name}：基准 {len(baseline)} / 当前 {len(current)}')
    if extra:
        print(f'  + 多余（当前有、基准无）{len(extra)}:')
        for x in extra:
            print(f'    + {x}')
    if missing:
        print(f'  - 缺失（基准有、当前无）{len(missing)}:')
        for x in missing:
            print(f'    - {x}')
    if not extra and not missing:
        print('  ✅ 一致')
    return extra, missing


def main():
    exempt = WIFI_MODE == 'no'
    base_pkg = read_baseline('target_kmod.txt')
    base_builtin = read_baseline('target_builtin.txt')
    base_module = read_baseline('target_module.txt')

    ign_pkg = EXEMPT_PKGS if exempt else frozenset()
    ign_builtin = {k[:-3] if k.endswith('.ko') else k for k in EXEMPT_KO} if exempt else frozenset()
    ign_module = EXEMPT_KO if exempt else frozenset()

    if exempt:
        base_pkg -= EXEMPT_PKGS
        base_builtin -= ign_builtin
        base_module -= EXEMPT_KO

    failures = []

    # 包名层（.config 实测选中）
    cur_pkg = set(load_cfg_pkgs())
    e, m = diff('包名层 kmod', base_pkg, cur_pkg, ign_pkg)
    failures += [f'pkg:{x}' for x in e] + [f'pkg:{x}' for x in m]

    # 内建层（产物 modules.builtin，剥 .ko）
    if ONLY != 'pkg':
        cur_builtin = read_lines(os.path.join(OUT, 'modules.builtin'), strip_ko=True)
        if base_builtin:
            e, m = diff('内建层 (=y)', base_builtin, cur_builtin, ign_builtin)
            failures += [f'builtin:{x}' for x in e] + [f'builtin:{x}' for x in m]
        else:
            print('内建层基准 target_builtin.txt 待回填，跳过。')

        # 独立层（产物 ko.list basename）
        cur_module = set()
        ko_list = os.path.join(OUT, 'ko.list')
        if os.path.exists(ko_list):
            for ln in open(ko_list, errors='ignore'):
                b = os.path.basename(ln.strip())
                if b:
                    cur_module.add(b)
        if base_module:
            e, m = diff('独立层 (=m .ko)', base_module, cur_module, ign_module)
            failures += [f'module:{x}' for x in e] + [f'module:{x}' for x in m]
        else:
            print('独立层基准 target_module.txt 待回填，跳过。')
    else:
        print('KMOD_ONLY=pkg：跳过内建 / 独立产物层（落表阶段再全量对账）。')

    if failures:
        print(f'\n校验失败: 共 {len(failures)} 处不一致')
        sys.exit(1)

    print('\n校验通过：产物清单与已回填基准全部一致（豁免层已跳过）。')


if __name__ == '__main__':
    main()
