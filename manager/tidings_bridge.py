#!/usr/bin/env python3
"""Deck ⇄ Tidings 分工（12-07）：搭在 Vesper 记忆同步（memsync.py）的同一条通道上，每 5 分钟顺手做三件事。

三端分工：手机（Tidings 网页）管看和判断；Tidings 服务器 24 小时抓取/打分/日报/推送；Mac（Deck）管在 Mac 上做。
Mac 在线时才做下面这些，Mac 关机或睡着时 Tidings 服务器和手机照常，什么都不会坏：
1. 手机收藏 → 存到 ~/Library/Application Support/Deck/tidings/saved.json，Deck 资讯页「手机收藏」和 Vesper（phone_saved）接着看；
2. Mac 上的重要事件 → 推到手机。只推两类：Agent 做完了、磁盘剩余不到 10%；同一件事有冷却，Tidings 服务器那边还有每小时上限和勿扰；
3. 日报口播 → 用 Vesper 的声音（本机语音服务 127.0.0.1:8778 的 /tts/preview）一句句合成，afconvert 转成 m4a 传回 Tidings 服务器，
   手机锁屏也能听。不花 API；语音服务没开就跳过（手机退回自带朗读）。

不影响别的软件（铁律）：
- 只读 Agent 进度小文件和磁盘容量，不碰别的程序；
- 口播一句一句交给本机语音服务合成，句与句之间歇一下，一期最多 3 分钟、超时就放弃；语音服务正在说话（Vesper 在回答你）时先不做，下一轮再说；
- 每一步单独 try，出任何错只记日志，不影响记忆同步本身。
只用标准库，兼容 macOS 自带 python3 (3.9)。
"""
import base64
import io
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import wave

SUPPORT = os.path.expanduser("~/Library/Application Support/Deck")
DIR = os.path.join(SUPPORT, "tidings")
SAVED = os.path.join(DIR, "saved.json")
STATE = os.path.join(DIR, "bridge.json")
VOICE = "http://127.0.0.1:8778"
DISK_LOW = 0.10            # 剩余不到 10% 算快满
AGENT_FRESH = 20 * 60      # 只报最近 20 分钟内做完的
AUDIO_BUDGET = 180         # 一期口播最多花 3 分钟合成
MAX_SAVED = 500


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(path, obj):
    os.makedirs(DIR, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=DIR, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


# ---------- 1. 手机收藏 ----------
def pull_saved(conf, http, log):
    st = _load(STATE, {})
    code, res = http(conf, "GET", "/api/mem/saved?since=%f" % float(st.get("saved_since", 0)))
    if code != 200:
        return
    cur = {str(x["id"]): x for x in _load(SAVED, {"items": []}).get("items", []) if isinstance(x, dict) and "id" in x}
    for it in res.get("items") or []:
        if isinstance(it, dict) and it.get("id") is not None:
            cur[str(it["id"])] = {k: it.get(k) for k in ("id", "title", "summary", "url", "source_label", "tickers", "saved", "note", "published")}
    alive = {str(i) for i in res.get("ids") or []}
    if isinstance(res.get("ids"), list):
        cur = {k: v for k, v in cur.items() if k in alive}   # 手机上取消收藏的，这边也去掉
    items = sorted(cur.values(), key=lambda x: -(x.get("saved") or 0))[:MAX_SAVED]
    _save(SAVED, {"updated": time.time(), "items": items})
    if res.get("items"):
        st["saved_since"] = max(float(x.get("saved") or 0) for x in res["items"]) - 1
        _save(STATE, st)
        log("手机收藏：新 %d 条，共 %d 条" % (len(res["items"]), len(items)))


def saved_items(limit=50):
    """给 Deck 资讯页和 Vesper 用。"""
    d = _load(SAVED, {"items": []})
    return {"updated": d.get("updated") or 0, "items": (d.get("items") or [])[:limit]}


# ---------- 2. Mac 上的重要事件 ----------
def _agent_events():
    try:
        import agentpace   # 同目录；读 Agent 进度小文件
        ts = agentpace.tasks()
    except Exception:   # noqa: BLE001  进度功能没开/出错：就当没有
        return []
    now = time.time()
    out = []
    for t in ts:
        if t.get("state") != "done" or now - (t.get("at") or 0) > AGENT_FRESH:
            continue
        what = t.get("task") or os.path.basename(str(t.get("project") or "").rstrip("/")) or "一个任务"
        out.append({"kind": "agent_done", "key": "%s:%s:%d" % (t.get("agent"), t.get("id"), int(t.get("since") or 0)),
                    "title": "%s 做完了：%s" % (t.get("agent_name") or "Agent", what)[:60],
                    "body": "详情在 Deck 上看"})
    return out


def _disk_event():
    try:
        u = shutil.disk_usage("/System/Volumes/Data" if os.path.isdir("/System/Volumes/Data") else "/")
    except OSError:
        return None
    if not u.total or u.free / u.total >= DISK_LOW:
        return None
    gb = u.free / 1e9
    return {"kind": "disk_low", "key": "mac", "title": "Mac 磁盘快满了：只剩 %.0f GB" % gb,
            "body": "在 Deck 磁盘面板看谁在变大，清理也在 Deck 上做"}


def push_events(conf, http, log):
    st = _load(STATE, {})
    sent = st.get("sent") or {}
    now = time.time()
    sent = {k: v for k, v in sent.items() if now - v < 7 * 86400}
    evs = _agent_events()
    d = _disk_event()
    if d:
        evs.append(d)
    for ev in evs:
        if ev["key"] in sent and (ev["kind"] != "disk_low" or now - sent[ev["key"]] < 6 * 3600):
            continue
        code, res = http(conf, "POST", "/api/mem/event", ev)
        if code == 200:
            sent[ev["key"]] = now
            log("Mac 事件 %s：%s" % (ev["kind"], "已推到手机" if res.get("pushed") else "已记下（勿扰/静音/冷却中）"))
    st["sent"] = sent
    _save(STATE, st)


# ---------- 3. 日报口播（Vesper 的声音） ----------
def _voice_idle():
    """语音服务开着、而且 Vesper 这会儿没在听/想/说。返回 None = 没开，False = 忙，True = 可以。"""
    try:
        with urllib.request.urlopen(VOICE + "/status", timeout=3) as r:
            st = json.loads(r.read() or b"{}")
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return st.get("state") in (None, "idle")


def _synth(text):
    req = urllib.request.Request(VOICE + "/tts/preview", data=json.dumps({"text": text[:200], "play": False}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        if r.status != 200 or "audio/wav" not in (r.headers.get("Content-Type") or ""):
            raise RuntimeError("tts %s" % r.status)
        return r.read()


def _join_wavs(parts, gap=0.35):
    """把一句句的 wav 接成一段，句间留 0.35 秒停顿。"""
    out, params = io.BytesIO(), None
    frames = []
    for b in parts:
        with wave.open(io.BytesIO(b)) as w:
            p = (w.getnchannels(), w.getsampwidth(), w.getframerate())
            if params and p != params:
                continue
            params = p
            frames.append(w.readframes(w.getnframes()))
            frames.append(b"\0" * int(p[2] * gap) * p[0] * p[1])
    if not params:
        return b""
    with wave.open(out, "wb") as w:
        w.setnchannels(params[0]); w.setsampwidth(params[1]); w.setframerate(params[2])
        w.writeframes(b"".join(frames))
    return out.getvalue()


def make_audio(conf, http, log):
    code, res = http(conf, "GET", "/api/mem/tasks")
    if code != 200 or not res.get("audio"):
        return
    idle = _voice_idle()
    if idle is None:
        log("口播：语音服务没开，跳过（手机会用自带朗读）")
        return
    if not idle:
        return   # Vesper 正在和你说话，下一轮再做
    if not shutil.which("afconvert"):
        return
    for task in res["audio"][:1]:   # 一次只做一期，下一轮再做下一期
        t0 = time.time()
        parts = []
        for line in task.get("script") or []:
            if time.time() - t0 > AUDIO_BUDGET:
                log("口播：超时放弃 %s" % task.get("digest_id"))
                return
            line = str(line).strip()
            if line:
                if _voice_idle() is False:
                    log("口播：Vesper 开始说话了，先停，下一轮再做")
                    return
                parts.append(_synth(line))
                time.sleep(0.3)   # 歇一下，不一直占着 GPU
        wav = _join_wavs(parts)
        if not wav:
            return
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = os.path.join(tmp, "a.wav"), os.path.join(tmp, "a.m4a")
            with open(src, "wb") as f:
                f.write(wav)
            subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "64000", src, dst],
                           check=True, timeout=60, capture_output=True)
            with open(dst, "rb") as f:
                data = f.read()
        code, _ = http(conf, "POST", "/api/mem/audio", {"digest_id": task["digest_id"], "data": base64.b64encode(data).decode()})
        log("口播：%s %s（%.0f 秒合成，%d KB）" % (task.get("title"), "已传回" if code == 200 else "上传失败 %s" % code,
                                             time.time() - t0, len(data) // 1024))


def run(conf, http, log):
    """memsync 每轮同步记忆之后调用；每一步独立，出错只记日志。"""
    for step in (pull_saved, push_events, make_audio):
        try:
            step(conf, http, log)
        except Exception as e:   # noqa: BLE001
            log("Tidings 分工 %s 出错：%s" % (step.__name__, type(e).__name__))
