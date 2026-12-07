#!/bin/bash
# Deck NTFS 读写组件的 root 安装步骤（由 ntfsdisk.py 经系统管理员密码框调用，也可以手动 sudo 跑）。
#
#   install-root.sh macfuse <macFUSE.pkg>                       校验签名后安装 macFUSE
#   install-root.sh core <编译好的 ntfs-3g> <helper>             装 ntfs-3g 和 root 助手（不加任何免密码规则）
#   install-root.sh remove <用户名>                              把上面两样移进该用户的废纸篓（不删，不动 macFUSE）
set -euo pipefail
PATH=/usr/bin:/bin:/usr/sbin:/sbin

HELPER_DEST=/Library/PrivilegedHelperTools/io.github.deckformac.deck.ntfs-helper
NTFS_HOME="/Library/Application Support/Deck/ntfs"
# macFUSE 官方安装包的签名（Benjamin Fleischer 的 Developer ID，团队号 3T5GSNBU6W）
MACFUSE_SIGNER="Developer ID Installer: Benjamin Fleischer (3T5GSNBU6W)"

[ "$(id -u)" = "0" ] || { echo "要用管理员身份运行" >&2; exit 1; }
valid_user() { [[ "$1" =~ ^[A-Za-z_][A-Za-z0-9_.-]{0,31}$ ]] && id -u "$1" >/dev/null 2>&1; }

case "${1:-}" in
macfuse)
  pkg="${2:?pkg}"
  [ -e "$pkg" ] || { echo "找不到安装包" >&2; exit 1; }
  sig="$(pkgutil --check-signature "$pkg" 2>&1 || true)"
  if ! grep -q "Status: signed by a developer certificate issued by Apple" <<<"$sig" || ! grep -qF "$MACFUSE_SIGNER" <<<"$sig"; then
    echo "macFUSE 安装包签名不对，没有安装" >&2; exit 1
  fi
  installer -pkg "$pkg" -target / >/dev/null
  echo "OK macfuse"
  ;;
core)
  bin="${2:?ntfs-3g}"; helper="${3:?helper}"
  [ -f "$bin" ] && [ -f "$helper" ] || { echo "文件不全" >&2; exit 1; }
  head -c 4 "$bin" | od -An -tx1 | tr -d ' \n' | grep -Eq '^(cffaedfe|cafebabe)$' || { echo "ntfs-3g 不是 Mac 程序" >&2; exit 1; }
  mkdir -p "$NTFS_HOME/bin" /Library/PrivilegedHelperTools
  # 复制进 root 拥有的目录：之后普通进程改不了它们
  install -o root -g wheel -m 755 "$bin" "$NTFS_HOME/bin/ntfs-3g"
  install -o root -g wheel -m 755 "$helper" "$HELPER_DEST"
  chown -R root:wheel "$NTFS_HOME"; chmod 755 "$NTFS_HOME" "$NTFS_HOME/bin"
  echo "OK core"
  ;;
remove)
  user="${2:?user}"
  valid_user "$user" || { echo "用户名不对" >&2; exit 1; }
  trash="$(dscl . -read "/Users/$user" NFSHomeDirectory | awk '{print $2}')/.Trash"
  [ -d "$trash" ] || { echo "找不到废纸篓" >&2; exit 1; }
  stamp="$(date +%Y%m%d-%H%M%S)"
  [ -e "$HELPER_DEST" ] && mv "$HELPER_DEST" "$trash/deck-ntfs-helper-$stamp"
  [ -e "$NTFS_HOME" ] && mv "$NTFS_HOME" "$trash/deck-ntfs-$stamp"
  chown -R "$user" "$trash"/deck-ntfs-*"$stamp" 2>/dev/null || true
  echo "OK removed"
  ;;
*)
  echo "用法：$0 macfuse <pkg> | core <ntfs-3g> <helper> | remove <用户>" >&2; exit 2 ;;
esac
