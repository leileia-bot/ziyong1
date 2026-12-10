#!/bin/sh
# 体检：看离线源是否接通、各目录有多少包、内核模块对不对版本
# 固定 U 盘 /mnt/sda1；新体系：源列表在 /etc/apk/repositories.d/*.list

M=/mnt/sda1
REPO=""
PKG_DIR=""
[ -d "$M/repo" ] && REPO="$M/repo"
[ -d "$M/packages" ] && PKG_DIR="$M/packages"

echo "== 1. 仓库位置 =="
if [ -n "$REPO" ]; then echo "  分层: $REPO"; fi
if [ -n "$PKG_DIR" ]; then echo "  单层: $PKG_DIR"; fi
if [ -z "$REPO" ] && [ -z "$PKG_DIR" ]; then
    echo "  未找到！确认 U 盘 /dev/sda1 已挂载到 /mnt/sda1，且 packages/ 或 repo/ 在根目录"
fi

echo "== 2. 当前 apk 源（repositories.d） =="
cat /etc/apk/repositories.d/*.list 2>/dev/null || echo "  （无）"

echo "== 3. 各目录包数 =="
if [ -n "$PKG_DIR" ]; then
    printf "  %-28s %s 个\n" "packages" "$(ls "$PKG_DIR"/*.apk 2>/dev/null | wc -l)"
fi
for d in "$REPO"/base "$REPO"/libs "$REPO"/luci "$REPO"/packages; do
    [ -d "$d" ] || continue
    printf "  %-28s %s 个\n" "$(basename "$d")" "$(ls "$d"/*.apk 2>/dev/null | wc -l)"
done
for d in "$REPO"/kmods/*; do
    [ -d "$d" ] || continue
    printf "  kmods/%-22s %s 个\n" "$(basename "$d")" "$(ls "$d"/*.apk 2>/dev/null | wc -l)"
done

echo "== 4. 内核版本对照 =="
RUNNING=$(uname -r)
echo "  运行中：$RUNNING"
if [ -n "$REPO" ]; then
    for d in "$REPO"/kmods/*; do
        [ -d "$d" ] || continue
        v=$(basename "$d")
        case "$RUNNING" in
            "$v"*) echo "  匹配：$v" ;;
            *)     echo "  不匹配：$v ← 这层别用，vermagic 对不上" ;;
        esac
    done
fi

echo "== 5. 索引文件 =="
check_idx() {
    [ -d "$1" ] || return
    [ -f "$1/packages.adb" ] && echo "  $(basename "$1"): 有" || echo "  $(basename "$1"): 缺 packages.adb（apk update 会报错）"
}
[ -n "$PKG_DIR" ] && check_idx "$PKG_DIR"
for d in "$REPO"/base "$REPO"/libs "$REPO"/luci "$REPO"/packages; do check_idx "$d"; done
