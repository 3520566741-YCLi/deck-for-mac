"""交给 DeepSeek 之前的「本地初筛」：不花一分钱，把垃圾、重复、旧闻先挡掉。

12-06 借鉴开源项目「资源雷达」(ZiChuanLan/freebie-radar, MIT) 的思路，没有用它的代码：
  1. 统一屏蔽词：广告、招聘、抽奖这类噪音在本地挡掉，连 AI 都不进，省钱也省版面。
  2. 跨源去重指纹：同一件事被多家报道（标题措辞不同、链接不同）合成一条，记下「另有几家报道」。
  3. 跨期记忆：上一期已经登过的新闻，下一期不再给编辑看（晨版、午版、晚版不重复）；
     看过没选的往后排，新消息优先。
  4. 关注词：命中他关注的词的候选必进候选名单，编辑优先考虑，页面上标出来。

规则存在 ~/Library/Application Support/Deck/news/rules.json，Vesper（news_rules）能读能改；
config.json 的 news.block / news.watch 是第一次的默认值。只用标准库，兼容 macOS 自带 python3 (3.9)。
"""
import json
import os
import re
import tempfile
import threading
import time
import unicodedata
import urllib.parse

# 只在新闻类分栏上做跨期去重；开源榜、模型榜、自选股资讯天天重复是正常的
NEWSY = ("general", "giants", "frontier", "paper", "art")

# 内置噪音：保守，只挡几乎不可能是正经科技新闻的标题（大小写不敏感）
NOISE = [
    r"广告", r"赞助", r"软文", r"\bsponsored\b", r"\bpartner content\b", r"\badvertorial\b",
    r"招聘", r"诚聘", r"内推", r"\bwe'?re hiring\b", r"\bjob opening",
    r"抽奖", r"\bgiveaway\b", r"优惠券", r"\bcoupon\b", r"\bpromo code\b", r"限时特惠", r"限时折扣", r"\bdeal of the day\b",
    r"网络研讨会", r"\bwebinar\b", r"直播预告", r"\bregister now\b",
]
_NOISE_RE = re.compile("|".join(NOISE), re.I)

MAX_WORDS = 100        # 屏蔽词、关注词各最多 100 个（和资源雷达的上限一样，防止越加越慢）
MAX_WORD_LEN = 30
SEEN_HOURS = 36        # 跨期记忆留多久
SIM = 0.7              # 标题相似度到这个值就算同一件事（0.6 会把「Claude 5 Opus」和「Claude 5 Sonnet」合掉）

_TRACK = re.compile(r"^(utm_\w+|spm|ref|ref_src|from|source|share|share_from|fbclid|gclid|mc_cid|mc_eid|cmpid|ocid|taid|feature)$", re.I)


# ---------------- 指纹 ----------------

def canon_url(u):
    """去掉跟踪参数、#、www、末尾斜杠，同一篇文章的不同分享链接算一个。"""
    try:
        p = urllib.parse.urlsplit((u or "").strip())
    except ValueError:
        return u or ""
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True) if not _TRACK.match(k)]
    path = re.sub(r"/+$", "", p.path or "")
    return host + path + ("?" + urllib.parse.urlencode(sorted(q)) if q else "")


_SITE_TAIL = re.compile(r"\s+[-|–—_]\s+[^-|–—_]{1,40}$")  # 「标题 - 36氪」「Title | TechCrunch」里的站名尾巴


def tokens(title):
    """标题 → 词集合：英文按单词、中文按相邻两个字；去掉站名尾巴和标点。中英混排也能比。"""
    t = unicodedata.normalize("NFKC", title or "").lower()
    t = _SITE_TAIL.sub("", t)
    words = set(w for w in re.findall(r"[a-z0-9][a-z0-9.+#-]*", t) if len(w) > 1 or w.isdigit())
    for run in re.findall(r"[㐀-鿿]+", t):
        if len(run) == 1:
            words.add(run)
        words.update(run[i:i + 2] for i in range(len(run) - 1))
    return words


def similar(a, b):
    """Jaccard 相似度；词太少的标题（比如只有一个公司名）不判重，免得误合。"""
    if len(a) < 4 or len(b) < 4:
        return 0.0
    inter = len(a & b)
    return inter / float(len(a | b)) if inter else 0.0


# ---------------- 规则 ----------------

def _clean_words(v, cap=MAX_WORDS):
    out, seen = [], set()
    for w in v if isinstance(v, list) else []:
        w = re.sub(r"\s+", " ", str(w or "")).strip()[:MAX_WORD_LEN]
        if w and w.lower() not in seen:
            seen.add(w.lower())
            out.append(w)
    return out[:cap]


class Rules:
    """屏蔽词 / 关注词。文件不存在时用 config 的默认值。线程安全，写盘用临时文件 + 改名（写一半断电也不坏）。"""

    def __init__(self, folder, defaults=None):
        self.path = os.path.join(folder, "rules.json")
        self.defaults = defaults or {}
        self.lock = threading.Lock()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        if not isinstance(d, dict):
            d = {}
        return {"block": _clean_words(d.get("block", self.defaults.get("block") or [])),
                "watch": _clean_words(d.get("watch", self.defaults.get("watch") or []))}

    def change(self, kind, action, words):
        """kind = block | watch，action = add | remove。返回改完的整套规则。"""
        if kind not in ("block", "watch") or action not in ("add", "remove"):
            return {"error": "不支持的规则"}
        words = _clean_words(words if isinstance(words, list) else [words], cap=MAX_WORDS + 1)
        if not words:
            return {"error": "没给词"}
        with self.lock:
            r = self.load()
            cur = r[kind]
            low = set(w.lower() for w in cur)
            if action == "add":
                if len(cur) + len([w for w in words if w.lower() not in low]) > MAX_WORDS:
                    return {"error": "最多 %d 个词" % MAX_WORDS}
                cur += [w for w in words if w.lower() not in low]
            else:
                rm = set(w.lower() for w in words)
                cur = [w for w in cur if w.lower() not in rm]
            r[kind] = cur
            _write_json(self.path, r)
        return dict(r, ok=True)


def _match(words, text):
    t = (text or "").lower()
    for w in words:
        if w.lower() in t:
            return w
    return ""


# ---------------- 跨期记忆 ----------------

class Seen:
    """最近 36 小时给编辑看过的候选：id、规范链接、标题，和有没有登上版面。"""

    def __init__(self, folder):
        self.path = os.path.join(folder, "seen.json")
        self.lock = threading.Lock()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return []
        cut = time.time() - SEEN_HOURS * 3600
        return [x for x in d if isinstance(x, dict) and x.get("t", 0) >= cut] if isinstance(d, list) else []

    def load_for(self, slot_ts):
        """给某一期用的记忆：同一期重编时，不算这一期自己上一版登过的（不然重编会把头条都丢掉）。"""
        return [x for x in self.load() if x.get("slot") != slot_ts]

    def record(self, items, published_ids, slot_ts=0):
        now = int(time.time())
        pub = set(published_ids)
        with self.lock:
            old = self.load()
            known = {x.get("id"): x for x in old}
            for it in items:
                if it.get("hint") not in NEWSY:
                    continue
                x = known.get(it["id"])
                if x and x.get("slot") != slot_ts:
                    x["pub"] = bool(x.get("pub") or it["id"] in pub)
                    continue
                if x:  # 同一期重编：以最新这一版为准
                    x["pub"] = it["id"] in pub
                    continue
                x = {"id": it["id"], "u": canon_url(it["url"]), "title": it["title"][:120], "t": now,
                     "pub": it["id"] in pub, "slot": slot_ts}
                old.append(x)
                known[it["id"]] = x
            _write_json(self.path, old[-2000:])


def published_ids(body):
    """一期里真正登上版面的候选 id（头版、前沿、巨头、艺术、口播）。"""
    ids = set()

    def add(s):
        if isinstance(s, dict) and s.get("id"):
            ids.add(s["id"])

    fr = body.get("front") or {}
    add(fr.get("lead"))
    for s in (fr.get("briefs") or []) + (fr.get("stories") or []):
        add(s)
    f2 = body.get("frontier") or {}
    add(f2.get("lead"))
    for b in f2.get("beats") or []:
        for s in b.get("items") or []:
            add(s)
    for s in f2.get("papers") or []:
        add(s)
    for g in body.get("giants") or []:
        for s in g.get("items") or []:
            add(s)
    art = body.get("art") or {}
    add(art.get("lead"))
    for s in art.get("items") or []:
        add(s)
    ids.update(i for i in body.get("script_ids") or [] if isinstance(i, str))
    return ids


# ---------------- 主流程 ----------------

def _richness(it):
    """合并重复时留哪条：有摘要的、不是 Google 新闻转链的优先。"""
    return (len(it.get("snippet") or "") + (0 if "news.google.com" in it["url"] else 200))


def curate(items, rules, seen_rows):
    """返回 (留下的候选, 统计)。候选的 extra 里会多出 also（另有哪些来源报道）、watch（命中的关注词）、old（上期看过没选）。"""
    stat = {"in": len(items), "blocked": 0, "noise": 0, "merged": 0, "repeat": 0, "watch": 0}
    block, watch = rules.get("block") or [], rules.get("watch") or []

    # 1) 屏蔽：用户屏蔽词挡所有分栏；内置噪音不挡自选股资讯（长桥的标题有时带「推广」之类的词，那是正经公告）
    kept = []
    for it in items:
        text = it["title"] + " " + (it.get("snippet") or "")
        if block and _match(block, text):
            stat["blocked"] += 1
            continue
        if it.get("hint") != "stock" and _NOISE_RE.search(it["title"]):
            stat["noise"] += 1
            continue
        kept.append(it)

    # 2) 跨源去重：同一规范链接，或标题相似，合成一条
    groups = []  # [代表条目, 词集合, 规范链接集合]
    for it in sorted(kept, key=_richness, reverse=True):
        if it.get("hint") in ("oss", "hw", "model"):
            groups.append([it, set(), {canon_url(it["url"])}])
            continue
        tk, cu = tokens(it["title"]), canon_url(it["url"])
        hit = None
        for g in groups:
            # 开源榜单不合并；自选股资讯只和自选股资讯合（投资栏只认 stock 分栏）
            if g[0].get("hint") in ("oss", "hw", "model") or (g[0].get("hint") == "stock") != (it.get("hint") == "stock"):
                continue
            if cu in g[2] or similar(tk, g[1]) >= SIM:
                hit = g
                break
        if hit:
            rep = hit[0]
            also = rep.setdefault("extra", {}).setdefault("also", [])
            if it["src"] != rep["src"] and it["src"] not in also:
                also.append(it["src"])
            hit[2].add(cu)
            stat["merged"] += 1
            continue
        groups.append([it, tk, {cu}])

    # 3) 跨期记忆：上期登过的不再给；看过没选的标 old，排在后面
    pub_ids = set(x["id"] for x in seen_rows if x.get("pub"))
    pub_u = set(x.get("u") for x in seen_rows if x.get("pub"))
    pub_tk = [tokens(x.get("title")) for x in seen_rows if x.get("pub")]
    seen_ids = set(x["id"] for x in seen_rows)
    out = []
    for g in groups:
        it = g[0]
        if it.get("hint") in NEWSY:
            if it["id"] in pub_ids or (g[2] & pub_u) or any(similar(g[1], p) >= SIM for p in pub_tk):
                stat["repeat"] += 1
                continue
            if it["id"] in seen_ids:
                it.setdefault("extra", {})["old"] = True
        w = watch and _match(watch, it["title"] + " " + (it.get("snippet") or ""))
        if w:
            it.setdefault("extra", {})["watch"] = w
            stat["watch"] += 1
        out.append(it)
    stat["out"] = len(out)
    return out, stat


def _write_json(path, data):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
