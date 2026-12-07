#!/usr/bin/env python3
"""Deck 设置 → Tidings（12-07）：让普通用户在 Deck 里点几下就把 Tidings 装好、让手机扫码用上。

两种情况都在这一个面板里：
- 本机（默认，用户 12-07 选的方案 A）：Tidings 和 Deck 在同一台 Mac 上。Deck 调公开仓库的 tidings/deploy/install.sh --mode mac
  装成 launchd 后台服务（标签 com.deckfamily.tidings / com.deckfamily.tidings-web，和 install.sh 一致，两边不各管各的）。
- 24 小时主机：Tidings 在别的机器上，Deck 已经通过记忆同步（memsync.py）配对；面板只显示状态，并能向主机要一张扫码登录票。

手机这边只剩三步：扫码（一次性票，10 分钟、用一次）→ 加主屏幕 → 开启通知（Tidings 网页自己引导）。

不影响别的软件（铁律）：
- 只在用户点按钮时才跑命令；状态查询只读文件、连一下本机端口、调一次 tailscale status，2~3 秒超时；
- 安装在后台低优先级跑（nice），日志写到 ~/Library/Application Support/Deck/tidings/install.log，不阻塞 Deck；
- 8790 端口被别的程序占着时 install.sh 自己会停下，不抢；
- 停用 = install.sh --uninstall：服务文件挪进备份目录，数据和配置一个不动。
只用标准库，兼容 macOS 自带 python3 (3.9)。
"""
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HERE), "tidings")          # 公开仓库 deck-for-mac/tidings（私人仓库里没有）
INSTALL_SH = os.path.join(APP, "deploy", "install.sh")
HOME_T = os.environ.get("TIDINGS_HOME") or os.path.expanduser("~/.tidings")
VENV_PY = os.path.expanduser("~/.local/share/tidings/venv/bin/python")
SUPPORT = os.path.expanduser("~/Library/Application Support/Deck/tidings")
INSTALL_LOG = os.path.join(SUPPORT, "install.log")
LABELS = ("com.deckfamily.tidings", "com.deckfamily.tidings-web")
PLIST = os.path.expanduser("~/Library/LaunchAgents/%s.plist" % LABELS[0])
PORT = 8790
PUBLIC_PORT = 8443
TS_CANDIDATES = ("/opt/homebrew/bin/tailscale", "/usr/local/bin/tailscale",
                 "/Applications/Tailscale.app/Contents/MacOS/Tailscale")
PY_CANDIDATES = ("/opt/homebrew/bin/python3.13", "/opt/homebrew/bin/python3.12", "/opt/homebrew/bin/python3.11",
                 "/opt/homebrew/bin/python3.10", "/usr/local/bin/python3.13", "/usr/local/bin/python3.12",
                 "/usr/local/bin/python3.11", "/usr/local/bin/python3.10",
                 "/Library/Frameworks/Python.framework/Versions/Current/bin/python3", "/opt/homebrew/bin/python3",
                 "/usr/local/bin/python3", "/usr/bin/python3")

_job = {"proc": None, "what": "", "started": 0.0, "rc": None}
_lock = threading.Lock()


def _run(cmd, timeout=4, env=None, cwd=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env, cwd=cwd)
        return r.returncode, r.stdout, r.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, "", str(e)


def _env_file(name):
    return os.path.join(HOME_T, "runtime", name, ".env")


def _read_env(path):
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def _set_env(path, updates):
    """改 .env 里的几行（值为 None 就删掉那一行），其他行原样保留；权限 600。"""
    lines = []
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        pass
    keep = [ln for ln in lines if ln.split("=", 1)[0].strip() not in updates]
    keep += ["%s=%s" % (k, v) for k, v in updates.items() if v is not None]
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("\n".join(keep) + "\n")
    os.replace(tmp, path)


def _port_open(port=PORT):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.6):
            return True
    except OSError:
        return False


def find_python():
    """install.sh 要 Python 3.10 以上；macOS 自带的 3.9 不够。"""
    for p in PY_CANDIDATES:
        if os.path.exists(p):
            code, out, _ = _run([p, "-c", "import sys;print('%d.%d'%sys.version_info[:2])"], timeout=4)
            if code == 0:
                try:
                    major, minor = (int(x) for x in out.strip().split("."))
                except ValueError:
                    continue
                if (major, minor) >= (3, 10):
                    return p
    return ""


def tailscale():
    exe = shutil.which("tailscale") or next((p for p in TS_CANDIDATES if os.path.exists(p)), "")
    info = {"found": bool(exe), "running": False, "dns": "", "serve_on": False, "app_only": exe.endswith("/Tailscale")}
    if not exe:
        return info, ""
    env = dict(os.environ, TAILSCALE_BE_CLI="1")
    code, out, _ = _run([exe, "status", "--json"], timeout=4, env=env)
    if code == 0:
        try:
            st = json.loads(out)
            info["running"] = st.get("BackendState") == "Running"
            info["dns"] = ((st.get("Self") or {}).get("DNSName") or "").rstrip(".")
        except ValueError:
            pass
    if info["running"]:
        code, out, _ = _run([exe, "serve", "status", "--json"], timeout=4, env=env)
        if code == 0 and out.strip():
            info["serve_on"] = (":%d" % PUBLIC_PORT) in out and ("127.0.0.1:%d" % PORT) in out
    return info, exe


def _memsync_conf():
    try:
        import memsync
        return memsync.load_conf()
    except Exception:  # noqa: BLE001
        return {}


def _tail(path, n=12):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()[-n:]
    except OSError:
        return []
    return [re.sub(r"(sk-[A-Za-z0-9]{6})[A-Za-z0-9]+", r"\1…", ln)[:200] for ln in lines]


def status():
    ts, _exe = tailscale()
    conf = _memsync_conf()
    radar_env = _read_env(_env_file("radar"))
    hb = os.path.join(HOME_T, "data", "radar", "heartbeat")
    try:
        engine_ok = time.time() - os.path.getmtime(hb) < 180
    except OSError:
        engine_ok = False
    with _lock:
        p = _job["proc"]
        job = {"running": bool(p and p.poll() is None), "what": _job["what"], "rc": _job["rc"],
               "log": _tail(INSTALL_LOG) if _job["what"] else []}
        if p and p.poll() is not None and _job["rc"] is None:
            _job["rc"] = job["rc"] = p.returncode
    remote_url = conf.get("url") or ""
    local = {
        "available": os.path.exists(INSTALL_SH),
        "installed": os.path.exists(PLIST),
        "web": _port_open(),
        "engine": engine_ok,
        "dry_run": radar_env.get("RADAR_DRY_RUN") == "1",
        "deepseek": bool(_read_env(_env_file("deepseek")).get("DEEPSEEK_API_KEY")),
        "public_url": radar_env.get("RADAR_WEB_PUBLIC_URL", ""),
    }
    mode = "local" if local["installed"] else ("remote" if remote_url and not remote_url.startswith("http://127.0.0.1") else "none")
    https = ("https://%s:%d" % (ts["dns"], PUBLIC_PORT)) if ts["dns"] and ts["serve_on"] else ""
    return {
        "mode": mode, "local": local, "tailscale": ts, "https": https if mode == "local" else remote_url,
        "memsync": {"url": remote_url, "device": conf.get("device") or "", "ok": bool(conf.get("last_ok")),
                    "last_ok": conf.get("last_ok") or 0},
        "python": bool(find_python()) if not local["installed"] else True,
        "job": job,
    }


def _start(what, cmd, env=None):
    with _lock:
        p = _job["proc"]
        if p and p.poll() is None:
            return {"error": "上一步还在进行，稍等一下"}
        os.makedirs(SUPPORT, mode=0o700, exist_ok=True)
        logf = open(INSTALL_LOG, "w", encoding="utf-8")
        try:
            _job["proc"] = subprocess.Popen(["nice", "-n", "10"] + cmd, stdout=logf, stderr=subprocess.STDOUT,
                                            stdin=subprocess.DEVNULL, env=env, cwd=APP if os.path.isdir(APP) else None)
        finally:
            logf.close()
        _job.update(what=what, started=time.time(), rc=None)
    return {"ok": True, "started": what}


def _kickstart():
    uid = os.getuid()
    for label in LABELS:
        _run(["launchctl", "kickstart", "-k", "gui/%d/%s" % (uid, label)], timeout=8)


def act(op, opts=None, key_fn=None):
    """key_fn：Deck 读自己 DeepSeek key 的函数（server.deepseek_key），只有「用 Deck 的 key」这一步会调用。"""
    opts = opts or {}
    if op == "install":
        if not os.path.exists(INSTALL_SH):
            return {"error": "这份 Deck 里没有 Tidings（只有公开版 deck-for-mac 带 tidings/ 文件夹）"}
        py = find_python()
        if not py:
            return {"error": "need_python"}
        cmd = ["bash", INSTALL_SH, "--mode", "mac"] + (["--stay-awake-on-power"] if opts.get("awake") else [])
        env = dict(os.environ, PATH=os.path.dirname(py) + ":" + os.environ.get("PATH", "/usr/bin:/bin"))
        return _start("install", cmd, env)
    if op == "uninstall":
        if not os.path.exists(INSTALL_SH):
            return {"error": "找不到 install.sh"}
        return _start("uninstall", ["bash", INSTALL_SH, "--mode", "mac", "--uninstall"])
    if op == "serve":
        ts, exe = tailscale()
        if not exe:
            return {"error": "need_tailscale"}
        if not ts["running"]:
            return {"error": "Tailscale 还没登录：点菜单栏的 Tailscale 图标登录，再回来点一次"}
        env = dict(os.environ, TAILSCALE_BE_CLI="1")
        code, out, err = _run([exe, "serve", "--bg", "--https=%d" % PUBLIC_PORT, "http://127.0.0.1:%d" % PORT], timeout=20, env=env)
        if code != 0:
            msg = (err or out).strip().splitlines()[-1:] or ["未知错误"]
            return {"error": "开启 HTTPS 没成功：%s" % msg[0][:160]}
        url = "https://%s:%d" % (ts["dns"], PUBLIC_PORT)
        # 推送里「点开看详情」的链接要用这个地址；App Store 版 Tailscale 没有命令行时后端自己查不到
        _set_env(_env_file("radar"), {"RADAR_WEB_PUBLIC_URL": url})
        _kickstart()
        return {"ok": True, "url": url}
    if op == "live":
        _set_env(_env_file("radar"), {"RADAR_DRY_RUN": None})
        _kickstart()
        return {"ok": True}
    if op == "key":
        key = (key_fn() if key_fn else "") or ""
        if not key:
            return {"error": "Deck 里还没有 DeepSeek key（设置 → 助手里填好再来）"}
        _set_env(_env_file("deepseek"), {"DEEPSEEK_API_KEY": key})
        _kickstart()
        return {"ok": True}
    if op == "qr":
        st = status()
        if st["mode"] == "local":
            if not st["https"]:
                return {"error": "need_https"}
            env = dict(os.environ, TIDINGS_HOME=HOME_T, RADAR_WEB_PUBLIC_URL=st["https"])
            code, out, err = _run([VENV_PY, "-m", "radar", "login-qr", "--json"], timeout=15, env=env, cwd=APP)
            try:
                res = json.loads(out.strip().splitlines()[-1])
            except (ValueError, IndexError):
                return {"error": "拿不到登录码：%s" % (err.strip().splitlines()[-1:] or ["Tidings 没装好"])[0][:160]}
            return {"url": res.get("url"), "expires": res.get("expires"), "svg": res.get("svg", "")} if res.get("ok") else {"error": "need_https"}
        if st["mode"] == "remote":
            try:
                import memsync
                code, res = memsync.http(memsync.load_conf(), "POST", "/api/mem/loginqr", {})
            except Exception as e:  # noqa: BLE001
                return {"error": "连不上 24 小时主机：%s" % e}
            if code == 200 and res.get("url"):
                return {"url": res["url"], "expires": res.get("expires")}
            if code == 404:
                return {"error": "主机上的 Tidings 版本太旧，先更新一下"}
            return {"error": res.get("error") or "主机没有回应（%s）" % code}
        return {"error": "还没装 Tidings"}
    if op == "pair":
        # 同一台 Mac：记忆同步配对后用本机命令直接批准，不用去手机点「允许」
        here = os.path.join(HERE, "memsync.py")
        code, out, err = _run(["/usr/bin/python3", here, "pair", "http://127.0.0.1:%d" % PORT], timeout=20)
        dev = _memsync_conf().get("device") or ""
        if code != 0 or not dev:
            return {"error": "配对没成功：%s" % ((out or err).strip().splitlines()[-1:] or ["Tidings 没在运行"])[0][:160]}
        env = dict(os.environ, TIDINGS_HOME=HOME_T)
        code, out, err = _run([VENV_PY, "-m", "radar", "mem-approve", dev], timeout=15, env=env, cwd=APP)
        if code != 0:
            return {"error": "批准没成功：%s" % (out or err).strip()[:160]}
        _run(["/usr/bin/python3", here, "install"], timeout=20)   # 每 5 分钟同步一次（已装过就是更新）
        return {"ok": True, "device": dev}
    return {"error": "不认识的操作"}
