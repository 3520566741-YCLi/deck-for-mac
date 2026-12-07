#!/usr/bin/env python3
"""Vesper 记忆同步：Mac 上 Deck 的 friday.db（memories 表）⇄ Tidings 服务器的记忆中心。

让手机上的 Vesper（资讯雷达网页）和 Mac 上 Deck 里的 Vesper 共用一份长期记忆。
12-07 起同一条通道还顺手做 Tidings 分工（手机收藏给 Deck、Mac 重要事件推到手机、Vesper 声音口播），见 tidings_bridge.py。
- 独立小程序，不改 Vesper（assistant.py）的任何代码；只读写 friday.db 的 memories 表；
- 第一次写入前用 SQLite 备份接口把 friday.db 完整备份一份（memsync-backups/），以后每天导出一份记忆 JSON；
- 冲突规则：谁的更新时间新听谁的；删除也同步（对方删了这边也删）；
- 配对：本机生成随机令牌，只把哈希发给 Tidings 服务器，用户在手机网页点“允许”后才生效；令牌只存本机（权限 600）；
- launchd 每 5 分钟跑一次，低优先级，几毫秒就结束，不影响别的软件；Tidings 服务器连不上就跳过，下次再试。

用法：
  python3 memsync.py pair https://<机器名>.<tailnet>.ts.net:8443   配对（之后去手机网页点允许）
  python3 memsync.py run                                                 同步一次
  python3 memsync.py status                                              看状态
  python3 memsync.py install                                             装 launchd（每 5 分钟）
  python3 memsync.py uninstall                                           停掉并把 plist 移到废纸篓
只用 Python 标准库。
"""
import hashlib
import json
import os
import platform
import secrets
import shutil
import sqlite3
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

SUPPORT = os.path.expanduser("~/Library/Application Support/Deck")
FRIDAY_DB = os.path.join(SUPPORT, "friday.db")
CONF = os.path.join(SUPPORT, "memsync.json")
MAP_DB = os.path.join(SUPPORT, "memsync.db")
BACKUPS = os.path.join(SUPPORT, "memsync-backups")
LOG = os.path.join(SUPPORT, "memsync.log")
LABEL = "io.github.deckformac.deck.memsync"
PLIST = os.path.expanduser("~/Library/LaunchAgents/%s.plist" % LABEL)
MAX_TEXT = 300


def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 512 * 1024:   # 日志只留最近一段
            os.replace(LOG, LOG + ".1")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    if sys.stdout.isatty():
        print(line)


def load_conf():
    try:
        with open(CONF, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_conf(c):
    os.makedirs(SUPPORT, exist_ok=True)
    tmp = CONF + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
    os.replace(tmp, CONF)


def _ctx():
    try:
        import certifi  # noqa
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def http(conf, method, path, body=None, auth=True):
    headers = {"X-Radar": "1", "Content-Type": "application/json", "User-Agent": "deck-memsync/1"}
    if auth:
        headers["Authorization"] = "Bearer " + conf["token"]
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(conf["url"].rstrip("/") + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20, context=_ctx()) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


# ---------- 本机两边的库 ----------
def friday():
    db = sqlite3.connect(FRIDAY_DB, timeout=15)
    db.execute("PRAGMA busy_timeout=15000")
    return db


def mapdb():
    db = sqlite3.connect(MAP_DB, timeout=15)
    db.execute("CREATE TABLE IF NOT EXISTS map (local_id INTEGER PRIMARY KEY, uid TEXT UNIQUE NOT NULL, updated REAL NOT NULL, text TEXT NOT NULL)")
    try:
        os.chmod(MAP_DB, 0o600)
    except OSError:
        pass
    return db


def backup_once(conf):
    """第一次写 friday.db 前完整备份一份；之后每天导出一份记忆 JSON（都留着，不删）。"""
    os.makedirs(BACKUPS, mode=0o700, exist_ok=True)
    if not conf.get("full_backup"):
        dest = os.path.join(BACKUPS, "friday-%s.db" % time.strftime("%Y%m%d-%H%M%S"))
        src = friday()
        out = sqlite3.connect(dest)
        with out:
            src.backup(out)
        out.close()
        src.close()
        os.chmod(dest, 0o600)
        conf["full_backup"] = dest
        save_conf(conf)
        log("已完整备份 friday.db → %s" % dest)
    day = os.path.join(BACKUPS, "memories-%s.json" % time.strftime("%Y%m%d"))
    if not os.path.exists(day):
        db = friday()
        rows = db.execute("SELECT id, text, kind, created, updated FROM memories").fetchall()
        db.close()
        fd = os.open(day, os.O_WRONLY | os.O_CREAT, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump([dict(zip(("id", "text", "kind", "created", "updated"), r)) for r in rows], f, ensure_ascii=False)


def sync(conf):
    if not os.path.exists(FRIDAY_DB):
        log("找不到 friday.db（Deck 还没用过 Vesper？），跳过")
        return 0
    code, info = http(conf, "GET", "/api/mem/sync?since=%f" % float(conf.get("last_pull", 0)))
    if code == 403:
        log("等待在手机网页“我的 → 记忆同步”里点允许")
        return 0
    if code == 401:
        log("Tidings 服务器不认这台设备了（被移除？），请重新配对：python3 memsync.py pair <网址>")
        return 1
    if code != 200:
        log("Tidings 服务器返回 %s，下次再试" % code)
        return 1
    backup_once(conf)
    fdb, mdb = friday(), mapdb()
    now = time.time()
    try:
        local = {r[0]: {"text": r[1], "kind": r[2] or "", "created": r[3] or now, "updated": r[4] or now}
                 for r in fdb.execute("SELECT id, text, kind, created, updated FROM memories")}
        mapped = {r[0]: {"uid": r[1], "updated": r[2], "text": r[3]} for r in mdb.execute("SELECT local_id, uid, updated, text FROM map")}
        # 0. 本机删掉的先记成墓碑（必须最先做：SQLite 会复用删掉的 id，晚了会和新插入的记忆搞混）
        push, tombs = [], set()
        for lid in [i for i in mapped if i not in local]:
            mp = mapped.pop(lid)
            push.append({"uid": mp["uid"], "text": mp["text"], "updated": now, "deleted": 1})
            tombs.add(mp["uid"])
            mdb.execute("DELETE FROM map WHERE local_id=?", (lid,))
        by_uid = {m["uid"]: lid for lid, m in mapped.items()}

        # 1. 处理对方的改动（拉下来的），再算本机要推的
        applied = 0
        for it in info.get("items") or []:
            uid, upd = it.get("uid"), float(it.get("updated") or 0)
            if uid in tombs:
                continue   # 本机刚删的，以本机为准
            text = str(it.get("text") or "").strip()[:MAX_TEXT]
            lid = by_uid.get(uid)
            if lid is not None:
                if upd <= mapped[lid]["updated"]:
                    continue
                if lid in local and local[lid]["updated"] > upd:
                    continue   # 本机改得更新，下面会推上去
                if it.get("deleted"):
                    fdb.execute("DELETE FROM memories WHERE id=?", (lid,))
                    mdb.execute("DELETE FROM map WHERE local_id=?", (lid,))
                    local.pop(lid, None)
                    mapped.pop(lid, None)
                else:
                    fdb.execute("UPDATE memories SET text=?, kind=?, updated=? WHERE id=?", (text, it.get("kind") or None, upd, lid))
                    mdb.execute("UPDATE map SET updated=?, text=? WHERE local_id=?", (upd, text, lid))
                    local[lid] = dict(local.get(lid) or {}, text=text, updated=upd)
                    mapped[lid].update(updated=upd, text=text)
                applied += 1
            elif not it.get("deleted") and text:
                same = next((i for i, m in local.items() if m["text"] == text and i not in mapped), None)
                if same is None:
                    cur = fdb.execute("INSERT INTO memories (text, kind, created, updated) VALUES (?,?,?,?)",
                                      (text, it.get("kind") or None, float(it.get("created") or upd), upd))
                    same = cur.lastrowid
                    local[same] = {"text": text, "kind": it.get("kind") or "", "created": upd, "updated": upd}
                    applied += 1
                mdb.execute("INSERT OR REPLACE INTO map VALUES (?,?,?,?)", (same, uid, upd, text))
                mapped[same] = {"uid": uid, "updated": upd, "text": text}
                by_uid[uid] = same

        # 2. 本机的新增、修改推上去（删除在第 0 步）
        for lid, m in local.items():
            if lid not in mapped:
                uid = uuid.uuid4().hex
                push.append({"uid": uid, "text": m["text"][:MAX_TEXT], "kind": m["kind"], "created": m["created"], "updated": m["updated"]})
                mdb.execute("INSERT INTO map VALUES (?,?,?,?)", (lid, uid, m["updated"], m["text"]))
            elif m["updated"] > mapped[lid]["updated"] or m["text"] != mapped[lid]["text"]:
                upd = max(m["updated"], mapped[lid]["updated"] + 0.001)
                push.append({"uid": mapped[lid]["uid"], "text": m["text"][:MAX_TEXT], "kind": m["kind"], "created": m["created"], "updated": upd})
                mdb.execute("UPDATE map SET updated=?, text=? WHERE local_id=?", (upd, m["text"], lid))
        if push:
            code, res = http(conf, "POST", "/api/mem/sync", {"items": push})
            if code != 200:
                raise RuntimeError("推送失败 %s" % code)
        fdb.commit()
        mdb.commit()
        conf["last_pull"] = max(0.0, float(info.get("now") or now) - 5)   # 留 5 秒重叠，别漏
        conf["last_ok"] = now
        save_conf(conf)
        if applied or push:
            log("同步完成：拉下 %d 条，推上 %d 条" % (applied, len(push)))
        return 0
    except Exception as e:   # 出错就整批回滚，下次重来
        fdb.rollback()
        mdb.rollback()
        log("同步出错，已回滚：%s" % type(e).__name__)
        return 1
    finally:
        fdb.close()
        mdb.close()


def pair(url):
    if not (url.startswith("https://") or url.startswith("http://127.0.0.1")):
        print("网址要以 https:// 开头，例如 https://<机器名>.<tailnet>.ts.net:8443")
        return 2
    tok = secrets.token_urlsafe(32)
    conf = {"url": url.rstrip("/"), "token": tok}
    code, res = http(conf, "POST", "/api/mem/pair", {"name": platform.node()[:40] or "Mac",
                                                     "token_hash": hashlib.sha256(tok.encode()).hexdigest()}, auth=False)
    if code != 200:
        print("配对申请失败：%s %s" % (code, res.get("error", "")))
        return 1
    old = load_conf()
    conf.update({k: v for k, v in old.items() if k in ("full_backup",)})
    conf["device"] = res.get("device")
    save_conf(conf)
    print("已申请配对（设备 %s）。请在手机网页“我的 → 记忆同步”里点“允许”，然后运行 python3 memsync.py run" % conf["device"])
    return 0


def install():
    py = sys.executable
    me = os.path.abspath(__file__)
    plist = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>%s</string>
<key>ProgramArguments</key><array><string>%s</string><string>%s</string><string>run</string></array>
<key>StartInterval</key><integer>300</integer>
<key>RunAtLoad</key><true/>
<key>Nice</key><integer>10</integer>
<key>LowPriorityIO</key><true/>
<key>ProcessType</key><string>Background</string>
<key>StandardOutPath</key><string>/dev/null</string>
<key>StandardErrorPath</key><string>%s</string>
</dict></plist>
""" % (LABEL, py, me, LOG + ".err")
    os.makedirs(os.path.dirname(PLIST), exist_ok=True)
    with open(PLIST, "w") as f:
        f.write(plist)
    uid = os.getuid()
    subprocess.run(["launchctl", "bootout", "gui/%d/%s" % (uid, LABEL)], capture_output=True)
    r = subprocess.run(["launchctl", "bootstrap", "gui/%d" % uid, PLIST], capture_output=True, text=True)
    print("已安装，每 5 分钟同步一次" if r.returncode == 0 else "launchctl 出错：%s" % r.stderr.strip())
    return r.returncode


def uninstall():
    subprocess.run(["launchctl", "bootout", "gui/%d/%s" % (os.getuid(), LABEL)], capture_output=True)
    if os.path.exists(PLIST):
        trash = os.path.expanduser("~/.Trash/%s-%s.plist" % (LABEL, time.strftime("%Y%m%d%H%M%S")))
        shutil.move(PLIST, trash)   # 只移到废纸篓，不直接删
        print("已停止，plist 移到了废纸篓")
    return 0


def status():
    conf = load_conf()
    if not conf:
        print("还没配对")
        return 0
    last = conf.get("last_ok")
    print("Tidings 服务器：%s\n设备：%s\n上次成功同步：%s\n完整备份：%s\nlaunchd：%s" % (
        conf.get("url"), conf.get("device"), time.strftime("%m-%d %H:%M", time.localtime(last)) if last else "还没有",
        conf.get("full_backup") or "还没有", "已安装" if os.path.exists(PLIST) else "没装"))
    return 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "run"
    if cmd == "pair" and len(argv) > 2:
        return pair(argv[2])
    if cmd == "run":
        conf = load_conf()
        if not conf.get("token"):
            log("还没配对，跳过")
            return 0
        rc = sync(conf)
        try:   # 12-07：同一条通道顺手做 Tidings 分工（手机收藏、Mac 事件推送、Vesper 声音口播），出错不影响记忆同步
            import tidings_bridge
            tidings_bridge.run(conf, http, log)
        except Exception as e:   # noqa: BLE001
            log("Tidings 分工没跑：%s" % type(e).__name__)
        return rc
    if cmd == "install":
        return install()
    if cmd == "uninstall":
        return uninstall()
    if cmd == "status":
        return status()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
