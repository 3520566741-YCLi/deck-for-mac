#!/usr/bin/env bash
# 安装或更新 Tidings。不需要 sudo，不删除任何文件。两种装法：
#
#   三端（推荐）：一台 24 小时开着的 Linux 主机跑 Tidings，Mac 跑 Deck，手机收推送
#     bash ~/deck-for-mac/tidings/deploy/install.sh --mode server
#   两端：Tidings 和 Deck 装在同一台 Mac 上，手机收推送（Mac 睡着时 Tidings 也停）
#     bash ~/deck-for-mac/tidings/deploy/install.sh --mode mac [--stay-awake-on-power]
#
# 不写 --mode 时：Linux 用 server，macOS 用 mac。
# 其他选项：
#   --stay-awake-on-power   只用于 mac：插着电源时不让 Mac 自动睡眠（屏幕照常熄灭；用电池时照常睡眠）
#   --uninstall             停掉并移走服务（服务文件移到备份目录，数据和配置一个不动）
#
# 做的事：
#   1. 备份 ~/.tidings 里的数据和配置到 ~/.tidings/backups/<时间>/
#   2. 建独立 Python 环境 ~/.local/share/tidings/venv（httpx + 可选 pywebpush、Pillow）
#   3. 跑离线测试，不通过就停
#   4. server：装 systemd 用户服务；mac：装 launchd 用户代理（后台低优先级，不抢 Deck 和别的软件）
set -euo pipefail
APP="$(cd "$(dirname "$0")/.." && pwd)"
HOME_T="${TIDINGS_HOME:-$HOME/.tidings}"
VENV="$HOME/.local/share/tidings/venv"
STAMP=$(date +%Y%m%d-%H%M%S)
PORT=8790
LABEL=com.deckfamily.tidings
LA_DIR="$HOME/Library/LaunchAgents"
UNIT_DIR="$HOME/.config/systemd/user"

MODE=""; AWAKE=0; UNINSTALL=0
while [ $# -gt 0 ]; do
  case "$1" in
    --mode) MODE="${2:-}"; shift 2 ;;
    --mode=*) MODE="${1#*=}"; shift ;;
    --stay-awake-on-power) AWAKE=1; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "不认识的参数：$1（--help 看用法）"; exit 1 ;;
  esac
done
OS="$(uname -s)"
if [ -z "$MODE" ]; then
  if [ "$OS" = "Darwin" ]; then MODE=mac; else MODE=server; fi
fi
case "$MODE" in
  server) [ "$OS" = "Linux" ] || { echo "--mode server 需要 Linux（systemd）。在 Mac 上请用 --mode mac"; exit 1; } ;;
  mac) [ "$OS" = "Darwin" ] || { echo "--mode mac 只能在 macOS 上用"; exit 1; } ;;
  *) echo "--mode 只能是 server 或 mac"; exit 1 ;;
esac
[ "$AWAKE" = 1 ] && [ "$MODE" != mac ] && { echo "--stay-awake-on-power 只用于 --mode mac"; exit 1; }

move_aside() {  # 不删除：移到备份目录
  local f="$1"; [ -e "$f" ] || return 0
  mkdir -p "$HOME_T/backups/$STAMP"; mv "$f" "$HOME_T/backups/$STAMP/"
}

if [ "$UNINSTALL" = 1 ]; then
  if [ "$MODE" = mac ]; then
    for j in "$LABEL" "$LABEL-web" "$LABEL-awake"; do
      launchctl bootout "gui/$(id -u)/$j" 2>/dev/null || true
      move_aside "$LA_DIR/$j.plist"
    done
  else
    systemctl --user disable --now tidings.service tidings-web.service 2>/dev/null || true
    for u in tidings.service tidings-web.service; do move_aside "$UNIT_DIR/$u"; done
    systemctl --user daemon-reload || true
  fi
  echo "已停止。服务文件在 $HOME_T/backups/$STAMP/，数据和配置都还在 $HOME_T。"
  exit 0
fi

[ -d "$APP/radar" ] || { echo "找不到 $APP/radar"; exit 1; }

# Python 3.10+。macOS 自带的 python3 常常是 3.9，所以先找 Homebrew / python.org 装的新版本
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    PY="$(command -v "$c")"; break
  fi
done
if [ -z "$PY" ]; then
  if [ "$OS" = "Darwin" ]; then echo "需要 Python 3.10 以上：brew install python@3.12，或从 python.org 下载安装"; else echo "需要 Python 3.10 以上"; fi
  exit 1
fi

if [ "$MODE" = server ] && { [ "$APP" != "$HOME/deck-for-mac/tidings" ] || [ "$HOME_T" != "$HOME/.tidings" ]; }; then
  echo "注意：服务文件默认代码在 ~/deck-for-mac/tidings、数据在 ~/.tidings；放在别处请先改 deploy/*.service 里的路径。"
fi

# 端口被别的程序占了就停下，不去抢（自己的旧进程不算）
if command -v lsof >/dev/null 2>&1; then
  OWNER=$(lsof -nP -iTCP:$PORT -sTCP:LISTEN -Fc 2>/dev/null | sed -n 's/^c//p' | head -1 || true)
  if [ -n "$OWNER" ] && ! ps -ax -o command= 2>/dev/null | grep -q "[r]adar web"; then
    echo "端口 $PORT 已被「$OWNER」占用。Tidings 不会去抢；请先关掉它，或者改 radar/web.py 的端口。"; exit 1
  fi
fi

echo "== 装法：$MODE（$( [ "$MODE" = mac ] && echo '两端：Tidings 和 Deck 在同一台 Mac' || echo '三端：Tidings 在 24 小时主机' )）"

echo "== 1. 备份"
mkdir -p "$HOME_T"; chmod 700 "$HOME_T"
BK="$HOME_T/backups/$STAMP"; mkdir -p "$BK"
for d in data/radar runtime/radar; do
  [ -e "$HOME_T/$d" ] && cp -a "$HOME_T/$d" "$BK/$(echo $d | tr / _)"
done
for f in "$UNIT_DIR/tidings.service" "$UNIT_DIR/tidings-web.service" "$LA_DIR/$LABEL.plist" "$LA_DIR/$LABEL-web.plist" "$LA_DIR/$LABEL-awake.plist"; do
  [ -e "$f" ] && cp -a "$f" "$BK/"
done
echo "   备份在 $BK"

echo "== 2. Python 环境（$PY）"
if [ ! -x "$VENV/bin/python" ]; then
  mkdir -p "$(dirname "$VENV")"
  "$PY" -m venv "$VENV"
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

if [ "$MODE" = server ]; then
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
  RESTART="systemctl --user restart tidings"
  TS="tailscale"
  PAIR="https://<机器名>.<tailnet>.ts.net:8443"
else
  echo "== 5. launchd 用户代理（后台、低优先级）"
  mkdir -p "$LA_DIR"
  # $1 标签  $2 子命令  $3 Nice
  write_agent() {
    cat > "$LA_DIR/$1.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$1</string>
  <key>ProgramArguments</key><array><string>$VENV/bin/python</string><string>-m</string><string>radar</string><string>$2</string></array>
  <key>WorkingDirectory</key><string>$APP</string>
  <key>EnvironmentVariables</key><dict>
    <key>TIDINGS_HOME</key><string>$HOME_T</string>
    <key>PYTHONUNBUFFERED</key><string>1</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
  <key>ProcessType</key><string>Background</string>
  <key>Nice</key><integer>$3</integer>
  <key>LowPriorityIO</key><true/>
  <key>StandardOutPath</key><string>$HOME_T/logs/radar/launchd-$2.log</string>
  <key>StandardErrorPath</key><string>$HOME_T/logs/radar/launchd-$2.log</string>
</dict></plist>
PLIST
    launchctl bootout "gui/$(id -u)/$1" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$LA_DIR/$1.plist"
  }
  write_agent "$LABEL" run 10
  write_agent "$LABEL-web" web 10
  if [ "$AWAKE" = 1 ]; then
    cat > "$LA_DIR/$LABEL-awake.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL-awake</string>
  <key>ProgramArguments</key><array><string>/usr/bin/caffeinate</string><string>-s</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ProcessType</key><string>Background</string>
</dict></plist>
PLIST
    launchctl bootout "gui/$(id -u)/$LABEL-awake" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$LA_DIR/$LABEL-awake.plist"
    echo "   已开：插着电源时 Mac 不自动睡眠（合上盖子仍会睡，除非接了外接显示器）。关掉：launchctl bootout gui/$(id -u)/$LABEL-awake"
  elif [ -e "$LA_DIR/$LABEL-awake.plist" ]; then
    launchctl bootout "gui/$(id -u)/$LABEL-awake" 2>/dev/null || true
    move_aside "$LA_DIR/$LABEL-awake.plist"
    echo "   这次没带 --stay-awake-on-power：已关掉插电防睡眠"
  fi
  sleep 3
  launchctl print "gui/$(id -u)/$LABEL" 2>/dev/null | grep -E '^\s+state' || true
  launchctl print "gui/$(id -u)/$LABEL-web" 2>/dev/null | grep -E '^\s+state' || true
  RESTART="launchctl kickstart -k gui/$(id -u)/$LABEL"
  if command -v tailscale >/dev/null 2>&1; then TS="tailscale"
  elif [ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ]; then TS="TAILSCALE_BE_CLI=1 /Applications/Tailscale.app/Contents/MacOS/Tailscale"
  else TS="tailscale"; echo "   没找到 Tailscale：手机要连回这台 Mac，请先装 https://tailscale.com/download/mac 并登录"; fi
  PAIR="http://127.0.0.1:$PORT"
fi

echo
echo "完成。试运行中（不推送）。查看日志：tail -f $HOME_T/logs/radar/app.log"
echo "正式开始：删掉 $ENVF 里的 RADAR_DRY_RUN=1，再运行 $RESTART"
echo "手机网页：$TS serve --bg --https=8443 http://127.0.0.1:$PORT"
echo "         然后 cd $APP && TIDINGS_HOME=$HOME_T $VENV/bin/python -m radar login-code 拿 6 位登录码"
echo "和 Deck 共用记忆（在装 Deck 的 Mac 上）：python3 ~/deck-for-mac/manager/memsync.py pair $PAIR"
