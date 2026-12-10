#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kmod-exports.py — 编译期落表：从产物集 .ko 反提本模块导出符号，补全 Module.symvers。

背景：外置 backports 模块（cfg80211 / mac80211 / ath11k / qmi_helpers /
michael-mic / compat 等）编译时，导出符号未必落进可被落表步骤汇总的 Module.symvers；
符号对账脚本只认 symvers 的导出方，缺这部分会把跨驱动引用误报 unresolved。
本脚本直接扫产物集 .ko 的定义型 GLOBAL 符号（readelf），生成与 Module.symvers
同口径的补充行，并入内核符号表，弥补外置模块符号采集缺口。

口径：
  - 导出符号 = readelf 符号表中 Bind=GLOBAL、Type=FUNC/OBJECT、Ndx≠UND 的定义符号。
  - 导出方列写模块 basename（去 .ko 后缀），与上游 symvers 第 3 列路径的 basename
    对齐；对账脚本按 basename+.ko 匹配产物集。
  - 同一符号被多模块导出时先到先得；.ko 按 ko.list basename 去重，避免重复扫副本。
  - 模块内部 GLOBAL 辅助函数也会被列出，但对账只对“引用方 UND 符号”查导出方，
    多余导出条目不产生误报。

用法（编译期，cwd=落表目录）：
  python3 Scripts/kmod-exports.py [ko.list]      # 补充行打到 stdout
环境变量：
  KO_LIST=ko.list   产物集 .ko 路径清单
  SYM_OUT=-         补充行输出文件（默认 stdout）
"""
import os
import re
import sys
import subprocess

# 段符号 / 表符号 / 编译器生成符号 / 模块自描述符号，不是真正对外导出的内核符号。
NOISE = re.compile(
    r'^(\$|__section_|__start_|__stop_|__crc_|__kstrtab|__ksymtab|__kptr|'
    r'__initdata|__bss|__data|__rodata|__text|__aeabi|__clz|__ctz|__popcount|'
    r'__this_module|_GLOBAL_OFFSET_TABLE_)')


def clean_sym(name):
    """去掉符号名尾部的 [索引]/版本@，返回干净符号名。"""
    name = name.split('[')[0].strip()
    return re.sub(r'@\S*$', '', name).strip()


def exported_symbols(ko_path):
    """readelf 取本模块定义型 GLOBAL 导出符号集合。"""
    out = set()
    try:
        r = subprocess.run(['readelf', '-sW', ko_path], capture_output=True,
                           text=True, timeout=30)
    except Exception:
        return out
    for ln in r.stdout.splitlines():
        c = ln.split()
        if len(c) < 8 or c[0].startswith('Symbol') or c[0] == 'Num:':
            continue
        # Num Value Size Type Bind Vis Ndx Name
        typ, bind, ndx, name = c[3], c[4], c[6], c[7]
        if ndx == 'UND' or bind != 'GLOBAL':
            continue
        if typ not in ('FUNC', 'OBJECT'):
            continue
        sym = clean_sym(name)
        if sym and not NOISE.match(sym):
            out.add(sym)
    return out


def main():
    ko_list = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('KO_LIST', 'ko.list')
    sym_out = os.environ.get('SYM_OUT', '-')

    # 同一 .ko 在编译原件 / staging / .pkgdir / 打包副本里有多份；安装与打包副本
    # 常被 strip 掉符号表（只剩模块自描述符号），按 basename 聚合全部副本，导出
    # 符号取并集，由未 strip 的那份补齐。
    copies = {}
    if os.path.exists(ko_list):
        for ln in open(ko_list, errors='ignore'):
            ln = ln.strip()
            if not ln:
                continue
            copies.setdefault(os.path.basename(ln), []).append(ln)

    mod2syms = {}
    for b, paths in copies.items():
        mod = b[:-3] if b.endswith('.ko') else b
        syms = set()
        for path in paths:
            if not os.path.exists(path):
                continue
            before = len(syms)
            syms |= exported_symbols(path)
            # 已采到足量导出符号后，其余 strip 副本不会再补入，跳过省 readelf。
            if len(syms) >= 8 and len(syms) > before:
                break
        if syms:
            mod2syms[mod] = syms

    # 同一符号多模块导出时先到先得，合并成 符号 -> 导出方。
    sym2mod = {}
    for mod, syms in mod2syms.items():
        for s in syms:
            sym2mod.setdefault(s, mod)

    lines = [f'0x00000000\t{s}\t{m}\tEXPORT_SYMBOL'
             for s, m in sorted(sym2mod.items())]
    body = '\n'.join(lines)
    if sym_out and sym_out != '-':
        with open(sym_out, 'w') as f:
            f.write(body + ('\n' if body else ''))
    else:
        sys.stdout.write(body + ('\n' if body else ''))

    sys.stderr.write(
        f'kmod-exports: 扫描 {len(copies)} 个 .ko，提取导出符号 {len(sym2mod)} 条，'
        f'来自 {len(mod2syms)} 个模块\n')


if __name__ == '__main__':
    main()
