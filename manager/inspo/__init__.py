"""网页灵感库（Deck 第四个页签「灵感库」，要的；注意：这里的「库」是收藏网站的资料库，不是代码仓库）。

做什么：
- 种子：inspo/seed.json 里他收录的 40 个站点 + 1 篇做法文章，第一次运行原样导入（编号、核实标记 ✓◐?、说明都不改）。
- 每个站点只有「收藏 / 删除」两个操作（：收藏就是保留；不要「喜欢点」）。
  首页放还没收藏的站和每天新收录的「待决定」；点了收藏就只在「收藏」页，不再出现在首页。
  删除只是挪进「已删除」，随时能放回，绝不真删（用户的铁律）。旧数据里的喜欢点、备注原样留在文件里，只是不再显示。
- 每天一次：Vesper 用 DeepSeek 联网搜索（官方 /v1/tools/search）找候选 → DeepSeek 挑一个最值得学的新站 →
  本机真去打开核实 → 收进来，状态「待决定」，等他收藏或删除。不与库里已有（包括已删除）的站重复。
  只在 DeepSeek 非高峰时段跑；钱记在 Vesper 账本的 inspo 来源（FRIDAY.usage_cb）；每天有预算上限。
- 后台慢慢检查每个站还能不能打开、顺手取预览图（og:image），一个一个来，不抢网络和 CPU。

自愈：每日任务有总时限，卡住超过 15 分钟看门狗会把它放掉（迟到的结果作废），失败按 30 分钟、1、2 小时退避，一天最多试 3 次。
安全：本机去打开的网址只允许 http/https 公网地址（挡 127.0.0.1、局域网、169.254 之类，防止被借道访问内网），跟随跳转时每一跳都再查一次。

只用标准库。数据：~/Library/Application Support/Deck/inspo/library.json
"""
import ipaddress
import json
import os
import re
import socket
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from html import unescape

import deckos  # noqa: E402  manager/deckos.py

HERE = os.path.dirname(os.path.abspath(__file__))
SUPPORT = deckos.support("Deck", "inspo")
LIB = os.path.join(SUPPORT, "library.json")
USAGE = os.path.join(SUPPORT, "usage.json")
BJ = timezone(timedelta(hours=8))

STATES = ("pending", "inbox", "fav", "deleted")   # pending=每日新收录待决定、inbox=首页还没收藏、fav=收藏
STATE_ZH = {"pending": "待决定", "inbox": "首页（还没收藏）", "fav": "收藏", "deleted": "已删除"}
HOME = ("pending", "inbox")   # 首页显示的状态
MARKS = ("✓", "◐", "?", "")
USD_CNY = 7.2
SEARCH_USD = 0.00075          # DeepSeek 搜索接口每次成功的价钱（失败和空结果不收）
RECHECK_DAYS = 30             # 站点能否打开：30 天复查一次
WATCHDOG = 15 * 60            # 每日任务最长 15 分钟，超过就当卡死
MAX_TRIES = 3                 # 每天最多试 3 次

# 每天换着搜：两条，一条看当天的「主题」，一条看最新获奖站
QUERIES = [
    "Awwwards Site of the Day WebGL 3D website {y}",
    "FWA of the Day interactive website {y}",
    "Codrops {y} case study scroll animation WebGL website",
    "best 3D portfolio website Three.js {y} award",
    "brand website intro animation page transition award {y}",
    "scrollytelling interactive story website award {y}",
    "creative agency website WebGL hero {y} site of the day",
    "WebGPU interactive website experiment {y}",
    "kinetic typography website award {y}",
    "product launch landing page 3D scroll award {y}",
]
TOPIC_HINT = ["3D 小场景、WebGL", "获奖互动站", "技术拆解里的实站", "3D 作品集", "品牌片头、转场",
              "滚动叙事", "工作室官网首屏", "WebGPU 实验", "动态字体", "产品发布官网"]

PICK_SYSTEM = """你帮一位设计师维护「网页灵感库」：收集动效、片头、滚动叙事、3D 小场景、官网设计方案做得好、值得学手法的网站。
你会收到：库里已有的站（不能重复）、今天联网搜索到的候选（每条：编号｜标题｜网址｜摘要）。

任务：从候选里挑最多 3 个「真正的网站本身」（不是介绍它的文章或榜单页，除非它是一篇讲清做法的技术拆解，分类用 learn），按值得学的程度排序。
硬规定：
- 网址只能照抄候选的网址，或候选摘要里原样出现的网址；不许自己拼、不许猜。没有合适的就少给，宁缺毋滥。
- 不能和已有站同一个网站（同域名就算重复）。
- 不要编造：摘要里没说的动效细节、获奖、技术栈不要写；只能推测的要写「推测」或「据摘要」。
- 中文大白话，简短。

只输出 JSON：
{"picks": [{"url": "", "name": "站名（中文可加括号说明）", "name_en": "英文站名",
  "cat": "3d|story|intro|micro|hub|learn",
  "desc": "一句话说明，像清单里那样，不超过 60 字", "desc_en": "same in English",
  "why": "为什么值得学：学它哪个手法、适合官网哪一段（递名片/看懂/预约），不超过 70 字", "why_en": "same in English",
  "tech": ["推测用到的技术，如 Three.js、GSAP ScrollTrigger、Lenis、WebGL 着色器、预渲染视频拖帧，最多 4 个"],
  "src": "候选编号"}]}
分类：3d=3D 小场景/小世界（模型质感），story=讲故事/滚动叙事，intro=品牌片头/首屏/转场，micro=小而精的交互，hub=灯塔站（找更多），learn=学做法的文章。"""


def _now():
    return datetime.now(BJ)


def _write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _s(v, n):
    v = re.sub(r"\s+", " ", "" if v is None else str(v)).strip()
    return v if len(v) <= n else v[: n - 1] + "…"


def norm_url(u):
    u = str(u or "").strip()
    if not re.match(r"^https?://", u, re.I):
        if re.match(r"^[\w.-]+\.[a-z]{2,}(/|$)", u, re.I):
            u = "https://" + u
        else:
            return None
    try:
        p = urllib.parse.urlsplit(u)
    except ValueError:
        return None
    if p.scheme.lower() not in ("http", "https") or not p.hostname or p.username or p.password:
        return None
    if len(u) > 500:
        return None
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", p.query, ""))


def site_key(u):
    """去重用：域名去掉 www；路径只看第一段（neal.fun/deep-sea 和 neal.fun/space 算两个，根路径的站占住整个域名）。"""
    try:
        p = urllib.parse.urlsplit(u)
    except ValueError:
        return ("", "")
    host = (p.hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    seg = [x for x in (p.path or "/").split("/") if x]
    return host, (seg[0].lower() if seg else "")


def dup_of(u, sites):
    """和库里哪个站算同一个（找不到返回 None）。"""
    h, s = site_key(u)
    for x in sites:
        h2, s2 = site_key(x.get("url", ""))
        if h2 == h and (not s or not s2 or s == s2):
            return x
    return None


def is_dup(u, sites):
    return not site_key(u)[0] or dup_of(u, sites) is not None


# ---------------- 安全地打开一个网页 ----------------

class _Blocked(Exception):
    pass


def _public_host(host):
    """只放行公网地址：域名解析出来的每个 IP 都必须是公网的。"""
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError, OSError):
        raise _Blocked("域名解析不了")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not ip.is_global or ip.is_multicast:
            raise _Blocked("不是公网地址")
    return True


class _Redirect(urllib.request.HTTPRedirectHandler):
    max_redirections = 4

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        nu = norm_url(urllib.parse.urljoin(req.full_url, newurl))
        if not nu:
            raise _Blocked("跳转到了不支持的地址")
        _public_host(urllib.parse.urlsplit(nu).hostname)
        return super().redirect_request(req, fp, code, msg, headers, nu)


_OPENER = urllib.request.build_opener(_Redirect, urllib.request.HTTPSHandler, urllib.request.HTTPHandler)
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15"


def fetch_check(url, timeout=12, max_bytes=400_000):
    """打开网页看看：能不能开、标题、预览图、页面正文有多少字（判断是不是靠脚本画的）。"""
    out = {"at": int(time.time()), "ok": False, "code": None, "title": "", "img": "", "text": 0, "err": ""}
    u = norm_url(url)
    if not u:
        out["err"] = "网址不对"
        return out
    try:
        _public_host(urllib.parse.urlsplit(u).hostname)
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
                                                 "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
        with _OPENER.open(req, timeout=timeout) as r:  # noqa: S310  已限制为公网 http(s)
            out["code"] = r.status
            ctype = (r.headers.get("Content-Type") or "").lower()
            raw = r.read(max_bytes)
            final = r.geturl()
        out["ok"] = 200 <= (out["code"] or 0) < 400
        if "html" not in ctype and not raw.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
            out["text"] = 0
            return out
        cs = re.search(r"charset=([\w-]+)", ctype)
        try:
            html = raw.decode(cs.group(1) if cs else "utf-8", "replace")
        except LookupError:   # 网站报了个不认识的编码
            html = raw.decode("utf-8", "replace")
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        out["title"] = _s(unescape(m.group(1)), 120) if m else ""
        img = None
        for prop in ("og:image", "og:image:url", "twitter:image", "twitter:image:src"):
            m = re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]*>' % re.escape(prop), html, re.I)
            if m:
                c = re.search(r'content=["\']([^"\']+)["\']', m.group(0), re.I)
                if c:
                    img = c.group(1)
                    break
        if img:
            iu = norm_url(urllib.parse.urljoin(final, unescape(img).strip()))
            out["img"] = iu if iu and iu.startswith("https://") else ""
        body = re.sub(r"<(script|style|noscript|svg|template)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
        body = re.sub(r"<[^>]+>", " ", body)
        out["text"] = len(re.sub(r"\s+", "", unescape(body)))
    except urllib.error.HTTPError as e:
        out["code"] = e.code
        out["err"] = "HTTP %s" % e.code
    except _Blocked as e:
        out["err"] = str(e)
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError, ValueError) as e:
        out["err"] = "打不开（%s）" % type(getattr(e, "reason", e)).__name__
    return out


def _online():
    """这台 Mac 现在能上网吗（解析两个大站的域名，任一成功就算）。"""
    for h in ("www.apple.com", "www.baidu.com"):
        try:
            socket.getaddrinfo(h, 443, proto=socket.IPPROTO_TCP)
            return True
        except (socket.gaierror, OSError):
            continue
    return False


def mark_from_check(c):
    """按用户定的标记含义给新站打标：读到正文 ✓；能开但几乎没正文（靠脚本画）◐；被站点拒绝 ?；打不开 None（不收）。"""
    if c.get("ok"):
        return "✓" if c.get("text", 0) >= 500 else "◐"
    if c.get("code") in (401, 403, 429, 503):
        return "?"
    return None


# ---------------- 灵感库 ----------------

class InspoLib:
    def __init__(self, cfg=None, deepseek_key=None, search=None, usage_cb=None, log=None):
        self.cfg = dict(cfg or {})
        self.key = deepseek_key or (lambda: None)
        self.search = search            # q -> DeepSeek 搜索接口的原始返回（由 server.py 接到 FRIDAY._ds_tool）
        self.usage_cb = usage_cb or (lambda u: None)
        self.log = log or (lambda m: print(m, flush=True))
        self.budget = float(self.cfg.get("daily_budget_cny", 0.2))
        self.lock = threading.RLock()
        self.job = {"busy": False, "started": 0, "gen": 0, "last_error": "", "last_ok": 0, "tries": {}, "fail_at": 0, "fails": 0,
                    "stage": ""}
        self.checking = None
        self.seen = 0.0
        os.makedirs(SUPPORT, exist_ok=True)
        with open(os.path.join(HERE, "seed.json"), encoding="utf-8") as f:
            self.seed = json.load(f)
        self.data = self._load()

    # ---------- 存取 ----------
    def _load(self):
        try:
            with open(LIB, encoding="utf-8") as f:
                d = json.load(f)
            if not isinstance(d, dict) or not isinstance(d.get("sites"), list):
                raise ValueError
        except FileNotFoundError:
            d = {"v": 1, "sites": [], "created": int(time.time())}
        except (OSError, ValueError):
            # 文件坏了：原样留一份备份（不删），再从种子重建，收藏状态尽量从备份里救
            bad = LIB + ".broken-%d" % int(time.time())
            try:
                os.replace(LIB, bad)
            except OSError:
                pass
            self.log("[inspo] library.json 读不了，已备份到 %s，从种子重建" % bad)
            d = {"v": 1, "sites": [], "created": int(time.time())}
        moved = False
        for x in d["sites"]:   # 旧版的「保留 keep」= 还没收藏，回到首页；「收藏 fav」不动
            if x.get("state") not in STATES:
                x["state"] = "inbox"
                moved = True
            if x.get("prev") is not None and x.get("prev") not in STATES:
                x["prev"] = "inbox"
                moved = True
        have = {x.get("url") for x in d["sites"]}
        added = 0
        for s in self.seed["sites"]:
            if s["url"] in have:
                continue
            d["sites"].append(dict(s, id="s%s" % (s["n"] if s.get("n") else "a%d" % (added + 1)), state="inbox", note="",
                                   src="seed", added=int(time.time()), check=None))
            added += 1
        if added or moved:
            _write_json(LIB, d)
        return d

    def _save(self):
        _write_json(LIB, self.data)

    def _find(self, ref):
        """按 id、编号（「第 3 个」）、网址或名字找站点。"""
        ref = str(ref or "").strip()
        if not ref:
            return None
        sites = self.data["sites"]
        for x in sites:
            if x["id"] == ref:
                return x
        m = re.fullmatch(r"(?:第\s*)?#?(\d{1,4})(?:\s*个)?", ref)
        if m:
            for x in sites:
                if x.get("n") == int(m.group(1)):
                    return x
        u = norm_url(ref)
        if u:
            for x in sites:
                if site_key(x["url"]) == site_key(u):
                    return x
        low = ref.lower()
        hits = [x for x in sites if low in x["name"].lower() or low in (x.get("name_en") or "").lower()]
        return hits[0] if len(hits) == 1 else (sorted(hits, key=lambda x: len(x["name"]))[0] if hits else None)

    # ---------- 给页面 ----------
    def snapshot(self):
        self.seen = time.time()
        with self.lock:
            sites = [dict(x) for x in self.data["sites"]]
        j = self.job
        return {"sites": sites, "cats": self.seed["cats"], "legend": self.seed["legend"], "rules": self.seed["rules"],
                "job": {"busy": j["busy"], "stage": j["stage"], "last_error": j["last_error"], "last_ok": j["last_ok"],
                        "next": self.next_run_text(), "spent_today": round(self.spent_today(), 4), "budget": self.budget,
                        "enabled": self.enabled()},
                "counts": self.counts()}

    def counts(self):
        c = {k: 0 for k in STATES}
        for x in self.data["sites"]:
            c[x.get("state", "inbox")] = c.get(x.get("state", "inbox"), 0) + 1
        return c

    def badge(self):
        p = [x for x in self.data["sites"] if x.get("state") == "pending"]
        return {"pending": len(p), "latest": p[-1]["name"] if p else None}

    # ---------- 操作 ----------
    def act(self, ref, action, note=None, by="page"):
        with self.lock:
            x = self._find(ref)
            if not x:
                return {"error": "库里没找到「%s」" % _s(ref, 40)}
            st = x.get("state", "inbox")
            if action in ("fav", "keep"):
                x["state"] = "fav"
            elif action == "unfav":
                if st == "fav":
                    x["state"] = "inbox"
            elif action == "delete":
                if st != "deleted":
                    x["prev"] = st
                    x["state"] = "deleted"
                    x["deleted_at"] = int(time.time())
            elif action == "restore":
                if st == "deleted":
                    p = x.pop("prev", "inbox")
                    x["state"] = p if p in ("inbox", "pending", "fav") else "inbox"
                    x.pop("deleted_at", None)
            elif action == "note":
                x["note"] = _s(note, 200)
            else:
                return {"error": "不认识的操作（只有 收藏 / 取消收藏 / 删除 / 放回）"}
            x["updated"] = int(time.time())
            x["by"] = by
            self._save()
            return {"ok": True, "site": self._brief(x)}

    def add(self, url, name=None, cat=None, desc=None, by="page", why=None):
        u = norm_url(url)
        if not u:
            return {"error": "网址不对，要 http(s) 开头的网页地址"}
        with self.lock:
            x = dup_of(u, self.data["sites"])
            if x:
                return {"error": "库里已经有这个站了：%s%s（%s）" % ("第 %s 个 " % x["n"] if x.get("n") else "", x["name"], STATE_ZH.get(x.get("state"), "")),
                        "dup": self._brief(x)}
        c = fetch_check(u)   # 慢的事放在锁外面做
        mark = mark_from_check(c)
        if c.get("err") and "公网" in c["err"]:
            return {"error": "这个地址不是公网网页，不收"}
        cat = cat if cat in [k["k"] for k in self.seed["cats"]] else "intro"
        with self.lock:
            if is_dup(u, self.data["sites"]):
                return {"error": "库里已经有这个站了"}
            x = {"id": "u" + uuid.uuid4().hex[:8], "n": self._next_n(), "cat": cat, "mark": mark or "?",
                 "name": _s(name, 60) or _s(c.get("title"), 60) or site_key(u)[0], "name_en": "", "url": u,
                 "desc": _s(desc, 160), "desc_en": "", "why": _s(why, 200), "state": "fav", "note": "",
                 "src": by, "added": int(time.time()), "check": c}
            self.data["sites"].append(x)
            self._save()
        r = {"ok": True, "site": self._brief(x)}
        if not mark:
            r["note"] = "本机没打开（%s），先收进来标成 ?，等你自己看看" % (c.get("err") or c.get("code"))
        return r

    def _next_n(self):
        return max([x.get("n") or 0 for x in self.data["sites"]] + [40]) + 1

    def _brief(self, x, full=False):
        if not x:
            return None
        o = {"n": x.get("n"), "id": x["id"], "name": x["name"], "url": x["url"], "mark": x.get("mark"),
             "cat": next((c["zh"] for c in self.seed["cats"] if c["k"] == x.get("cat")), x.get("cat")),
             "state": STATE_ZH.get(x.get("state"), x.get("state"))}
        if full:
            o.update(desc=x.get("desc"), why=x.get("why") or None, tech=x.get("tech") or None, note=x.get("note") or None,
                     source={"seed": "他自己收录", "daily": "每日自动收录", "vesper": "Vesper 帮他加的", "page": "他在页面上加的"}.get(x.get("src"), x.get("src")),
                     added=time.strftime("%Y-%m-%d", time.localtime(x.get("added") or 0)))
            c = x.get("check")
            if c:
                o["auto_check"] = ("能打开" if c.get("ok") else "打不开（%s）" % (c.get("err") or c.get("code"))) + " · " + time.strftime("%m-%d", time.localtime(c["at"]))
        return o

    # ---------- 给 Vesper ----------
    def read(self, view="overview", category=None, ref=None, query=None):
        sites = self.data["sites"]
        live = [x for x in sites if x.get("state") != "deleted"]
        if view == "site":
            x = self._find(ref)
            return {"site": self._brief(x, True)} if x else {"error": "没找到「%s」" % _s(ref, 40)}
        if view == "pending":
            return {"pending": [self._brief(x, True) for x in sites if x.get("state") == "pending"]}
        if view == "home":
            return {"home": [self._brief(x) for x in sites if x.get("state") in HOME], "note": "首页 = 还没收藏的 + 每天新收录待决定的"}
        if view == "favorites":
            return {"favorites": [self._brief(x) for x in sites if x.get("state") == "fav"]}
        if view == "deleted":
            return {"deleted": [self._brief(x) for x in sites if x.get("state") == "deleted"], "note": "已删除的都能放回（restore）"}
        if view == "category":
            ks = [c for c in self.seed["cats"] if category and (category == c["k"] or category in c["zh"])]
            if not ks:
                return {"error": "分类填 3d/story/intro/micro/hub/learn", "cats": {c["k"]: c["zh"] for c in self.seed["cats"]}}
            k = ks[0]
            return {"category": k["zh"], "sites": [self._brief(x, True) for x in live if x.get("cat") == k["k"]]}
        if view == "search":
            q = str(query or "").lower().strip()
            hits = [x for x in live if q and any(q in str(x.get(f) or "").lower() for f in ("name", "name_en", "desc", "why", "url", "note"))]
            return {"query": q, "sites": [self._brief(x, True) for x in hits[:12]]}
        cats = []
        for c in self.seed["cats"]:
            ss = [x for x in live if x.get("cat") == c["k"]]
            cats.append({"key": c["k"], "name": c["zh"], "count": len(ss), "sites": ["%s%s" % ("%s. " % x["n"] if x.get("n") else "", x["name"]) for x in ss]})
        return {"counts": {STATE_ZH[k]: v for k, v in self.counts().items()}, "categories": cats,
                "pending": [self._brief(x, True) for x in sites if x.get("state") == "pending"],
                "legend": {k: v["zh"] for k, v in self.seed["legend"].items()}, "rules": self.seed["rules"]["zh"],
                "his_context": self.seed.get("context", ""), "daily": self.next_run_text()}

    # ---------- 后台：检查能不能打开 + 预览图 ----------
    def start(self):
        threading.Thread(target=self._loop, name="inspo", daemon=True).start()

    def _loop(self):
        time.sleep(45)  # 让管家服务和别的后台先起来
        while True:
            try:
                self._watchdog()
                if self.due():
                    threading.Thread(target=self.discover, name="inspo-daily", daemon=True).start()
                self._check_one()
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            time.sleep(60 if time.time() - self.seen < 600 else 300)

    def _check_one(self):
        """每次只查一个站（最久没查过的），整个库 40 来个站一两个小时慢慢查完，不抢网络。"""
        now = time.time()
        with self.lock:
            todo = [x for x in self.data["sites"] if x.get("state") != "deleted" and
                    (not x.get("check") or now - x["check"].get("at", 0) > RECHECK_DAYS * 86400)]
            if not todo:
                return
            x = sorted(todo, key=lambda s: (s.get("check") or {}).get("at", 0))[0]
            sid, u = x["id"], x["url"]
        c = fetch_check(u)
        if not c.get("code") and not _online():
            return   # 这台 Mac 自己没网（睡醒、断 Wi-Fi）：不记成「打不开」，下次再查
        with self.lock:
            for s in self.data["sites"]:
                if s["id"] == sid:
                    s["check"] = c
                    self._save()
                    break

    # ---------- 每日新收录 ----------
    def enabled(self):
        return bool(self.cfg.get("enabled", True)) and bool(self.key())

    def _usage(self):
        try:
            with open(USAGE, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def spent_today(self):
        return float(self._usage().get(_now().strftime("%Y-%m-%d"), {}).get("cny", 0.0))

    def _spend(self, cny, what):
        with self.lock:
            u = self._usage()
            d = u.setdefault(_now().strftime("%Y-%m-%d"), {"cny": 0.0, "calls": 0})
            d["cny"] = round(d["cny"] + float(cny or 0), 4)
            d["calls"] += 1
            d["last"] = what
            for k in sorted(u)[:-40]:
                u.pop(k, None)
            _write_json(USAGE, u)

    def picked_today(self):
        day = _now().strftime("%Y-%m-%d")
        return any(x.get("src") == "daily" and x.get("day") == day for x in self.data["sites"])

    def _peak(self):
        from newsroom import editor
        return editor.is_peak()

    def due(self, now=None):
        now = now or _now()
        j = self.job
        if j["busy"] or not self.enabled() or self.picked_today():
            return False
        if now.hour < int(self.cfg.get("hour", 7)) or self._peak():
            return False
        day = now.strftime("%Y-%m-%d")
        if j["tries"].get(day, 0) >= MAX_TRIES:
            return False
        if j["fails"] and time.time() - j["fail_at"] < min(4 * 3600, 1800 * (2 ** (j["fails"] - 1))):
            return False
        return self.spent_today() < self.budget

    def next_run_text(self):
        if not self.enabled():
            return "每日新收录没开（没有 DeepSeek key 或 config.inspo.enabled=false）"
        if self.picked_today():
            return "今天已经收录过了，明天 %d 点后再找" % int(self.cfg.get("hour", 7))
        if self.job["busy"]:
            return "正在找今天的新站"
        if self.job["tries"].get(_now().strftime("%Y-%m-%d"), 0) >= MAX_TRIES:
            return "今天试了 %d 次都没成，明天再找" % MAX_TRIES
        return "今天 %d 点后、DeepSeek 不在高峰时自动找一个" % int(self.cfg.get("hour", 7))

    def _watchdog(self):
        j = self.job
        if j["busy"] and time.time() - j["started"] > WATCHDOG:
            self.log("[inspo] 每日收录卡了超过 %d 分钟，放掉重来" % (WATCHDOG // 60))
            j["gen"] += 1          # 卡住的那一轮就算后来回来了，结果也作废
            j["busy"] = False
            j["stage"] = ""
            j["fails"] += 1
            j["fail_at"] = time.time()
            j["last_error"] = "上一次卡住了，已自动放掉"

    def discover(self, manual=False):
        j = self.job
        with self.lock:
            if j["busy"]:
                return {"error": "正在找，稍等"}
            if manual and self.job["tries"].get(_now().strftime("%Y-%m-%d"), 0) >= MAX_TRIES + 2:
                return {"error": "今天已经找了好几次了，明天再来（省 DeepSeek 的钱）"}
            j["busy"] = True
            j["started"] = time.time()
            j["gen"] += 1
            gen = j["gen"]
            day = _now().strftime("%Y-%m-%d")
            j["tries"] = {day: j["tries"].get(day, 0) + 1}
        try:
            r = self._discover(gen)
            if r.get("ok"):
                j["fails"] = 0
                j["last_error"] = ""
                j["last_ok"] = int(time.time())
            return r
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            msg = getattr(e, "args", [""])[0] if isinstance(e, RuntimeError) else "出错了：%s" % type(e).__name__
            if j["gen"] == gen:
                j["fails"] += 1
                j["fail_at"] = time.time()
                j["last_error"] = str(msg)
            self.log("[inspo] 今天没收成：%s" % msg)
            return {"error": str(msg)}
        finally:
            if j["gen"] == gen:
                j["busy"] = False
                j["stage"] = ""

    def _discover(self, gen):
        from newsroom import editor
        j = self.job
        if self.spent_today() >= self.budget:
            raise RuntimeError("今天的灵感库预算（¥%.2f）用完了" % self.budget)
        key = self.key()
        if not key or not self.search:
            raise RuntimeError("没有 DeepSeek key，没法联网找")
        # 1) 联网搜索两条（官方搜索接口，每条约 ¥0.005）
        j["stage"] = "联网搜索"
        y = _now().year
        doy = _now().timetuple().tm_yday
        qs = [QUERIES[doy % len(QUERIES)].format(y=y), QUERIES[(doy + 5) % len(QUERIES)].format(y=y)]
        cands, seen = [], set()
        for q in qs:
            r = self.search(q) or {}
            if r.get("error"):
                self.log("[inspo] 搜索「%s」失败：%s" % (q, r["error"]))
                continue
            res = [x for x in r.get("results", []) if isinstance(x, dict)]
            if res:
                self._spend(SEARCH_USD * USD_CNY, "联网搜索")
            for x in res[:10]:
                u = norm_url(x.get("url"))
                if not u or u in seen:
                    continue
                seen.add(u)
                cands.append({"url": u, "title": _s(x.get("title"), 100), "summary": _s(x.get("summary") or x.get("snippet"), 500)})
        if not cands:
            raise RuntimeError("联网搜索没有结果")
        if j["gen"] != gen:
            raise RuntimeError("已超时作废")
        # 2) DeepSeek 挑（一次调用，关掉思考，JSON 输出）
        j["stage"] = "DeepSeek 挑选"
        have = self.data["sites"]
        have_txt = "；".join("%s %s" % (x["name"], site_key(x["url"])[0]) for x in have)
        lines = ["%d｜%s｜%s｜%s" % (i + 1, c["title"], c["url"], c["summary"]) for i, c in enumerate(cands)]
        user = "今天的主题偏向：%s。\n\n库里已有（含已删除，都不能再选）：%s\n\n候选：\n%s" % (TOPIC_HINT[doy % len(TOPIC_HINT)], have_txt, "\n".join(lines))
        ds = dict(self.cfg)
        ds.setdefault("base_url", self.cfg.get("base_url") or "https://api.deepseek.com")
        peak = self._peak()
        try:
            body, usage, _model = editor.call_deepseek(key, ds, PICK_SYSTEM, user, max_tokens=1600, timeout=90)
        except editor.EditorError as e:
            if e.usage:
                self.usage_cb(e.usage)
                self._spend(editor.cost_cny(e.usage, self.cfg.get("price"), peak), "挑选（失败）")
            raise RuntimeError(str(e))
        self.usage_cb(usage)
        self._spend(editor.cost_cny(usage, self.cfg.get("price"), peak), "挑选")
        corpus = "\n".join(c["url"] + " " + c["summary"] for c in cands)
        picks = body.get("picks") if isinstance(body.get("picks"), list) else []
        # 3) 一个个核实：网址必须来自搜索结果（不许模型编），不重复，本机真打开得了
        j["stage"] = "核实能不能打开"
        cats = [c["k"] for c in self.seed["cats"]]
        best = None
        for p in picks[:3]:
            if not isinstance(p, dict):
                continue
            u = norm_url(p.get("url"))
            if not u:
                continue
            raw = str(p.get("url")).strip().rstrip("/")
            if raw not in corpus and u.rstrip("/") not in corpus:
                self.log("[inspo] 丢掉一个不在搜索结果里的网址：%s" % u)
                continue
            if is_dup(u, self.data["sites"]):
                continue
            c = fetch_check(u)
            mark = mark_from_check(c)
            if not mark:
                self.log("[inspo] %s 打不开（%s），换下一个" % (u, c.get("err") or c.get("code")))
                continue
            cand = (p, u, c, mark)
            if mark != "?":
                best = cand
                break
            best = best or cand     # 被站点拒绝的先记着，后面有能核实的就换掉
        if not best:
            raise RuntimeError("今天搜到的站都没法核实或已经在库里了")
        if j["gen"] != gen:
            raise RuntimeError("已超时作废")
        p, u, c, mark = best
        tech = [_s(t, 24) for t in (p.get("tech") or []) if isinstance(t, str)][:4]
        with self.lock:
            if is_dup(u, self.data["sites"]):
                raise RuntimeError("刚好重复了")
            x = {"id": "d" + _now().strftime("%Y%m%d") + uuid.uuid4().hex[:4], "n": self._next_n(),
                 "cat": p.get("cat") if p.get("cat") in cats else "intro", "mark": mark,
                 "name": _s(p.get("name"), 60) or _s(c.get("title"), 60) or site_key(u)[0], "name_en": _s(p.get("name_en"), 60),
                 "url": u, "desc": _s(p.get("desc"), 120), "desc_en": _s(p.get("desc_en"), 200),
                 "why": _s(p.get("why"), 140), "why_en": _s(p.get("why_en"), 240), "tech": tech,
                 "state": "pending", "note": "", "src": "daily", "day": _now().strftime("%Y-%m-%d"),
                 "added": int(time.time()), "check": c}
            self.data["sites"].append(x)
            self._save()
        self.log("[inspo] 今天新收录：%s %s（%s）" % (x["name"], u, mark))
        return {"ok": True, "site": self._brief(x, True)}

