#!/bin/bash
# 编译 ntfs-3g（以普通用户运行，不要 sudo）。用法：build-ntfs3g.sh <工作目录>
# 产物：<工作目录>/out/bin/ntfs-3g（静态链接 libntfs-3g，动态链接 macFUSE 的 libfuse.2.dylib），ad-hoc 签名。
# 源码固定版本 + SHA-256；对不上就停，不编译来路不明的代码。
# 编译参数参考 ntfsdriver（MIT）/ nokext-ntfs：不要 crypto、不要 mtab、只要 ntfs-3g 本体。
set -euo pipefail
PATH=/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin
VER=2026.9.28
URL="https://tuxera.com/opensource/ntfs-3g_ntfsprogs-$VER.tgz"
SHA=350d9415c59f7c3fa74e23985ad2d56423c6a168337368f672e2e362d8f295c8
# 备用源：tuxera.com 会拒绝部分机房 IP（GitHub 云端机器就被拒），退到 GitHub 上同版本的官方标签包。
# 标签包没有现成的 configure，要 autoconf / automake / libtool（Homebrew 装）现生成，装不了就停。
URL2="https://github.com/tuxera/ntfs-3g/archive/refs/tags/$VER.tar.gz"
SHA2=8a75293f07bf40df5701d296de32a4cb0e46d6ae135abb4f41b438df9868a390

[ "$(id -u)" != "0" ] || { echo "别用 root 编译" >&2; exit 1; }
WORK="${1:?work dir}"
mkdir -p "$WORK"; cd "$WORK"
xcode-select -p >/dev/null 2>&1 || { echo "没有苹果命令行工具（xcode-select --install）" >&2; exit 1; }

FUSE_INC=/usr/local/include/fuse
FUSE_LIB=/usr/local/lib
[ -f "$FUSE_INC/fuse.h" ] && [ -e "$FUSE_LIB/libfuse.2.dylib" ] || { echo "没找到 macFUSE 的头文件 / libfuse（先装 macFUSE）" >&2; exit 1; }

fetch() {  # fetch <网址> <文件> <SHA-256>：已有且校验对就不重下
  [ -f "$2" ] && [ "$(shasum -a 256 "$2" | awk '{print $1}')" = "$3" ] && return 0
  rm -f "$2" "$2.part"
  curl -fsSL --retry 3 -o "$2.part" "$1" || return 1
  local got; got="$(shasum -a 256 "$2.part" | awk '{print $1}')"
  [ "$got" = "$3" ] || { echo "源码校验不对（$got），停止" >&2; rm -f "$2.part"; exit 1; }
  mv "$2.part" "$2"
}
tgz="ntfs-3g-$VER.tgz"; tag="ntfs-3g-$VER-tag.tar.gz"
rm -rf src out; mkdir src
if fetch "$URL" "$tgz" "$SHA"; then
  tar -xzf "$tgz" -C src --strip-components 1
else
  echo "tuxera.com 下载不了，改从 GitHub 下同版本官方标签包" >&2
  fetch "$URL2" "$tag" "$SHA2" || { echo "两个下载源都不通，停止" >&2; exit 1; }
  for t in autoreconf automake pkg-config; do
    command -v "$t" >/dev/null || { echo "缺 $t（brew install autoconf automake libtool pkg-config）" >&2; exit 1; }
  done
  command -v glibtoolize >/dev/null && export LIBTOOLIZE=glibtoolize
  tar -xzf "$tag" -C src --strip-components 1
  (cd src && autoreconf -fi >../autoreconf.log 2>&1) || { tail -n 20 autoreconf.log >&2; exit 1; }
fi
cd src
export CFLAGS="-O2 -D_FILE_OFFSET_BITS=64 -Wno-implicit-function-declaration -Wno-deprecated-declarations"
export FUSE_MODULE_CFLAGS="-D_FILE_OFFSET_BITS=64 -I$FUSE_INC"
export FUSE_MODULE_LIBS="-L$FUSE_LIB -lfuse"
./configure --prefix="$WORK/out" --exec-prefix="$WORK/out" --with-fuse=external \
  --disable-shared --enable-static --disable-ldconfig --disable-mtab --disable-crypto \
  --disable-ntfsprogs --disable-dependency-tracking >../configure.log 2>&1 || { tail -n 30 ../configure.log >&2; exit 1; }
make -j"$(sysctl -n hw.ncpu)" >../make.log 2>&1 || { tail -n 40 ../make.log >&2; exit 1; }
mkdir -p "$WORK/out/bin"
cp src/ntfs-3g "$WORK/out/bin/ntfs-3g" 2>/dev/null || cp src/.libs/ntfs-3g "$WORK/out/bin/ntfs-3g"
codesign -f -s - "$WORK/out/bin/ntfs-3g" >/dev/null 2>&1 || true
"$WORK/out/bin/ntfs-3g" --version 2>&1 | head -n 2 || true
echo "OK $WORK/out/bin/ntfs-3g"
