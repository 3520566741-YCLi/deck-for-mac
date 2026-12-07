#!/usr/bin/env bash
# 在 Linux 小主机（迷你主机 / NAS / 树莓派 / 云服务器）上安装或更新 Tidings。不需要 sudo，不删除任何文件。
#   bash ~/deck-for-mac/tidings/deploy/install.sh        安装或更新，默认试运行（只记日志，不推送）
# 做的事：
#   1. 备份 ~/.tidings 里的数据和配置到 ~/.tidings/backups/<时间>/
#   2. 建独立 Python 环境 ~/.local/share/tidings/venv（httpx + 可选 pywebpush、Pillow）
#   3. 跑离线测试，不通过就停
#   4. 装 systemd 用户服务 tidings.service、tidings-web.service 并启动
set -euo pipefail
APP="$(cd "$(dirname "$0")/.." && pwd)"
HOME_T="${TIDINGS_HOME:-$HOME/.tidings}"
VENV="$HOME/.local/share/tidings/venv"
UNIT_DIR="$HOME/.config/systemd/user"
STAMP=$(date +%Y%m%d-%H%M%S)

[ -d "$APP/radar" ] || { echo "找不到 $APP/radar"; exit 1; }
if [ "$APP" != "$HOME/deck-for-mac/tidings" ] || [ "$HOME_T" != "$HOME/.tidings" ]; then
  echo "注意：服务文件默认代码在 ~/deck-for-mac/tidings、数据在 ~/.tidings；放在别处请先改 deploy/*.service 里的路径。"
fi
command -v python3 >/dev/null || { echo "需要 Python 3.10 以上"; exit 1; }
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || { echo "需要 Python 3.10 以上"; exit 1; }

echo "== 1. 备份"
mkdir -p "$HOME_T"
chmod 700 "$HOME_T"
BK="$HOME_T/backups/$STAMP"
mkdir -p "$BK"
for d in data/radar runtime/radar; do
  [ -e "$HOME_T/$d" ] && cp -a "$HOME_T/$d" "$BK/$(echo $d | tr / _)"
done
for u in tidings.service tidings-web.service; do
  [ -e "$UNIT_DIR/$u" ] && cp -a "$UNIT_DIR/$u" "$BK/"
done
echo "   备份在 $BK"

echo "== 2. Python 环境"
if [ ! -x "$VENV/bin/python" ]; then
  mkdir -p "$(dirname "$VENV")"
  python3 -m venv "$VENV"
fi
"$VENV/bin/pip" install -q --disable-pip-version-check -r "$APP/requirements.txt"
"$VENV/bin/pip" install -q --disable-pip-version-check -r "$APP/requirements-webpush.txt" \
  || echo "   pywebpush 没装上：网页推送不可用，其他功能正常"
"$VENV/bin/pip" install -q --disable-pip-version-check -r "$APP/requirements-images.txt" \
  || echo "   Pillow 没装上：配图存原图，不缩小"

echo "== 3. 离线测试"
(cd "$APP" && "$VENV/bin/python" -m unittest discover -s tests -t . 2>&1 | tail -3)

echo "== 4. 配置"
mkdir -p "$HOME_T/runtime/radar" "$HOME_T/runtime/deepseek" "$HOME_T/data/radar" "$HOME_T/logs/radar"
chmod 700 "$HOME_T/runtime" "$HOME_T/runtime/radar" "$HOME_T/runtime/deepseek" "$HOME_T/data/radar"
ENVF="$HOME_T/runtime/radar/.env"
if [ ! -e "$ENVF" ]; then
  (umask 077; printf 'RADAR_DRY_RUN=1\n' > "$ENVF")
  echo "   新建 $ENVF（试运行：只记日志不推送）"
fi
chmod 600 "$ENVF"
DSF="$HOME_T/runtime/deepseek/.env"
if [ ! -e "$DSF" ]; then
  (umask 077; printf 'DEEPSEEK_API_KEY=\nDEEPSEEK_MODEL=deepseek-flash\n' > "$DSF")
  echo "   新建 $DSF：把 DeepSeek Key 填到 DEEPSEEK_API_KEY= 后面（不填也能跑，只用关键词规则打分）"
fi
chmod 600 "$DSF"

echo "== 5. systemd 用户服务"
mkdir -p "$UNIT_DIR"
cp "$APP/deploy/tidings.service" "$APP/deploy/tidings-web.service" "$UNIT_DIR/"
if ! loginctl show-user "$USER" -p Linger 2>/dev/null | grep -q 'Linger=yes'; then
  echo "注意：没开 linger，机器重启后要等你登录服务才会启动。开机自启请运行一次：sudo loginctl enable-linger $USER"
fi
systemctl --user daemon-reload
systemctl --user enable tidings.service tidings-web.service >/dev/null
systemctl --user restart tidings.service tidings-web.service
sleep 3
systemctl --user --no-pager --lines=0 status tidings.service tidings-web.service | grep -E 'Loaded|Active' || true
echo
echo "完成。试运行中（不推送）。查看日志：tail -f $HOME_T/logs/radar/app.log"
echo "手机网页：tailscale serve --bg --https=8443 http://127.0.0.1:8790"
echo "         然后 cd $APP && TIDINGS_HOME=$HOME_T $VENV/bin/python -m radar login-code 拿 6 位登录码"
