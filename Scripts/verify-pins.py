#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify-pins.py — 显式钉选包的两层落地校验。

背景：kmod 三表只覆盖 kmod-* 包名；用户态包写进 Config 碎片后若被 defconfig
静默丢弃（包名不存在、@KERNEL_xxx 依赖不满足等），.config 里连 "is not set"
都不会留痕，任何环节都发现不了。本脚本把「碎片里显式 =y 的包」当契约，分两处对账：

  --stage cfg       紧接配置定型之后：每个 pin 必须在 .config 里仍是 =y
  --stage manifest  产物落地之后：每个 pin 必须出现在固件 manifest 里

不符即 exit 1。

用法（runner，cwd=./wrt）：
  python3 Scripts/verify-pins.py --stage cfg
  python3 Scripts/verify-pins.py --stage manifest

环境变量：
  KMOD_DIR      Config 目录（默认 Config）
  WRT_CONFIG    变体名（ax1800pro-wifi-yes / -no）
  KMOD_CFG      .config 路径（stage=cfg）
  KMOD_MANIFEST manifest 路径（stage=manifest；留空则自动 find bin/targets）
"""
import os, re, sys, glob

STAGE = sys.argv[sys.argv.index('--stage') + 1] if '--stage' in sys.argv else 'cfg'

CONF_DIR = os.environ.get('KMOD_DIR', 'Config')
VARIANT = os.environ.get('WRT_CONFIG', '')
CFG = os.environ.get('KMOD_CFG', '.config')
MANIFEST = os.environ.get('KMOD_MANIFEST', '')

PIN_RE = re.compile(r'^CONFIG_PACKAGE_([A-Za-z0-9_.+-]+)=y$')


def load_pins():
    """base + 变体碎片里的显式 =y，按出现顺序去重。"""
    pins = []
    seen = set()
    for name in ['ax1800pro-base.txt', f'{VARIANT}.txt']:
        path = os.path.join(CONF_DIR, name)
        if not os.path.exists(path):
            continue
        for ln in open(path, errors='ignore'):
            m = PIN_RE.match(ln.strip())
            if m and m.group(1) not in seen:
                seen.add(m.group(1))
                pins.append(m.group(1))
    return pins


def cfg_selected():
    sel = set()
    if not os.path.exists(CFG):
        return sel
    for ln in open(CFG, errors='ignore'):
        m = PIN_RE.match(ln.strip())
        if m:
            sel.add(m.group(1))
    return sel


def manifest_pkgs():
    path = MANIFEST
    if not path:
        cand = sorted(glob.glob('bin/targets/*/*/*.manifest'))
        if not cand:
            return None, None
        path = cand[0]
    pkgs = set()
    for ln in open(path, errors='ignore'):
        name = ln.split(' - ')[0].strip()
        if name:
            pkgs.add(name)
    return path, pkgs


def main():
    pins = load_pins()
    if not pins:
        print(f'未读到 pin（{CONF_DIR}/ax1800pro-base.txt + {VARIANT}.txt 为空？）', file=sys.stderr)
        sys.exit(1)

    if STAGE == 'cfg':
        have = cfg_selected()
        where = CFG
    else:
        where, have = manifest_pkgs()
        if have is None:
            print('失败: 找不到固件 manifest（bin/targets/*/*/*.manifest）', file=sys.stderr)
            sys.exit(1)

    missing = [p for p in pins if p not in have]
    print(f'显式 pin {len(pins)} 个；对账对象 {where}')
    if missing:
        print(f'失败: {len(missing)} 个 pin 未落地（被静默丢弃）:')
        for p in missing:
            print(f'  - {p}')
        sys.exit(1)
    print(f'OK: {len(pins)} 个 pin 全部在 {STAGE} 层落地')


if __name__ == '__main__':
    main()
