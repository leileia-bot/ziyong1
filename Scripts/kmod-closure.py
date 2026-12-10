#!/usr/bin/env python3
"""整族依赖闭环 v2：先"救"路由器命根依赖，再剔"没人要"的孤儿包。

规则：
1. 以保护清单（网络/存储/代理/WiFi/温度/watchdog）为根，把它们依赖的链全部标记为"必需"，
   凡是被剔掉的必需依赖，一律加回 =y —— 避免"删了本该留的东西"。
2. 其余被选中、但依赖已不存在的 kmod，连带剔除（避免打包 missing *.ko）。
3. 迭代到不动点。
"""
import re, glob, os

cfg = '.config'
WIFI_MODE = os.environ.get('KMOD_WIFI', 'yes')
# 多个 glob 冒号分隔；覆盖内核模块目录、mac80211 无线栈与平台包 Makefile（与 kmod-verify.py 同口径）
MK_GLOBS = os.environ.get(
    'KMOD_MK_GLOB',
    ':'.join([
        'package/kernel/linux/modules/*.mk',
        'package/kernel/mac80211/*.mk',
        'package/kernel/mac80211/Makefile',
        'package/kernel/*/Makefile',
    ]),
)

# NoWiFi 窄裁（方案 A）剔族：驱动 + 附属内核件 + 固件 + 板级校准。
# 上游实证：这些只服务无线，无保留的有线/存储/代理包反向依赖；cfg80211/mac80211 空栈保留。
NO_DROP = [
    'kmod-ath', 'kmod-ath11k', 'kmod-ath11k-ahb', 'kmod-ath11k-pci',
    'kmod-qrtr-smd', 'kmod-qrtr-mhi', 'kmod-qcom-qmi-helpers',
    'kmod-crypto-michael-mic',
    'ath11k-firmware-ipq6018',
    'ipq-wifi-jdcloud_re-ss-01',
]

PROTECT = re.compile(
    r'^(kmod-)?(mac80211|cfg80211|ath11k|ath11k-ahb|'
    r'usb-core|usb-common|usb-storage|usb-net.*|usb-net-rtl8152|usb-net-cdc-ether|usb-wdm|usb-serial-option|'
    r'nf-.*|nft-.*|ipt-.*|ip6t-.*|netfilter.*|'
    r'crypto-.*|crc-.*|'
    r'dm.*|md.*|'
    r'fs-(ext4|vfat|exfat|f2fs|btrfs|cifs|nfs|nfsd|nls.*|fat.*|msdos.*|ntfs.*)|'
    r'watchdog.*|hwmon.*|thermal.*|i2c-core|i2c-algo-bit|i2c-gpio|spi.*|gpio.*|pinctrl.*|'
    r'ppp.*|pppoe|sched.*|lib-(crc|zstd|xxhash)|nls-.*|leds.*|button.*|input-core|'
    r'phy-.*|mdio.*|switch.*|dsa.*|regmap.*|mux.*|pcs-.*|sfp.*|ptp|net-selftests|'
    r'block.*|mbcache|loop|nbd|scsi-core|sd-mod|usb-serial.*|tun|wireguard|vxlan|veth|bonding|bridge|'
    r'inet-diag|netlink-diag|xdp-sockets-diag)$'
)
# 无线固件包无 kmod- 前缀，单独匹配（原规则被 ^kmod- 锚定，是永不命中的死规则）
PROTECT_BARE = re.compile(r'^ath11k-firmware-.*')

def parse_sel(path):
    sel = {}
    for ln in open(path, errors='ignore'):
        m = re.match(r'^CONFIG_PACKAGE_([A-Za-z0-9_.+-]+)=([ym])$', ln.strip())
        if m:
            sel[m.group(1)] = m.group(2)
    return sel

deps = {}
mk_files = []
for g in MK_GLOBS.split(':'):
    mk_files += sorted(glob.glob(g))
mk_files = sorted(set(mk_files))
for f in mk_files:
    txt = open(f, errors='ignore').read()
    for blk in re.split(r'\n(?=define KernelPackage)', txt):
        first = blk.splitlines()[0].strip() if blk.strip() else ''
        # 仅匹配主包定义；排除 /description /config /Default 等附属子块（子块名带斜杠后缀）
        m = re.match(r'define KernelPackage/([A-Za-z0-9_.+-]+)$', first)
        if not m:
            continue
        name = 'kmod-' + m.group(1)
        dl = []
        for line in re.findall(r'DEPENDS\s*\+?=\s*(.*)', blk):
            for tok in line.replace('\\', ' ').split():
                if not tok.startswith('+'):
                    continue
                t = tok[1:].strip()
                if re.fullmatch(r'[A-Za-z0-9_.+-]+', t):
                    dl.append(t)
        deps[name] = dl

sel = parse_sel(cfg)
print(f"解析 {len(deps)} 个 kmod 依赖声明；当前选中 {len(sel)} 个包")

# --- 第 1 步：救回保护链 ---
need = set()
stack = [n for n in sel
         if (PROTECT.match(n) or PROTECT_BARE.match(n))
         and not (WIFI_MODE == 'no' and n in NO_DROP)]
root = set(stack)
while stack:
    n = stack.pop()
    for d in deps.get(n, []):
        if d not in need:
            need.add(d)
            stack.append(d)

dropped_present = [n for n in need if n not in sel and n in deps]
restored = []
lines = open(cfg, errors='ignore').read().splitlines()
if dropped_present:
    txt = '\n'.join(lines)
    for n in dropped_present:
        entry = f'CONFIG_PACKAGE_{n}=y'
        pat = rf'^# CONFIG_PACKAGE_{re.escape(n)} is not set$'
        new, hits = re.subn(pat, entry, txt, flags=re.M)
        if hits:
            txt = new
            restored.append(n)
        else:
            # .config 里没有该符号行（包未进 Kconfig / 从没出现过）时显式追加，避免“计入加回但实际空转”
            txt += f'\n{entry}\n'
            restored.append(n)
            print(f"  追加 {n}（.config 无该符号行，直接补写 =y）")
    open(cfg, 'w').write(txt.rstrip('\n') + '\n')
    sel = parse_sel(cfg)
for n in restored:
    print(f"  加回 {n}（路由器命根依赖链上的必需件）")

# --- 第 2 步：剔孤儿 ---
drop = []
changed = True
while changed:
    changed = False
    for name, d in deps.items():
        if name not in sel or name in root:
            continue
        missing = [x for x in d if x not in sel]
        if missing:
            sel.pop(name, None)
            drop.append((name, missing[0]))
            changed = True
for name, miss in drop:
    print(f"  连带剔除 {name}（依赖 {miss} 已不在选中集）")
if drop:
    txt = open(cfg, errors='ignore').read()
    for name, _ in drop:
        txt = re.sub(rf'^CONFIG_PACKAGE_{re.escape(name)}=[ym]$',
                     f'# CONFIG_PACKAGE_{name} is not set', txt, flags=re.M)
    open(cfg, 'w').write(txt)

print(f"闭环结果：加回 {len(restored)} 个，剔除 {len(drop)} 个")

# --- NoWiFi 兜底：强制剔族 not set，并反向断言不留无线件 ---
if WIFI_MODE == 'no':
    dropped_no = [n for n in NO_DROP if n in sel]
    if dropped_no:
        txt = open(cfg, errors='ignore').read()
        for n in dropped_no:
            txt = re.sub(rf'^CONFIG_PACKAGE_{re.escape(n)}=[ym]$',
                         f'# CONFIG_PACKAGE_{n} is not set', txt, flags=re.M)
        open(cfg, 'w').write(txt)
        sel = parse_sel(cfg)
        for n in dropped_no:
            print(f"  NoWiFi 强制剔除 {n}")
    leak = [n for n in NO_DROP if n in sel]
    if leak:
        print(f"失败: NoWiFi 仍残留无线族 {leak}")
        raise SystemExit(1)
    print("NoWiFi 剔族校验通过：无 ath11k 驱动/附属/固件/板级残留")

# --- 第 3 步：命根断言 ---
must_all = ['kmod-mac80211', 'kmod-cfg80211', 'kmod-ath11k', 'kmod-ath11k-ahb',
            'ath11k-firmware-ipq6018']
# NoWiFi 变体不含无线栈，跳过无线命根包断言
must = [] if WIFI_MODE == 'no' else must_all
bad = [m for m in must if m not in sel]
if bad:
    print(f"失败: 命根包缺失 {bad}")
    raise SystemExit(1)
if must:
    print("命根校验通过:", ' '.join(must))
else:
    print("NoWiFi 变体：跳过无线命根断言")
