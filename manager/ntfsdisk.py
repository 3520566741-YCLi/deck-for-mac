"""NTFS 读写。

macOS 自带的 NTFS 驱动只能读。这里用 macFUSE 的 FSKit 模式（macOS 26 起完全跑在用户空间，
不装内核扩展、不用进恢复模式降安全级别）+ 开源的 ntfs-3g，把外置 NTFS 盘换成可读写挂载。
做法参考开源项目 ntfsdriver（MIT）和 nokext-ntfs（GPL，只借思路，没抄代码）。

分三块：
- 安装（一次性，用户在自己的 Mac 上点「一键安装」才发生）：下载 macFUSE（校验苹果开发者签名）→
  编译 ntfs-3g（固定版本 + SHA-256）→ 装一个只会「把 NTFS 分区换成可写挂载」的 root 助手（manager/ntfs/deck-ntfs-helper）。
  不加任何免密码规则。要用户亲手做的：输密码（没装 macFUSE 时两次），在「系统设置 → 文件系统扩展」里打开 macFUSE。
- 日常：列出插着的 NTFS 分区（只读 / 可写 / 没挂上）。「开启写入」每次都弹系统密码框：root 助手换挂载、以 root 跑 ntfs-3g
  （外部 FUSE 库下普通用户不许挂块设备，云端 macOS 实测），并留一个只管这块盘的 root 看守。
  「改回只读」「安全推出」不用密码：Deck 在只有自己能写的请求目录里放 ro / eject，看守照做（sync、正常卸载不强制、
  等 ntfs-3g 写完退出，再交还系统只读挂载或推出）。看守万一不在了，才退到要密码的兜底命令。
- 自愈（看守做，不用密码、不常驻）：ntfs-3g 进程没了 → 卸掉空壳、退回只读；挂载点 3 分钟 stat 不出来 →
  请 ntfs-3g 自己收尾退出（SIGTERM，它会写完缓存再退），再退回只读。绝不强行卸载正在写的盘。盘卸下，看守就退出。

数据安全：永远 norecover；Windows 没完全关机（快速启动 / 休眠）的盘 ntfs-3g 会拒绝写，这时自动退回只读并说明原因；
从不 ntfsfix / remove_hiberfile / force。不碰内置盘。只用标准库。
"""
import os
import platform
import plistlib
import re
import subprocess
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
NTFS_DIR = os.path.join(HERE, "ntfs")
HELPER = "/Library/PrivilegedHelperTools/io.github.deckformac.deck.ntfs-helper"
STATE_DIR = "/var/run/io.github.deckformac.deck.ntfs"   # root 助手记下的可写挂载（root 写、谁都能读）
NTFS3G = "/Library/Application Support/Deck/ntfs/bin/ntfs-3g"
MACFUSE = "/Library/Filesystems/macfuse.fs"
BUILD_DIR = os.path.expanduser("~/Library/Caches/Deck/ntfs-build")
FSKIT_PANE = "x-apple.systempreferences:com.apple.LoginItems-Settings.extension"

MSG = {  # helper 退出码 -> 给人看的话
    2: "参数不对（这是 Deck 的问题，不是你的盘的问题）",
    3: "这不是能处理的外置 NTFS 分区",
    4: "NTFS 组件还没装好，先在上面装一下",
    -128: "你取消了输入密码，没有开启写入",
    13: "ntfs-3g 45 秒都没挂上，已经退回只读。多半是没在「系统设置 → 文件系统扩展」里打开 macFUSE",
    14: "这块盘上次在 Windows 里没有完全关机（快速启动或休眠），为了不损坏数据只能只读。回到 Windows 里按住 Shift 点「关机」，或关掉快速启动，再插回来",
    15: "ntfs-3g 没能挂上，已经退回只读",
    20: "有程序正在用这块盘上的文件（比如访达预览、播放器），先关掉再试",
    21: "盘还在写入，没敢强行卸载；等一会儿再点",
    22: "这块盘上一次的 ntfs-3g 还没退出，等半分钟再点",
    23: "等了两分钟还没卸下来，盘可能还在写；等一会儿再点",
}
HEAL_WHY = {"ntfs-3g exited": "ntfs-3g 进程意外退出", "mount point gone": "可写挂载被别处推出了",
            "stuck for 3 minutes": "挂载点 3 分钟没有反应", "stuck, ntfs-3g not exiting": "挂载点卡住，ntfs-3g 还没退出"}

_lock = threading.Lock()
_op = {"busy": None, "last": None}          # 正在做的 / 上一次做完的操作（界面轮询用）
_inst = {"state": "idle", "step": "", "error": "", "at": 0, "log": []}
_cache = [0, None]


# ---------------------------------------------------------------- 小工具

def _run(args, timeout=20, **kw):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, **kw)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"
    except OSError as e:
        return 127, "", str(e)


def _plist(args, timeout=10):
    try:
        out = subprocess.run(args, capture_output=True, timeout=timeout).stdout
        return plistlib.loads(out) if out else {}
    except Exception:  # noqa: BLE001
        return {}


def _macos_major():
    try:
        return int((platform.mac_ver()[0] or "0").split(".")[0])
    except ValueError:
        return 0


def _human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or u == "TB":
            return ("%.0f %s" if u in ("B", "KB") or n >= 100 else "%.1f %s") % (n, u)
        n /= 1000.0


def _uid():
    return os.getuid(), os.getgid()


def _alive(pid):
    try:
        pid = int(pid)
        if pid <= 1:
            return False
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except (OSError, ValueError, TypeError):
        return False


def _is_fs(pid, dev):
    """pid 还活着、而且确实是这块盘的 ntfs-3g（防 pid 被别的进程复用）。"""
    if not _alive(pid):
        return False
    code, out, _ = _run(["/bin/ps", "-p", str(int(pid)), "-o", "command="], timeout=5)
    return code == 0 and ("bin/ntfs-3g /dev/%s " % dev) in out


# ---------------------------------------------------------------- 安装状态

def _fskit():
    """macFUSE 的 FSKit 模块在「文件系统扩展」里开没开：on / off / missing / unknown。"""
    code, out, _ = _run(["/usr/bin/pluginkit", "-m", "-A", "-D", "-v", "-p", "com.apple.fskit.fsmodule"], timeout=8)
    if code != 0:
        return "unknown"
    for line in out.splitlines():
        if "macfuse" in line.lower():
            c = line[:1]
            return "on" if c == "+" else "off" if c == "-" else "unknown"
    return "missing"


def setup():
    major = _macos_major()
    clt = _run(["/usr/bin/xcode-select", "-p"], timeout=5)[0] == 0
    brew = next((p for p in ("/opt/homebrew/bin/brew", "/usr/local/bin/brew") if os.path.exists(p)), None)
    s = {"macos": major, "macos_ok": major >= 26, "clt": clt, "brew": bool(brew),
         "macfuse": os.path.isdir(MACFUSE), "ntfs3g": os.path.exists(NTFS3G), "helper": os.path.exists(HELPER)}
    s["fskit"] = _fskit() if s["macfuse"] else "missing"
    s["ready"] = bool(s["macos_ok"] and s["macfuse"] and s["ntfs3g"] and s["helper"] and s["fskit"] != "off")
    s["install"] = {k: _inst[k] for k in ("state", "step", "error", "at")}
    return s


# ---------------------------------------------------------------- 有哪些 NTFS 盘

def _rw():
    """root 助手记下的可写挂载：{dev: {mp, fspid, at, alive, mounted}}。状态文件 root 写、谁都能读，这里只读不改。"""
    try:
        names = [n for n in os.listdir(STATE_DIR) if re.match(r"^disk\d+s\d+$", n)]
    except OSError:
        return {}
    mounted = _mount_points()
    res = {}
    for dev in names:
        kv = {}
        try:
            with open(os.path.join(STATE_DIR, dev)) as f:
                for line in f:
                    k, _, v = line.rstrip("\n").partition("=")
                    kv[k] = v
        except OSError:
            continue
        if str(kv.get("uid")) != str(os.getuid()):
            continue  # 别的用户挂的，不归我们管
        try:
            at = float(kv.get("at") or 0)
        except ValueError:
            at = 0
        mp = kv.get("mp") or ""
        res[dev] = {"mp": mp, "fspid": kv.get("fspid"), "wpid": kv.get("wpid"), "at": at,
                    "alive": _is_fs(kv.get("fspid"), dev), "mounted": mp in mounted}
    return res


def _kv(path):
    kv = {}
    try:
        with open(path) as f:
            for line in f:
                k, _, v = line.rstrip("\n").partition("=")
                kv[k] = v
    except OSError:
        return None
    return kv


def _result(dev):
    """看守写的结果：{op, code, why, at}；没有就 None。"""
    kv = _kv(os.path.join(STATE_DIR, dev + ".result"))
    if not kv:
        return None
    try:
        return {"op": kv.get("op"), "code": int(kv.get("code") or 0), "why": kv.get("why") or "", "at": float(kv.get("at") or 0)}
    except ValueError:
        return None


def _healed():
    """最近一小时看守做过的自愈，给界面看。"""
    out = []
    try:
        names = [n[:-7] for n in os.listdir(STATE_DIR) if re.match(r"^disk\d+s\d+\.result$", n)]
    except OSError:
        return out
    for dev in names:
        r = _result(dev)
        if r and r["op"] == "heal" and time.time() - r["at"] < 3600:
            out.append({"dev": dev, "why": HEAL_WHY.get(r["why"], r["why"]), "ok": r["code"] == 0, "at": r["at"]})
    return sorted(out, key=lambda e: e["at"])[-10:]


def _watcher(w, dev):
    """这块盘的 root 看守还在不在（防 pid 被复用：核对命令行）。"""
    if not _alive(w.get("wpid")):
        return False
    code, out, _ = _run(["/bin/ps", "-p", str(int(w["wpid"])), "-o", "command="], timeout=5)
    return code == 0 and ("ntfs-helper watch %s" % dev) in out


def _mount_points():
    code, out, _ = _run(["/sbin/mount"], timeout=5)
    pts = {}
    for line in out.splitlines():
        m = re.match(r"^(\S+) on (.+) \(([^)]*)\)$", line)
        if m:
            pts[m.group(2)] = m.group(3)
    return pts


def disks(max_age=4):
    """[{dev, name, size, mount, state: ro/rw/off, fs, whole}]：插着的外置 NTFS 分区。"""
    if _cache[1] is not None and time.time() - _cache[0] < max_age:
        return _cache[1]
    lst = _plist(["/usr/sbin/diskutil", "list", "-plist"])
    rw = _rw()
    rows = []
    for d in lst.get("AllDisksAndPartitions") or []:
        for p in d.get("Partitions") or []:
            dev = p.get("DeviceIdentifier") or ""
            content = p.get("Content") or ""
            if not re.match(r"^disk\d+s\d+$", dev):
                continue
            if content not in ("Microsoft Basic Data", "Windows_NTFS") and dev not in rw:
                continue
            info = _plist(["/usr/sbin/diskutil", "info", "-plist", dev], timeout=8)
            if info.get("Internal"):
                continue
            fs = (info.get("FilesystemType") or "").lower()
            if fs != "ntfs" and dev not in rw:
                continue  # exFAT / FAT32 也叫 Microsoft Basic Data，那些 macOS 本来就能写
            r = rw.get(dev)
            if r and r["alive"] and r["mounted"]:
                state, mount = "rw", r["mp"]
            else:
                mount = info.get("MountPoint") or ""
                state = "ro" if mount else "off"
            rows.append({"dev": dev, "whole": d.get("DeviceIdentifier"), "name": info.get("VolumeName") or p.get("VolumeName") or "NTFS",
                         "size": info.get("TotalSize") or info.get("Size") or p.get("Size") or 0, "mount": mount, "state": state,
                         "image": (info.get("BusProtocol") or "") == "Disk Image", "stale": bool(r and not (r["alive"] and r["mounted"]))})
    for r in rows:
        r["size_h"] = _human(r["size"])
    _cache[:] = [time.time(), rows]
    return rows


def rw_mounts():
    """给磁盘面板用：{挂载点: dev}，ntfs-3g 的挂载在 mount 里显示的不是 /dev/diskN，要靠这个认出来。"""
    return {r["mount"]: r["dev"] for r in (_cache[1] or []) if r["state"] == "rw"}


def ntfs_of(mount):
    """磁盘面板：这个挂载点是不是 NTFS 盘，是的话返回 {dev, state}。"""
    for r in _cache[1] or []:
        if r["mount"] == mount:
            return {"dev": r["dev"], "state": r["state"]}
    return None


def status():
    s = setup()
    with _lock:
        busy, last = _op["busy"], _op["last"]
    return {"setup": s, "disks": disks() if s["macos_ok"] else [], "busy": busy, "last": last,
            "healed": _healed(), "now": time.time()}


# ---------------------------------------------------------------- 操作（开启写入 / 改回只读 / 推出）

def _find(dev):
    for r in disks(0):
        if r["dev"] == dev:
            return r
    return None


def _admin_code(code, msg):
    """osascript 管理员脚本的退出码：用户取消是 -128；脚本失败时 osascript 报「… (N)」，N 是脚本退出码。"""
    if code == 0:
        return 0
    if "你取消了" in msg:
        return -128
    m = re.search(r"\((\d+)\)\s*$", msg or "")
    return int(m.group(1)) if m else 15


def _release(dev, r, eject):
    """改回只读 / 推出。Deck 开的可写盘：请 root 看守做（不用密码）；看守不在了才走要密码的兜底。
    系统自己的只读盘：普通用户身份 diskutil 推出 / 挂上。"""
    op = "eject" if eject else "ro"
    w = _rw().get(dev)
    if w and (w["alive"] or w["mounted"]):
        if _watcher(w, dev):
            req = os.path.join(STATE_DIR, "req-" + dev, "op")
            t0 = time.time()
            with open(req + ".tmp", "w") as f:
                f.write(op)
            os.replace(req + ".tmp", req)
            while time.time() - t0 < 150:
                time.sleep(0.5)
                res = _result(dev)
                if res and res["op"] == op and res["at"] >= int(t0):
                    return res["code"], res["why"]
            return 23, "timeout"
        c, line = _admin(HELPER, "release", dev, op, prompt="Deck 要卸下「%s」" % ((r or {}).get("name") or dev)[:40])
        return _admin_code(c, line), line
    whole = (r or {}).get("whole") or re.sub(r"s\d+$", "", dev)
    if eject:
        subprocess.run(["/bin/sync"], timeout=60)
        c, out, err = _run(["/usr/sbin/diskutil", "eject", whole], timeout=90)
        return (0 if c == 0 else 20), (err or out).strip()
    c, out, err = _run(["/usr/sbin/diskutil", "mount", dev], timeout=60)
    return (0 if c == 0 else 15), (err or out).strip()


def _do(dev, op):
    """后台跑，界面轮询 status() 看 busy / last。"""
    label = {"rw": "开启写入", "ro": "改回只读", "eject": "安全推出"}[op]
    r = _find(dev)
    name = r["name"] if r else dev
    ok, msg, code = False, "", 0
    try:
        if op == "rw":
            uid, gid = _uid()
            c, line = _admin(HELPER, "mount", dev, str(uid), str(gid), prompt="Deck 要开启「%s」的写入" % name[:40])
            code = _admin_code(c, line)
            ok = code == 0
            msg = "「%s」现在可以写了" % name if ok else MSG.get(code, "没成功：%s" % line[-160:])
        else:
            code, line = _release(dev, r, op == "eject")
            ok = code == 0
            done = "「%s」已推出，可以拔了" if op == "eject" else "「%s」已改回只读"
            msg = done % name if ok else MSG.get(code, "没成功：%s" % line[-160:])
    except Exception as e:  # noqa: BLE001
        ok, msg = False, "出错了：%s" % type(e).__name__
    _cache[0] = 0
    with _lock:
        _op["busy"] = None
        _op["last"] = {"dev": dev, "name": name, "op": op, "label": label, "ok": ok, "msg": msg, "code": code, "at": time.time()}


def act(dev, op):
    if op not in ("rw", "ro", "eject") or not re.match(r"^disk\d{1,3}s\d{1,3}$", str(dev or "")):
        return {"error": "参数不对"}
    if op == "rw":
        s = setup()
        if not s["ready"]:
            return {"error": MSG[4] if not (s["ntfs3g"] and s["helper"]) else "先在「系统设置 → 通用 → 登录项与扩展 → 文件系统扩展」里打开 macFUSE"}
    with _lock:
        if _op["busy"]:
            return {"error": "上一个操作还没做完，等它一下"}
        r = _find(dev)
        if not r:
            return {"error": "没找到这块 NTFS 盘，可能已经拔掉了"}
        _op["busy"] = {"dev": dev, "name": r["name"], "op": op, "at": time.time()}
    threading.Thread(target=_do, args=(dev, op), daemon=True).start()
    return status()


def wait(timeout=240):
    """Vesper 用：等当前操作做完，返回结果。"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        with _lock:
            if not _op["busy"]:
                return _op["last"]
        time.sleep(0.5)
    return None


# ---------------------------------------------------------------- 自愈
# 由 root 看守做（deck-ntfs-helper watch），见文件头。这里只把它做过的事给界面看（status()["healed"]）。


# ---------------------------------------------------------------- 安装

def _ilog(s):
    _inst["step"] = s
    _inst["log"].append("%s %s" % (time.strftime("%H:%M:%S"), s))
    del _inst["log"][:-40]
    print("NTFS 安装：%s" % s, flush=True)


def _admin(script, *args, prompt="Deck 要安装 NTFS 读写组件"):
    """弹系统的管理员密码框跑 root 脚本。参数经 argv 传、quoted form 包，不拼字符串。"""
    osa = ["on run argv", 'set cmd to "/bin/bash " & quoted form of (item 1 of argv)',
           "repeat with i from 2 to count of argv", 'set cmd to cmd & " " & quoted form of (item i of argv)', "end repeat",
           'do shell script cmd with prompt "%s" with administrator privileges' % prompt.replace('"', ""), "end run"]
    cmd = ["/usr/bin/osascript"]
    for line in osa:
        cmd += ["-e", line]
    code, out, err = _run(cmd + [script] + list(args), timeout=600)
    if code != 0 and ("-128" in err or "User canceled" in err or "用户已取消" in err):
        return code, "你取消了输入密码"
    return code, (err or out).strip()[-300:]


def _macfuse_pkg():
    """拿到 macFUSE 安装包：有 Homebrew 就 brew fetch（它自己校验下载）；挂上 dmg 找 pkg。签名在 root 脚本里再验一次。"""
    brew = next((p for p in ("/opt/homebrew/bin/brew", "/usr/local/bin/brew") if os.path.exists(p)), None)
    if not brew:
        raise RuntimeError("没有 Homebrew。先装 Homebrew（brew.sh），或者到 macfuse.github.io 下载 macFUSE 装好，再点一次")
    _ilog("正在下载 macFUSE…")
    code, out, err = _run([brew, "fetch", "--cask", "macfuse"], timeout=900, env=dict(os.environ, HOMEBREW_NO_AUTO_UPDATE="1"))
    if code != 0:
        raise RuntimeError("下载 macFUSE 失败：%s" % (err or out).strip()[-200:])
    code, out, _ = _run([brew, "--cache", "--cask", "macfuse"], timeout=60)
    dmg = out.strip().splitlines()[-1] if out.strip() else ""
    if not dmg.endswith(".dmg") or not os.path.exists(dmg):
        raise RuntimeError("没找到下载好的 macFUSE 安装包")
    mnt = os.path.join(BUILD_DIR, "macfuse-dmg")
    os.makedirs(mnt, exist_ok=True)
    _run(["/usr/bin/hdiutil", "detach", "-quiet", mnt], timeout=30)
    code, out, err = _run(["/usr/bin/hdiutil", "attach", "-nobrowse", "-readonly", "-noautoopen", "-mountpoint", mnt, dmg], timeout=120)
    if code != 0:
        raise RuntimeError("打不开 macFUSE 安装包：%s" % err.strip()[-200:])
    for root, _, files in os.walk(mnt):
        for f in files:
            if f.endswith(".pkg"):
                return os.path.join(root, f), mnt
        break
    for root, dirs, files in os.walk(mnt):
        for f in files + dirs:
            if f.endswith(".pkg"):
                return os.path.join(root, f), mnt
    raise RuntimeError("macFUSE 安装包里没找到 .pkg")


def _install():
    _inst.update(state="running", error="", at=time.time(), log=[])
    mnt = None
    try:
        if _macos_major() < 26:
            raise RuntimeError("NTFS 写入要 macOS 26 以上（用 macFUSE 的 FSKit 模式，不装内核扩展）")
        if _run(["/usr/bin/xcode-select", "-p"], timeout=5)[0] != 0:
            _run(["/usr/bin/xcode-select", "--install"], timeout=10)
            raise RuntimeError("要先装苹果的命令行工具（编译 ntfs-3g 用）。已经弹出安装窗口，装完再点一次")
        os.makedirs(BUILD_DIR, exist_ok=True)
        if not os.path.isdir(MACFUSE):
            pkg, mnt = _macfuse_pkg()
            _ilog("等你输入 Mac 密码，安装 macFUSE…")
            code, msg = _admin(os.path.join(NTFS_DIR, "install-root.sh"), "macfuse", pkg)
            if code != 0:
                raise RuntimeError("macFUSE 没装上：%s" % msg)
        _ilog("正在编译 ntfs-3g（1～3 分钟）…")
        code, out, err = _run(["/bin/bash", os.path.join(NTFS_DIR, "build-ntfs3g.sh"), BUILD_DIR], timeout=1200)
        binary = os.path.join(BUILD_DIR, "out", "bin", "ntfs-3g")
        if code != 0 or not os.path.exists(binary):
            raise RuntimeError("ntfs-3g 编译失败：%s" % (err or out).strip()[-240:])
        _ilog("等你输入 Mac 密码，装 NTFS 助手…")
        code, msg = _admin(os.path.join(NTFS_DIR, "install-root.sh"), "core", binary, os.path.join(NTFS_DIR, "deck-ntfs-helper"))
        if code != 0:
            raise RuntimeError("NTFS 助手没装上：%s" % msg)
        if _fskit() != "on":
            _ilog("最后一步：在系统设置里打开 macFUSE")
            subprocess.run(["/usr/bin/open", FSKIT_PANE], timeout=10)
        else:
            _ilog("装好了")
        _inst["state"] = "done"
    except Exception as e:  # noqa: BLE001
        _inst.update(state="error", error=str(e)[:400])
        _ilog("没装完：%s" % str(e)[:200])
    finally:
        if mnt:
            _run(["/usr/bin/hdiutil", "detach", "-quiet", mnt], timeout=30)
        _inst["at"] = time.time()


def install():
    if _inst["state"] == "running":
        return status()
    threading.Thread(target=_install, daemon=True, name="ntfs-install").start()
    time.sleep(0.2)
    return status()


def open_settings():
    subprocess.run(["/usr/bin/open", FSKIT_PANE], timeout=10)
    return {"ok": True}


def uninstall():
    """卸掉 Deck 装的 NTFS 助手和 ntfs-3g（移进废纸篓，不删）；macFUSE 是公共组件，别的软件可能在用，不动。"""
    if any(r["state"] == "rw" for r in disks(0)):
        return {"error": "还有盘开着写入，先改回只读或推出"}
    import pwd
    user = pwd.getpwuid(os.getuid()).pw_name
    code, msg = _admin(os.path.join(NTFS_DIR, "install-root.sh"), "remove", user, prompt="Deck 要移除 NTFS 读写组件")
    _cache[0] = 0
    return dict(status(), ok=code == 0, error=None if code == 0 else msg)


def install_log():
    return {"log": list(_inst["log"]), **{k: _inst[k] for k in ("state", "step", "error")}}
