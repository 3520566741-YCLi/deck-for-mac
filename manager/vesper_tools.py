"""Vesper 能操作的 Deck 功能（11-08 补齐）：资讯 / 日报、行情、进程、磁盘、NTFS 读写、GitHub、我的应用、工具箱、设置、显示方式、每日清理。

原则（和 assistant.py 一致）：
- 只读的直接做；会改东西的（退出 / 结束进程、卸载、清垃圾）先返回 needs_confirm，屏幕上出一个提示，
  只有他最新一句话明确同意才由 confirm_action 执行；东西只进废纸篓、能撤销。
- 页面上的动作（播放日报、改设置、切显示方式）通过 {"t": "ui"} 事件交给页面做，跟 open_card 一样。
- 绝不调用长桥交易接口：行情只读 NewsRoom 已经拿到的快照。
- 只用标准库。
"""
import json
import os
import re
import time
import uuid

import deckos

SECTIONS = {"front": "头版", "frontier": "前沿科技", "giants": "AI 巨头", "oss": "开源热榜", "art": "艺术 × 代码", "invest": "投资"}
SETTINGS = {
    "skin": {"soft": "新拟态", "glass": "玻璃"},
    "mode": {"fit": "一屏看完", "scroll": "可滚动"},
    "notchSize": {"s": "小", "m": "中", "l": "大"},
    "notchLayout": {"scroll": "上下滑", "pages": "左右翻页"},
    "glass": {"70": "70%", "60": "60%", "50": "50%", "40": "40%", "30": "30%"},
    "sfx": {"on": "开", "off": "关"},
    "sfxVol": {"s": "轻", "m": "中", "l": "响"},
    "reduce": {"on": "开", "off": "关"},
    "lang": {"auto": "跟随系统", "zh": "中文", "en": "English"},
}
SETTING_NAMES = {"skin": "皮肤", "mode": "排版", "notchSize": "刘海面板大小", "notchLayout": "刘海里卡片怎么排",
                 "glass": "Vesper 玻璃透明度", "sfx": "按键音效", "sfxVol": "按键音量", "reduce": "减少动画", "lang": "界面语言"}
if deckos.WIN:  # Windows 没有刘海：同样的设置叫「顶部面板」
    SETTING_NAMES.update(notchSize="顶部面板大小", notchLayout="顶部面板里卡片怎么排")
OP_TTL = 10 * 60

TOOLS = [
    {"name": "news_read", "description": "读资讯页（Vesper 日报）当前这一期的内容。section：overview=概要（期号、时间、各栏标题），front=头版，frontier=前沿科技，giants=AI 巨头，oss=开源热榜，art=艺术 × 代码，invest=投资（自选股相关新闻），script=日报口播稿全文。他问「今天有什么新闻 / 日报说了什么 / 前沿科技讲了啥」时用。",
     "parameters": {"type": "object", "properties": {"section": {"type": "string", "enum": ["overview", "front", "frontier", "giants", "oss", "art", "invest", "script"]}}, "required": ["section"]}},
    {"name": "news_brief", "description": "控制资讯页上的「Vesper 日报」语音播放器（会自动切到资讯页）。play=从头播，resume=从暂停的地方接着播，pause=暂停，restart=从头再念，next/prev=跳到下一句/上一句。他说「读一下今天的日报 / 播日报 / 念一下早报」就用 play。",
     "parameters": {"type": "object", "properties": {"action": {"type": "string", "enum": ["play", "resume", "pause", "restart", "next", "prev"]}}, "required": ["action"]}},
    {"name": "news_refresh", "description": "马上重编一期资讯（花 DeepSeek 的钱，受每天预算限制，大约要 1～3 分钟）。只有他明确要「重新出一期 / 更新一下资讯」时用。", "parameters": {"type": "object", "properties": {}}},
    {"name": "news_rules", "description": "资讯页的筛选规则（编报纸前在本机先过一遍，不花钱）。屏蔽词（block）：标题或摘要含这些词的新闻直接不要；关注词（watch）：命中的新闻一定进候选、编辑优先登，页面上标「关注」。action：list=看现在的规则和上一期挡掉/合并/跳过了多少；add/remove 加或删词（kind 选 block 或 watch，words 一个或几个词）。他说「以后别给我看 XX 的新闻」用 block；「XX 有消息告诉我 / 多关注 XX」用 watch。下一期生效。",
     "parameters": {"type": "object", "properties": {"action": {"type": "string", "enum": ["list", "add", "remove"]}, "kind": {"type": "string", "enum": ["block", "watch"]}, "words": {"type": "array", "items": {"type": "string"}}}, "required": ["action"]}},
    {"name": "phone_saved", "description": "看他在手机 Tidings（资讯 App）上收藏的资讯（每 5 分钟从 Tidings 服务器同步到 Mac）。他问「我手机上收藏了什么 / 接着看手机上存的那条」时用；q 可按关键词或代码筛。只读。",
     "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}},
    {"name": "market_quotes", "description": "读资讯页投资栏的行情（长桥只读快照）：自选股现价和涨跌、几个指数、市场温度。可以只问某只（symbol 填代码或名字，如 NVDA、腾讯）。只读，不能交易。",
     "parameters": {"type": "object", "properties": {"symbol": {"type": "string"}}}},
    {"name": "top_processes", "description": "看现在最占 CPU / 内存 / GPU 的进程（和点开监控台圆环看到的一样）。",
     "parameters": {"type": "object", "properties": {"kind": {"type": "string", "enum": ["cpu", "mem", "gpu"]}, "n": {"type": "integer"}}, "required": ["kind"]}},
    {"name": "process_quit", "description": "结束一个进程（先用 top_processes 拿到 pid 和 name）。会先在屏幕上出确认，他同意后再用 confirm_action 执行。系统进程和 Deck 自己要用的进程不能结束。",
     "parameters": {"type": "object", "properties": {"pid": {"type": "integer"}, "name": {"type": "string"}, "force": {"type": "boolean"}}, "required": ["pid", "name"]}},
    {"name": "disk_usage", "description": "磁盘面板：overview=各个盘剩多少、今天少了多少；grow=谁在变大（window: hour/day/week）；recent=最近新增的大文件；writers=现在谁在写硬盘。vol 不填就是 Mac 内置盘。只读。",
     "parameters": {"type": "object", "properties": {"view": {"type": "string", "enum": ["overview", "grow", "recent", "writers"]}, "window": {"type": "string", "enum": ["hour", "day", "week"]}, "vol": {"type": "string"}}, "required": ["view"]}},
    {"name": "github_repo", "description": "看 GitHub 卡片里某个仓库的明细：最近提交、开着的 PR、Actions 运行、访客来源。repo 填仓库名（可以只写名字的一部分）。只读。",
     "parameters": {"type": "object", "properties": {"repo": {"type": "string"}}, "required": ["repo"]}},
    {"name": "app_control", "description": "对一个应用：open 打开、quit 退出、restart 重启、reveal 在访达里显示。「我的应用」卡片里登记的应用和 /Applications 里的应用都行。quit / restart 要先确认（confirm_action）。",
     "parameters": {"type": "object", "properties": {"app": {"type": "string"}, "action": {"type": "string", "enum": ["open", "quit", "restart", "reveal"]}}, "required": ["app", "action"]}},
    {"name": "toolbox_scan", "description": "工具箱的扫描（只看不动）：space=家目录各文件夹多大，junk=能清的垃圾（缓存、日志、旧安装包等），files=大文件和重复文件，updates=哪些应用有更新，apps=装了哪些应用。扫描要几秒到一分钟。",
     "parameters": {"type": "object", "properties": {"kind": {"type": "string", "enum": ["space", "junk", "files", "updates", "apps"]}}, "required": ["kind"]}},
    {"name": "junk_clean", "description": "把 toolbox_scan(junk) 扫到的垃圾移到废纸篓（rules 不填就是默认勾选的那些）。要先确认（confirm_action），能撤销。",
     "parameters": {"type": "object", "properties": {"plan_id": {"type": "string"}, "rules": {"type": "array", "items": {"type": "string"}}}, "required": ["plan_id"]}},
    {"name": "uninstall_app", "description": "卸载一个应用：把应用本体和找到的残留（默认勾选的）移到废纸篓。要先确认（confirm_action），能撤销。系统应用和 Deck 自己的应用不能卸。",
     "parameters": {"type": "object", "properties": {"app": {"type": "string"}}, "required": ["app"]}},
    {"name": "deck_setting", "description": "改 Deck 设置（直接做）：skin 皮肤 soft/glass；mode 排版 fit/scroll；notchSize 刘海面板 s/m/l；notchLayout 刘海排法 scroll/pages；glass 玻璃透明度 70/60/50/40/30；sfx 按键音效 on/off；sfxVol 音量 s/m/l；reduce 减少动画 on/off；lang 界面语言 auto 跟随系统/zh 中文/en English（切完页面会刷新一下）；card 显示或隐藏某张卡片（card 填卡片 key，value 填 show/hide）。深浅色用 set_theme。",
     "parameters": {"type": "object", "properties": {"name": {"type": "string", "enum": ["skin", "mode", "notchSize", "notchLayout", "glass", "sfx", "sfxVol", "reduce", "lang", "card"]},
                                                     "value": {"type": "string"}, "card": {"type": "string"}}, "required": ["name", "value"]}},
    {"name": "display_mode", "description": "切换 Deck 的显示方式：auto=插着 iPad 用扩展屏、拔掉从刘海弹出；ext=一直在扩展屏；notch=从刘海弹出。",
     "parameters": {"type": "object", "properties": {"mode": {"type": "string", "enum": ["auto", "ext", "notch"]}}, "required": ["mode"]}},
    {"name": "daily_cleanup", "description": "每日清理：status=最近几次清了什么、下次什么时候、现在还能清多少、废纸篓多大、Chrome 正在用的副本多大；run_now=不等 23:30 马上按每日清理的规则清一次（DeepSeek 核对、移进废纸篓、能放回，要先确认）；auto_on=每晚 23:30 核对完直接移进废纸篓；auto_off=每晚先问他；undo=把某次清理的东西放回原处（run_id 从 status 里拿）。",
     "parameters": {"type": "object", "properties": {"action": {"type": "string", "enum": ["status", "run_now", "auto_on", "auto_off", "undo"]}, "run_id": {"type": "string"}}, "required": ["action"]}},
    {"name": "agent_progress", "description": "Agent 进度（Claude Code / Codex / DeepSeek Harness 自己报的完成百分比，也包括从会话日志看到的正在跑的任务——这类可能没有百分比）：status=现在各个 Agent 在做什么、做到百分之几、哪些刚完成、哪些超过 15 分钟没动静（可能在等他回复），以及各自的上报开没开；on/off=打开或关掉某个 Agent 的进度上报（agent 填 claude/codex/deepseek，会改那个 Agent 的配置，要先确认）。他问「Claude 做到哪了 / 那几个 Agent 进度怎么样 / 还要多久」时用 status。",
     "parameters": {"type": "object", "properties": {"action": {"type": "string", "enum": ["status", "on", "off"]}, "agent": {"type": "string", "enum": ["claude", "codex", "deepseek"]}}, "required": ["action"]}},
    {"name": "inspo_read", "description": "读「灵感库」页签（他收的值得学的网页：动效、片头、滚动叙事、3D 小场景、官网设计；不是代码仓库）。页面只有三页：首页=还没收藏的站 + 每天新收录待决定的，收藏=他点了收藏的，已删除=能放回的。view：overview=各分类有哪些站、待决定的新站、标记说明和他的用法；home=首页上的（还没收藏的）；pending=每日新收录里等他决定的；favorites=收藏的；deleted=已删除（能放回）；category=某一类的全部站（category 填 3d/story/intro/micro/hub/learn 或中文名）；site=某一个站的详情（site 填编号如 3、名字或网址）；search=按关键词找（query）。他说「看第 N 个」「讲讲 3D 小场景那类」「给我找适合官网首屏的」先用这个查。",
     "parameters": {"type": "object", "properties": {"view": {"type": "string", "enum": ["overview", "category", "site", "home", "pending", "favorites", "deleted", "search"]},
                                                     "category": {"type": "string"}, "site": {"type": "string"}, "query": {"type": "string"}}, "required": ["view"]}},
    {"name": "inspo_mark", "description": "改灵感库里一个站的状态（直接做，都能撤回）：fav=收藏（收藏后它从首页挪到「收藏」页），unfav=取消收藏（回到首页），delete=删除（只是挪进「已删除」，能放回），restore=从已删除放回。只有这几种，没有「喜欢点」。site 填编号、名字或网址。",
     "parameters": {"type": "object", "properties": {"site": {"type": "string"}, "action": {"type": "string", "enum": ["fav", "unfav", "delete", "restore"]}}, "required": ["site", "action"]}},
    {"name": "inspo_add", "description": "他说「新增 / 收进灵感库」时，把一个网址加进灵感库并归类（本机会先打开核实，打不开也收但标 ?）。category 填 3d/story/intro/micro/hub/learn；name 和 desc（一句话说明）按他说的写，没说就留空。",
     "parameters": {"type": "object", "properties": {"url": {"type": "string"}, "name": {"type": "string"}, "category": {"type": "string", "enum": ["3d", "story", "intro", "micro", "hub", "learn"]},
                                                     "desc": {"type": "string"}}, "required": ["url"]}},
    {"name": "inspo_find_new", "description": "马上联网给灵感库找一个新站（平时每天会自动找一个；这个要花一点 DeepSeek 的钱，约 1～2 分钟）。只有他明确说「现在再找一个 / 今天的还没来」时用。", "parameters": {"type": "object", "properties": {}}},
    {"name": "ntfs_disk", "description": "NTFS 读写（工具箱「小工具」页）：Windows 格式（NTFS）的移动硬盘 macOS 只能读，这里可以让它能写。status=装好没有、插着哪些 NTFS 盘、各自是只读还是可写；enable_write=开启写入（要先确认；Mac 上会弹系统密码框，要他自己输）；readonly=改回只读；eject=安全推出（写完再推，推完才能拔；可写的盘要先确认）；install=一键安装组件（会弹系统密码框让他输，要先确认）；open_settings=打开「文件系统扩展」设置页让他打开 macFUSE。disk 填盘名或 diskNsM，只插了一块时可以不填。",
     "parameters": {"type": "object", "properties": {"action": {"type": "string", "enum": ["status", "enable_write", "readonly", "eject", "install", "open_settings"]}, "disk": {"type": "string"}}, "required": ["action"]}},
    {"name": "tidings_setup", "description": "Tidings（手机资讯，Deck 家族的手机成员）的安装和手机连接（设置 →「Tidings」）。status=装在哪（本机 / 24 小时主机 / 没装）、还差哪一步；show_qr=给手机出扫码登录二维码（打开设置里的 Tidings 那块并显示，10 分钟有效、只能用一次）；install=在这台 Mac 上安装（后台慢慢装，要先确认）；https=给 Tidings 开 HTTPS（Tailscale 已登录时）；use_deck_key=把 Deck 的 DeepSeek key 填给 Tidings；start_push=结束试运行、开始推送；pair=和 Deck 共用 Vesper 记忆（同一台 Mac）；uninstall=停用（数据都留着，要先确认）。",
     "parameters": {"type": "object", "properties": {"action": {"type": "string", "enum": ["status", "show_qr", "install", "https", "use_deck_key", "start_push", "pair", "uninstall"]}}, "required": ["action"]}},
    {"name": "confirm_action", "description": "他明确同意后，执行一个等确认的操作（process_quit / app_control 的退出重启 / junk_clean / uninstall_app / ntfs_disk 返回的 id）。只有他最新一句话是同意时才能调用。",
     "parameters": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
]
NAMES = {t["name"] for t in TOOLS}

PROMPT = """
## Deck 里的其他功能（都能直接用）
- 资讯页 / Vesper 日报：他问新闻、日报、前沿科技、巨头、开源热榜、艺术、投资新闻，用 news_read 读这一期对应的栏目再回答（别说没有）。他说「以后别给我看 XX」「XX 有消息多留意」，用 news_rules 加屏蔽词 / 关注词。他要「读 / 播 / 念一下日报」就调用 news_brief(play)，日报会在资讯页用 Vesper 的声音播出来、逐句高亮；这时你的回答只要一句很短的话（如「好，开始播今天的日报。」），别自己把日报内容再念一遍。「暂停 / 停一下」用 pause，「继续」用 resume，「从头读」用 restart，「下一条 / 跳过」用 next。他想要摘要或者只问某一栏，就用 news_read 自己讲重点，不用播放器。
- 手机 Tidings：他在手机上收藏的资讯用 phone_saved 看（「我手机上存了什么」「接着看手机上那条」）。手机管看和判断，Mac 这边接着做。
- 行情：market_quotes（只读快照，绝不能下单；被要求交易就说做不了）。说涨跌时说百分比，别念一堆小数。
- 进程：top_processes 看谁最占 CPU / 内存 / GPU；要结束某个进程用 process_quit，先确认。
- 磁盘：disk_usage（剩多少、谁在变大、最近新增、谁在写硬盘）。
- Tidings 安装 / 手机连不上 / 换手机：tidings_setup。先 status，照返回的 still_needed 一步步说；他说「给手机出个码」用 show_qr。安装和停用要先确认。iPhone 那边只要：相机扫码 → 分享 → 添加到主屏幕 → 从主屏幕打开点「开启通知」。
- NTFS 移动硬盘：ntfs_disk。他说「这个盘写不进去 / 拷不进去 / 让移动硬盘能写」先 status；没装好就说清还差哪步（install 要先确认，会弹密码框；最后一步要他自己在系统设置里打开 macFUSE，用 open_settings 帮他打开那页）。开启写入前用一句话提醒风险：重要文件先备份、拔盘前一定先推出；还要告诉他 Mac 上会弹密码框，输开机密码确认。盘在 Windows 里没完全关机（快速启动 / 休眠）时只能只读，照工具返回的原因说，别建议他强制修复。
- GitHub：github_repo 看某个仓库的提交、PR、Actions、访客。
- 应用：app_control 打开 / 退出 / 重启 / 在访达里显示；卸载用 uninstall_app。
- 工具箱：toolbox_scan 看空间分布、垃圾、大文件、重复文件、更新、装了哪些应用；清垃圾用 junk_clean。
- 设置：deck_setting 改皮肤、排版、刘海面板、玻璃透明度、按键音效、减少动画、界面语言（中文 / English）、显示或隐藏卡片；display_mode 切显示方式（自动 / 扩展屏 / 刘海）；set_theme 换深浅色。
- 每日清理：daily_cleanup 查结果、开关自动清理、把清掉的东西放回去。他说「清理一下 / 帮我清清磁盘 / 怎么没清干净」时：先 daily_cleanup(status) 看能清多少，再 daily_cleanup(run_now)（先确认）马上清，toolbox_scan(junk) + junk_clean 作为补充（应用缓存、旧日志）。清完如实说：清了多少、哪些没清和原因（应用正开着、Chrome 正在用的那份副本、拿不准的留着），并提醒「东西在废纸篓里，清空废纸篓才真正腾出空间」（status 里 trash_bytes 有数就报数）。别说已经清干净了，除非数字证明。
- Agent 进度：agent_progress(status) 看 Claude Code / Codex / DeepSeek Harness 各自在做什么、做到百分之几（百分比是 Agent 自己估的，说的时候带一句「它自己估的」）；打开 / 关掉上报用 on / off，先确认。
- 灵感库（第四个页签，他收的「值得学的网页」，别和代码仓库混了）：inspo_read 查，inspo_mark 收藏 / 取消收藏 / 删除 / 放回（收藏就是保留；没有喜欢点；收藏的站只在「收藏」页，首页只放还没收藏的），inspo_add 新增，inspo_find_new 马上再找一个。规矩（他定的）：
  1）他说「看第 N 个」「讲讲某类」「找适合官网首屏的」先用 inspo_read 查，只按库里写的说明回答；你看不到动效，凡是说明里没写的就明说「我看不到动效，只能按说明讲」，别编。
  2）他问「这个手法怎么做」：先说大概用了什么技术（Three.js、GSAP 滚动、Lenis 平滑滚动、WebGL 着色器、预渲染影片拖帧等），再说适合官网哪一段（递名片 → 看懂 → 预约）、手机上怎么降级、减少动态模式和 3D 打不开时页面怎么仍可读。
  3）只学手法，不复制别人的美术、模型、代码；提到开源库提醒看许可证（Three.js、Lenis 是 MIT；GSAP 免费商用；React Bits 免费版可商用但不能转卖或打包再分发）。
  4）删除只是挪进「已删除」，能放回，做完说一句「在已删除里，随时能放回」。每天的新站是「待决定」，他说「收藏 / 删掉今天那个」就对它操作。
  5）标记 ✓=调研时打开过并读到内容，◐=能打开但靠脚本画、没亲眼看到动效，?=被站点拒绝没核实。默认中文大白话、简短。
- 会改动东西的（结束进程、退出 / 重启应用、卸载、清垃圾）工具会先返回 needs_confirm：用一句话说清要做什么，问他行不行，他明确同意才调用 confirm_action(id)；犹豫或没回应就不做。
- 做不了的：iPad 局域网访问的开关、声纹录入（要他本人在设置 → 助手里录）、长桥授权，这些让他在屏幕上自己点。"""


def _human(n):
    import cleaner
    return cleaner.human(n)


def _trash():
    """废纸篓多大（读不到返回 None）。"""
    try:
        import apptools
        b = apptools.trash_size()
        return _human(b) if b is not None else None
    except Exception:  # noqa: BLE001
        return None


def _pct(last, prev):
    try:
        return round((float(last) - float(prev)) / float(prev) * 100, 2)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _story(s, dek=True):
    if not isinstance(s, dict):
        return None
    out = {"title": s.get("title"), "src": s.get("src")}
    if s.get("kicker"):
        out["tag"] = s["kicker"]
    if s.get("watch"):
        out["watch"] = s["watch"]  # 命中他的关注词
    if dek and s.get("dek"):
        out["dek"] = s["dek"]
    return out


def _clip(v, depth=0):
    """结果太长时压一压：列表留前 12 项，长字符串截断。"""
    if isinstance(v, dict):
        return {k: _clip(x, depth + 1) for k, x in v.items()} if depth < 5 else "{…}"
    if isinstance(v, list):
        return [_clip(x, depth + 1) for x in v[:12]] + (["…共 %d 项" % len(v)] if len(v) > 12 else [])
    if isinstance(v, str) and len(v) > 300:
        return v[:300] + "…"
    return v


def _hm(ts):
    return time.strftime("%m-%d %H:%M", time.localtime(ts)) if ts else None


SYS_APP_DIRS = ["/Applications", "/Applications/Utilities", "/System/Applications", "/System/Applications/Utilities",
                os.path.expanduser("~/Applications")]
NO_QUIT = {"Finder", "Deck", "DeckVoice", "DeckHands", "Fusion Workbench", "Mac 管家", "loginwindow", "Dock", "SystemUIServer"}
_APPS = {"at": 0, "rows": []}


def _norm(s):
    return str(s or "").lower().replace(" ", "").replace("-", "").replace("_", "")


def launchable_apps():
    """能打开 / 退出的应用：/Applications、系统应用（/System/Applications，比如备忘录、日历）和 ~/Applications。
    名字收英文文件名、Info.plist 里的显示名和 Spotlight 的本地化显示名（「备忘录」），10 分钟缓存一次。"""
    if time.time() - _APPS["at"] < 600 and _APPS["rows"]:
        return _APPS["rows"]
    import apptools
    paths = []
    for d in SYS_APP_DIRS:
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            if n.endswith(".app") and not n.startswith("."):
                paths.append(os.path.join(d, n))
    local = {}
    if paths:
        code, out, _ = apptools._run(["mdls", "-name", "kMDItemDisplayName", "-raw", "-nullMarker", "-"] + paths, 30)
        if code == 0:
            for p, v in zip(paths, out.split("\x00")):
                local[p] = v.strip()
    rows, seen = [], set()
    for p in paths:
        info = apptools._plist(p)
        bid = str(info.get("CFBundleIdentifier") or "")
        if not bid or bid in seen:
            continue
        seen.add(bid)
        base = os.path.basename(p)[:-4]
        names = {base, str(info.get("CFBundleDisplayName") or ""), str(info.get("CFBundleName") or ""), local.get(p, "")}
        names = [n[:-4] if n.endswith(".app") else n for n in names if n and n != "-"]
        rows.append({"path": p, "name": local.get(p) if local.get(p) not in (None, "", "-") else base, "base": base, "bid": bid,
                     "keys": sorted({_norm(n) for n in names})})
    _APPS.update(at=time.time(), rows=rows)
    return rows


def find_launchable(q):
    k = _norm(q)
    if not k:
        return None, []
    rows = launchable_apps()
    exact = [r for r in rows if k in r["keys"]]
    if exact:
        return exact[0], []
    part = [r for r in rows if any(k in x or (len(x) >= 2 and x in k) for x in r["keys"])]
    if len(part) == 1:
        return part[0], []
    return None, [r["name"] for r in part[:8]]


class Tools:
    def __init__(self, friday):
        self.f = friday
        self.ops = {}   # 等确认的操作 id -> {at, what, run}
        self.ext = {}   # server.py 装上：news（NewsRoom）、apps（登记表）、do_action

    # ---------- 等确认 ----------
    def _ask(self, what, run, emit, extra=None):
        now = time.time()
        for k in [k for k, v in self.ops.items() if now - v["at"] > OP_TTL]:
            self.ops.pop(k, None)
        oid = uuid.uuid4().hex[:8]
        self.ops[oid] = {"id": oid, "at": now, "what": what, "run": run}
        emit({"t": "ui", "action": "ask", "args": {"id": oid}, "title": what})
        r = {"needs_confirm": True, "id": oid, "what": what,
             "note": "还没做。用一句话告诉他要做什么，问他行不行；他明确同意后调用 confirm_action(id)。"}
        r.update(extra or {})
        return r

    def pending(self):
        now = time.time()
        return [{"id": v["id"], "what": v["what"]} for v in self.ops.values() if now - v["at"] < OP_TTL]

    def confirm(self, oid, said, yes, no, emit):
        said = (said or "").strip()
        if len(said) > 20 or not yes.search(said) or no.search(said):
            return {"error": "他最新一句话不是明确同意，不能做。先问他。"}
        op = self.ops.pop(str(oid or ""), None)
        if not op or time.time() - op["at"] > OP_TTL:
            return {"error": "这个操作已经过期或不存在，重新来一次"}
        try:
            r = op["run"]()
        except Exception as e:  # noqa: BLE001
            r = {"error": "出错了：%s" % type(e).__name__}
        emit({"t": "ui", "action": "done", "args": {"ok": not (isinstance(r, dict) and r.get("error"))},
              "title": op["what"] if not (isinstance(r, dict) and r.get("error")) else "没做成：" + str(r.get("error"))[:60]})
        return r

    # ---------- 分发 ----------
    def run(self, name, args, emit):
        fn = getattr(self, "t_" + name, None)
        if not fn:
            return {"error": "未知工具"}
        try:
            r = fn(args or {}, emit)
            if len(json.dumps(r, ensure_ascii=False, default=str)) > 9000:
                r = _clip(r)
            return r
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            return {"error": "出错了：%s" % type(e).__name__}

    # ---------- 资讯 ----------
    def _news(self):
        n = self.ext.get("news")
        if not n:
            raise RuntimeError("资讯页没装上")
        return n

    def t_news_read(self, a, emit):
        snap = self._news().snapshot()
        ed = snap.get("edition")
        title = snap.get("title") or "Vesper 日报"
        if not ed:
            return {"error": "%s还没出第一期%s" % (title, "（正在编）" if snap.get("busy") else ""), "next": snap.get("next")}
        sec = a.get("section") or "overview"
        meta = {"title": title, "edition": ed.get("name"), "date": ed.get("date"), "made_at": _hm(ed.get("made_at")),
                "issue": ed.get("issue"), "next": snap.get("next"), "busy": snap.get("busy")}
        if sec == "overview":
            fr = ed.get("front") or {}
            return dict(meta, lead=_story(fr.get("lead")), briefs=[b.get("title") for b in fr.get("briefs") or []],
                        frontier_lead=(_story((ed.get("frontier") or {}).get("lead"), False) or {}).get("title"),
                        script_lines=len(ed.get("script") or []), sections=SECTIONS,
                        note="要细节就再按栏目读；要他听完整日报就用 news_brief(play)。")
        if sec == "script":
            return dict(meta, script=ed.get("script") or [])
        if sec == "front":
            fr = ed.get("front") or {}
            return dict(meta, lead=_story(fr.get("lead")), stories=[_story(s) for s in fr.get("stories") or []],
                        briefs=[_story(s, False) for s in fr.get("briefs") or []], picks=[_story(s) for s in ed.get("picks") or []])
        if sec == "frontier":
            fr = ed.get("frontier") or {}
            return dict(meta, lead=_story(fr.get("lead")),
                        beats=[{"beat": b.get("beat"), "items": [_story(s) for s in b.get("items") or []]} for b in fr.get("beats") or [] if b.get("items")],
                        papers=[_story(s, False) for s in fr.get("papers") or []])
        if sec == "giants":
            return dict(meta, week=ed.get("giants_week"),
                        companies=[{"company": g.get("company"), "items": [_story(s) for s in g.get("items") or []]} for g in ed.get("giants") or [] if g.get("items")])
        if sec == "oss":
            o = ed.get("oss") or {}
            row = lambda r: {k: r.get(k) for k in ("repo", "desc", "why", "lang", "stars_today", "stars", "downloads", "likes") if r.get(k)}  # noqa: E731
            return dict(meta, software=[row(r) for r in o.get("sw") or []], hardware=[row(r) for r in o.get("hw") or []],
                        models=[row(r) for r in o.get("md") or []])
        if sec == "art":
            ar = ed.get("art") or {}
            return dict(meta, lead=_story(ar.get("lead")), items=[_story(s) for s in ar.get("items") or []])
        if sec == "invest":
            return dict(meta, news=[dict(_story(s), symbols=s.get("symbols"), impact=s.get("impact")) for s in ed.get("invest") or []],
                        note="这是自选股相关的新闻，不是持仓；现价用 market_quotes。")
        return {"error": "没有这个栏目"}

    def t_news_brief(self, a, emit):
        act = a.get("action") or "play"
        if act not in ("play", "resume", "pause", "restart", "next", "prev"):
            return {"error": "不支持的动作"}
        snap = self._news().snapshot()
        ed = snap.get("edition")
        if act in ("play", "resume", "restart") and not (ed and ed.get("script")):
            return {"error": "这一期没有口播稿，可以用 news_read 读给他"}
        emit({"t": "ui", "action": "news_brief", "args": {"action": act}, "title": snap.get("title") or "Vesper 日报"})
        return {"ok": True, "edition": (ed or {}).get("name"), "lines": len((ed or {}).get("script") or []),
                "note": "已经交给资讯页的播放器，等你这句话说完就开始播。回答只说一句很短的话，别把日报内容再念一遍。" if act in ("play", "resume", "restart") else "已经在屏幕上做了"}

    def t_phone_saved(self, a, emit):
        import tidings_bridge
        d = tidings_bridge.saved_items(200)
        q = str(a.get("q") or "").strip().lower()
        items = [x for x in d["items"] if not q or q in (str(x.get("title")) + str(x.get("summary")) + " ".join(x.get("tickers") or []) + str(x.get("note"))).lower()]
        if not d["updated"]:
            return {"error": "还没从手机同步过收藏（Mac 上的记忆同步没配对或没在跑）"}
        return {"updated": _hm(d["updated"]), "count": len(items),
                "items": [{"title": x.get("title"), "summary": (x.get("summary") or "")[:160], "tickers": x.get("tickers"),
                           "note": x.get("note"), "url": x.get("url"), "saved": _hm(x.get("saved"))} for x in items[:12]],
                "note": "资讯页「投资」栏下面也能看到这些。"}

    def t_news_refresh(self, a, emit):
        import threading
        n = self._news()
        snap = n.snapshot()
        if snap.get("busy"):
            return {"ok": True, "note": "正在编这一期，稍等一两分钟"}
        if snap.get("spent_today", 0) >= snap.get("budget", 1e9):
            return {"error": "今天的资讯预算用完了，停在上一期"}
        threading.Thread(target=n.generate, kwargs={"manual": True}, daemon=True).start()
        return {"ok": True, "note": "开始重编了，大约 1～3 分钟后资讯页会换成新的一期"}

    def t_news_rules(self, a, emit):
        n = self._news()
        act = a.get("action") or "list"
        if act == "list":
            return n.rules_status()
        words = a.get("words")
        if isinstance(words, str):
            words = [words]
        r = n.rules.change(a.get("kind"), act, words or [])
        if r.get("ok"):
            kind = "屏蔽词" if a.get("kind") == "block" else "关注词"
            emit({"t": "ui", "action": "news_rules", "args": {}, "title": "资讯%s：%s %s" % (kind, "加了" if act == "add" else "删了", "、".join(words or []))})
            r["note"] = "下一期开始生效；要马上看效果可以 news_refresh（花钱）。"
        return r

    # ---------- 灵感库 ----------
    def _inspo(self):
        n = self.ext.get("inspo")
        if not n:
            raise RuntimeError("灵感库没装上")
        return n

    def t_inspo_read(self, a, emit):
        return self._inspo().read(a.get("view") or "overview", a.get("category"), a.get("site"), a.get("query"))

    def t_inspo_mark(self, a, emit):
        r = self._inspo().act(a.get("site"), a.get("action"), by="vesper")
        if r.get("ok"):
            s = r["site"]
            word = {"fav": "收藏了", "keep": "收藏了", "unfav": "取消收藏，回到首页了", "delete": "删到「已删除」了（能放回）",
                    "restore": "放回来了"}.get(a.get("action"), "改好了")
            emit({"t": "ui", "action": "inspo", "args": {"id": s["id"]}, "title": "灵感库：%s %s" % (s["name"], word)})
        return r

    def t_inspo_add(self, a, emit):
        r = self._inspo().add(a.get("url"), a.get("name"), a.get("category"), a.get("desc"), by="vesper")
        if r.get("ok"):
            emit({"t": "ui", "action": "inspo", "args": {"id": r["site"]["id"]}, "title": "灵感库：收进了 " + r["site"]["name"]})
        return r

    def t_inspo_find_new(self, a, emit):
        import threading
        n = self._inspo()
        if not n.enabled():
            return {"error": "每日新收录没开（没有 DeepSeek key），没法联网找"}
        if n.job["busy"]:
            return {"ok": True, "note": "正在找，稍等一两分钟"}
        if n.spent_today() >= n.budget:
            return {"error": "今天灵感库的预算用完了，明天再找"}
        threading.Thread(target=n.discover, kwargs={"manual": True}, daemon=True).start()
        emit({"t": "ui", "action": "inspo", "args": {}, "title": "灵感库：开始联网找新站"})
        return {"ok": True, "note": "开始找了，一两分钟后灵感库里会多一个「待决定」的新站"}

    def t_market_quotes(self, a, emit):
        n = self._news()
        m = n.market_status()
        for _ in range(6):  # 小助手按需启动，第一次要等几秒
            if m.get("state") not in ("starting",) and not m.get("stale"):
                break
            time.sleep(0.5)
            m = n.market_status()
        st = m.get("state")
        if st != "ok":
            why = {"not_installed": "长桥行情组件还没装", "setup": "长桥行情组件正在安装", "auth": "长桥还没授权（资讯页投资栏点「连接长桥」）",
                   "starting": "行情正在连接，过几秒再问"}.get(st, m.get("error") or "行情暂时拿不到")
            return {"error": why, "state": st}
        qs = m.get("quotes") or {}
        rows = []
        for sym, q in qs.items():
            r = {"symbol": sym, "name": q.get("name"), "last": q.get("last"), "change_pct": _pct(q.get("last"), q.get("prev_close"))}
            post = q.get("post") or q.get("pre")
            if isinstance(post, dict) and post.get("last"):
                r["ext_hours"] = {"kind": "盘后" if q.get("post") else "盘前", "last": round(post["last"], 2),
                                  "change_pct": _pct(post.get("last"), q.get("last"))}
            rows.append(r)
        want = str(a.get("symbol") or "").strip().upper()
        if want:
            hit = [r for r in rows if want in r["symbol"].upper() or want in str(r.get("name") or "").upper()]
            if not hit:
                return {"error": "自选里没有「%s」" % a.get("symbol"), "watchlist": [r["name"] or r["symbol"] for r in rows]}
            rows = hit
        out = {"quotes": rows, "updated": _hm(m.get("updated")), "stale": bool(m.get("stale"))}
        if not want:
            out["indices"] = [{"name": i.get("name"), "last": i.get("last"), "change_pct": _pct(i.get("last"), i.get("prev_close"))}
                              for i in m.get("indices") or []]
            out["temperature"] = m.get("temp")
            out["groups"] = [{"name": g.get("name"), "count": len(g.get("symbols") or [])} for g in m.get("groups") or []]
        out["note"] = "这是自选股行情（只读），不是持仓。"
        return out

    # ---------- 进程 ----------
    def t_top_processes(self, a, emit):
        import procs
        kind = a.get("kind") if a.get("kind") in ("cpu", "mem", "gpu") else "cpu"
        n = max(3, min(15, int(a.get("n") or 8)))
        r = procs.top_by(kind, n)
        rows = [{"pid": x["pid"], "name": x["name"], "cpu": x.get("cpu"), "mem_mb": round(x["mem"] / 1048576) if x.get("mem") else None,
                 "gpu": x.get("gpu"), "deck": x.get("own"), "can_quit": x.get("killable") and not x.get("own")} for x in r["rows"]]
        out = {"kind": kind, "rows": rows}
        if kind == "gpu" and not r.get("gpu_ok"):
            out["note"] = "这台机器拿不到每个进程的 GPU 占用"
        return out

    def t_process_quit(self, a, emit):
        import procs
        try:
            pid = int(a.get("pid"))
        except (TypeError, ValueError):
            return {"error": "pid 不对"}
        name, force = str(a.get("name") or ""), bool(a.get("force"))
        row = next((x for x in procs.snapshot()["rows"] if x["pid"] == pid), None)
        if not row:
            return {"error": "这个进程已经不在了"}
        if row["name"] != name:
            return {"error": "进程号 %d 现在是「%s」，不是「%s」" % (pid, row["name"], name)}
        if row.get("own"):
            return {"error": "「%s」是 Deck 自己要用的（%s），不能结束" % (name, row["own"])}
        if not row.get("killable"):
            return {"error": "「%s」是系统进程或不是你的进程，不能结束" % name}
        return self._ask(("强制结束" if force else "结束") + "进程「%s」" % name, lambda: procs.kill(pid, name, force), emit)

    # ---------- 磁盘 ----------
    def t_tidings_setup(self, a, emit):
        import deckos
        if deckos.WIN:
            return {"error": "Windows 版没有这一项"}
        import tidings_setup as ts
        act = a.get("action") or "status"
        st = ts.status()
        if act == "status":
            L, t = st["local"], st["tailscale"]
            need = []
            if st["mode"] == "local":
                if not (L["web"] and L["engine"]):
                    need.append("后台服务没在运行（可以重新安装）")
                if not st["https"]:
                    need.append("Mac 和 iPhone 装 Tailscale 并登录同一账号" if not t["found"] else "登录 Tailscale" if not t["running"] else "开 HTTPS（https）")
                if not L["deepseek"]:
                    need.append("填 DeepSeek key（use_deck_key，可选）")
                if L["dry_run"]:
                    need.append("结束试运行、开始推送（start_push）")
            elif st["mode"] == "none":
                need.append("还没装：install（这台 Mac）" if L["available"] else "这份 Deck 不带 Tidings，要装在 24 小时主机上")
            return {"where": {"local": "这台 Mac", "remote": "24 小时主机", "none": "没装"}[st["mode"]], "phone_url": st["https"] or None,
                    "still_needed": need, "installing": bool(st["job"]["running"]),
                    "memory_shared": bool(st["memsync"]["url"]) and (st["mode"] != "remote" or st["memsync"]["ok"])}
        if act in ("install", "uninstall"):
            if act == "install" and st["mode"] == "local":
                return {"ok": True, "note": "已经装好了"}

            def go():
                r = ts.act(act, {})
                if not r.get("error"):
                    emit({"t": "ui", "action": "tidings", "args": {}, "title": "开始安装 Tidings" if act == "install" else "停用了 Tidings"})
                return r
            return self._ask("在这台 Mac 上安装 Tidings（后台慢慢装，1～3 分钟）" if act == "install" else "停用 Tidings（数据和配置都留着）", go, emit)
        op = {"show_qr": "qr", "https": "serve", "use_deck_key": "key", "start_push": "live", "pair": "pair"}.get(act)
        if not op:
            return {"error": "不认识的操作"}
        r = ts.act(op, {}, getattr(self.f, "key_fn", None))
        if not r.get("error"):
            emit({"t": "ui", "action": "tidings", "args": {"qr": r} if op == "qr" else {},
                  "title": {"qr": "给手机出了扫码登录", "serve": "给 Tidings 开了 HTTPS", "key": "填好了 DeepSeek key", "live": "Tidings 开始推送", "pair": "Tidings 和 Deck 共用记忆"}[op]})
            if op == "qr":
                return {"ok": True, "note": "二维码已显示在 Deck 设置里，10 分钟内有效、只能用一次。别把链接念出来或发出去。"}
        return r

    def t_ntfs_disk(self, a, emit):
        import deckos
        if deckos.WIN:
            return {"error": "Windows 本来就能读写 NTFS，不需要这个"}
        import ntfsdisk
        act = a.get("action") or "status"
        st = ntfsdisk.status()
        s = st["setup"]
        brief = lambda d: {"disk": d["dev"], "name": d["name"], "size": d["size_h"], "state": {"rw": "可写", "ro": "只读", "off": "没挂上"}[d["state"]], "mount": d["mount"]}  # noqa: E731
        if act == "status":
            need = [n for k, n in (("macos_ok", "系统要 macOS 26 以上"), ("macfuse", "装 macFUSE"), ("ntfs3g", "编译 ntfs-3g"), ("helper", "装 NTFS 助手")) if not s.get(k)]
            if s.get("macfuse") and s.get("fskit") == "off":
                need.append("在系统设置 → 通用 → 登录项与扩展 → 文件系统扩展里打开 macFUSE")
            return {"ready": s["ready"], "still_needed": need, "installing": s["install"]["state"] == "running", "install_step": s["install"]["step"],
                    "install_error": s["install"]["error"] or None, "disks": [brief(d) for d in st["disks"]],
                    "busy": st["busy"], "last": st["last"] and {k: st["last"][k] for k in ("name", "label", "ok", "msg")}}
        if act == "open_settings":
            emit({"t": "ui", "action": "ntfs", "args": {}, "title": "打开了文件系统扩展设置"})
            return ntfsdisk.open_settings()
        if act == "install":
            if s["ready"]:
                return {"ok": True, "note": "已经装好了"}
            if not s["macos_ok"]:
                return {"error": "这台 Mac 系统太旧（要 macOS 26 以上）"}

            def go():
                emit({"t": "ui", "action": "ntfs", "args": {}, "title": "开始安装 NTFS 组件"})
                return dict(ntfsdisk.install()["setup"]["install"], note="会弹系统密码框（没装 macFUSE 时两次），要他自己输；装好后可能还要在系统设置里打开 macFUSE")
            return self._ask("安装 NTFS 读写组件（会弹系统密码框）", go, emit)
        disks = st["disks"]
        q = str(a.get("disk") or "").strip().lower()
        hit = [d for d in disks if q and (q == d["dev"] or q in d["name"].lower())] if q else disks
        if not disks:
            return {"error": "现在没插 NTFS 格式的盘"}
        if len(hit) != 1:
            return {"error": "插着好几块 NTFS 盘，说清楚是哪一块" if not q else "没找到「%s」" % a.get("disk"), "disks": [brief(d) for d in disks]}
        d = hit[0]
        op = {"enable_write": "rw", "readonly": "ro", "eject": "eject"}.get(act)
        if not op:
            return {"error": "未知动作"}
        if op == "rw" and d["state"] == "rw":
            return {"ok": True, "note": "「%s」已经能写了" % d["name"]}
        if op == "ro" and d["state"] != "rw":
            return {"ok": True, "note": "「%s」本来就是只读" % d["name"]}

        def run():
            emit({"t": "ui", "action": "ntfs", "args": {"dev": d["dev"]}, "title": {"rw": "开启写入", "ro": "改回只读", "eject": "推出"}[op] + "「%s」" % d["name"]})
            r = ntfsdisk.act(d["dev"], op)
            if r.get("error") and not r.get("busy"):
                return {"error": r["error"]}
            res = ntfsdisk.wait(240) or {}
            return {"ok": res.get("ok"), "msg": res.get("msg"), "error": None if res.get("ok") else res.get("msg") or "没做完"}
        if op == "rw":
            return self._ask("开启「%s」的写入（重要文件请先备份，拔盘前先推出）" % d["name"], run, emit, {"disk": brief(d)})
        if op == "eject" and d["state"] == "rw":
            return self._ask("推出「%s」（等数据写完再推）" % d["name"], run, emit, {"disk": brief(d)})
        return run()

    def t_disk_usage(self, a, emit):
        import diskwatch
        vid = str(a.get("vol") or "mac")[:40]
        view = a.get("view") or "overview"
        gb = lambda b: round(b / 1e9, 1) if isinstance(b, (int, float)) else None  # noqa: E731
        if view == "overview":
            o = diskwatch.overview(vid)
            return {"volumes": [{"id": v["id"], "name": v["name"], "free_gb": gb(v["free"]), "total_gb": gb(v["total"]), "used_pct": v["pct"], "external": v["ext"], **({"ntfs": "可写" if v["ntfs"]["state"] == "rw" else "只读（NTFS，可用 ntfs_disk 开启写入）"} if v.get("ntfs") else {})} for v in o["vols"]],
                    "today_drop_gb": gb(o.get("day_drop")), "biggest_grower": o.get("top") and {"app": o["top"]["app"], "gb": gb(o["top"]["delta"])},
                    "full_disk_access": o.get("fda")}
        if view == "grow":
            win = {"hour": 3600, "day": 86400, "week": 7 * 86400}.get(a.get("window"), 86400)
            g = diskwatch.growth(vid, win, 10)
            return {"window": a.get("window") or "day", "state": g.get("state"),
                    "rows": [{"name": r.get("app") or r.get("name"), "path": r.get("path"), "delta_gb": gb(r.get("delta")), "size_gb": gb(r.get("size"))} for r in g.get("rows") or []]}
        if view == "recent":
            r = diskwatch.recent(vid)
            for _ in range(10):
                if not r.get("loading"):
                    break
                time.sleep(1)
                r = diskwatch.recent(vid)
            return {k: v for k, v in r.items() if k in ("rows", "items", "loading", "error", "note")} or r
        if view == "writers":
            w = diskwatch.WRITERS.top(600)
            return w
        return {"error": "没有这个视图"}

    # ---------- GitHub ----------
    def t_github_repo(self, a, emit):
        src = self.f.hub.sources.get("github")
        if not src:
            return {"error": "GitHub 卡片没开"}
        q = str(a.get("repo") or "").strip().lower()
        repos = [r["nameWithOwner"] for r in getattr(src, "repos", []) or []]
        hit = [r for r in repos if r.lower() == q or r.split("/")[-1].lower() == q] or [r for r in repos if q and q in r.lower()]
        if not hit:
            return {"error": "GitHub 卡片里没有叫「%s」的仓库" % a.get("repo"), "repos": [r.split("/")[-1] for r in repos][:30]}
        d = src.detail(hit[0])
        if isinstance(d, dict) and not d.get("error"):
            d = {k: v for k, v in d.items() if k != "views"} if len(str(d)) > 6000 else d
        return {"repo": hit[0], "detail": d}

    # ---------- 应用 ----------
    def _find_app(self, q, registry_only=False):
        import apptools
        q = str(q or "").strip().lower().replace(" ", "")
        if not q:
            return None, None
        for a in (self.ext.get("apps") or (lambda: []))():
            names = [a.get("id", ""), a.get("name", ""), a.get("proc", "")]
            if any(q == n.lower().replace(" ", "") for n in names if n) or any(q in n.lower().replace(" ", "") for n in names if n and len(q) >= 3):
                return "reg", a
        if registry_only:
            return None, None
        apps = apptools.list_apps()
        exact = [x for x in apps if x["name"].lower().replace(" ", "") == q]
        part = [x for x in apps if q in x["name"].lower().replace(" ", "")]
        hit = exact or (part if len(part) == 1 else [])
        if hit:
            return "app", hit[0]
        return None, [x["name"] for x in part[:8]]

    def t_app_control(self, a, emit):
        import apptools
        act = a.get("action")
        kind, app = self._find_app(a.get("app"), registry_only=True)
        if kind != "reg":
            return self._app_generic(a.get("app"), act, emit)
        do = self.ext.get("do_action")
        name = app.get("name")
        if kind == "reg":
            if app.get("kind") == "agent":
                if act != "restart":
                    return {"error": "「%s」是后台服务，只能重启" % name}
                return self._ask("重启后台服务「%s」" % name, lambda: do(app["id"], "restart"), emit)
            if act in ("open", "reveal"):
                r = do(app["id"], act)
                if r.get("ok"):
                    emit({"t": "ui", "action": "app_" + act, "args": {}, "title": name})
                return r
            if act == "quit":
                return self._ask("退出「%s」" % name, lambda: do(app["id"], "quit"), emit)
            if act == "restart":
                def rs():
                    r = do(app["id"], "quit")
                    time.sleep(2.5)
                    return do(app["id"], "open") if r.get("ok") else r
                return self._ask("重启「%s」" % name, rs, emit)
            return {"error": "未知动作"}
        return {"error": "未知动作"}

    def _app_generic(self, q, act, emit):
        if deckos.WIN:  # Windows：开始菜单 / 应用路径里找，退出、重启先问
            from winport import appctl
            return appctl.vesper_action(q, act, emit, self._ask)
        import apptools
        app, maybe = find_launchable(q)
        if not app:
            return {"error": "没找到叫「%s」的应用" % q, "maybe": maybe}
        name, path, bid = app["name"], app["path"], app["bid"]
        if not re.fullmatch(r"[A-Za-z0-9.\-_]{1,200}", bid):
            return {"error": "「%s」的 bundle id 不正常，不碰它" % name}
        if act == "open":
            ok = apptools._run(["open", "-b", bid], 15)[0] == 0
            if ok:
                emit({"t": "ui", "action": "app_open", "args": {}, "title": name})
            return {"ok": ok, "app": name} if ok else {"error": "没打开「%s」" % name}
        if act == "reveal":
            ok = apptools._run(["open", "-R", path], 15)[0] == 0
            if ok:
                emit({"t": "ui", "action": "app_reveal", "args": {}, "title": name})
            return {"ok": ok}
        if app["base"] in NO_QUIT or bid.startswith("io.github.deckformac.") or bid == "com.apple.finder":
            return {"error": "「%s」是系统或 Deck 自己要用的，不能从这里退出" % name}
        running = "%s/Contents/MacOS/" % path in apptools._running_apps()

        def quit_():
            code, _, err = apptools._run(["osascript", "-e", 'tell application id "%s" to quit' % bid], 20)
            return {"ok": code == 0, "error": None if code == 0 else "没能退出：%s" % err.strip()[:120]}
        if act == "quit":
            if not running:
                return {"ok": True, "note": "「%s」本来就没开" % name}
            return self._ask("退出「%s」" % name, quit_, emit)
        if act == "restart":
            def rs():
                r = quit_() if running else {"ok": True}
                time.sleep(2.5)
                return {"ok": apptools._run(["open", "-b", bid], 15)[0] == 0} if r.get("ok") else r
            return self._ask("重启「%s」" % name, rs, emit)
        return {"error": "未知动作"}

    def t_uninstall_app(self, a, emit):
        import apptools
        kind, app = self._find_app(a.get("app"))
        if kind == "reg":
            path = app.get("path")
            hit = next((x for x in apptools.list_apps() if x["path"] == path), None) if path else None
            if not hit:
                return {"error": "「%s」不是普通应用，不能这样卸载" % app.get("name")}
            app = hit
        elif not kind:
            return {"error": "没找到叫「%s」的应用" % a.get("app"), "maybe": app or []}
        plan = apptools.uninstall_plan(app["path"])
        if plan.get("error"):
            return plan
        picks = [i["i"] for i in plan["items"] if i["on"] and not i["admin"]]
        size = sum(i["bytes"] or 0 for i in plan["items"] if i["i"] in picks)
        skipped = [i["path"] for i in plan["items"] if not i["on"] or i["admin"]]
        what = "卸载「%s」（%d 项，共 %s，移到废纸篓）" % (app["name"], len(picks), apptools.human(size))
        return self._ask(what, lambda: apptools.execute(plan["id"], picks), emit,
                         {"items": [i["path"] for i in plan["items"] if i["i"] in picks][:12], "not_touched": skipped[:8],
                          "running": app.get("running")})

    # ---------- 工具箱 ----------
    def t_toolbox_scan(self, a, emit):
        import apptools
        kind = a.get("kind")
        if kind == "apps":
            apps = apptools.list_apps()
            return {"count": len(apps), "apps": [{"name": x["name"], "version": x["version"], "mb": round((x["bytes"] or 0) / 1048576),
                                                  "running": x["running"]} for x in apps if not x["protected"]][:80]}
        fn = {"space": apptools.space_overview, "junk": apptools.junk_scan, "files": apptools.files_scan, "updates": apptools.updates_check}.get(kind)
        if not fn:
            return {"error": "没有这种扫描"}
        args = (200,) if kind == "files" else ()
        jid = apptools.start_job(kind, fn, *args)
        t0 = time.time()
        j = apptools.job(jid)
        while j.get("state") == "running" and time.time() - t0 < 40:
            time.sleep(1)
            j = apptools.job(jid)
        if j.get("state") == "running":
            return {"running": True, "note": "还在扫（%s），过一会儿再问我或者打开工具箱看" % (j.get("progress") or "")}
        r = j.get("result") or {}
        if isinstance(r, dict) and r.get("error"):
            return r
        h = apptools.human
        if kind == "junk":
            return {"plan_id": r.get("id"), "total": h(r.get("bytes") or 0),
                    "rules": [{"id": x["id"], "label": x.get("label"), "size": h(x.get("bytes") or 0), "count": x.get("count"), "default_on": x.get("on")}
                              for x in r.get("rules") or []],
                    "note": "要清的话调用 junk_clean(plan_id)（先确认）。清单一小时内有效。"}
        if kind == "space":
            rows = r if isinstance(r, list) else []
            return {"rows": [{"path": x.get("path"), "size": h(x["bytes"]) if x.get("bytes") is not None else "太大没算完"} for x in rows[:15]]}
        if kind == "files":
            items = r.get("items") or []
            return {"count": len(items), "items": [{k: x.get(k) for k in ("path", "bytes", "kind", "age_days", "dup") if k in x} for x in items[:15]],
                    "note": "整理文件请在工具箱里勾选后点按钮（Vesper 不替你挑文件删）。"}
        if kind == "updates":
            pick = lambda xs: [{k: x.get(k) for k in ("name", "token", "from", "to") if x.get(k)} for x in xs][:20]  # noqa: E731
            return {"brew_apps": pick(r.get("brew") or []), "brew_tools": pick(r.get("formula") or []), "sparkle": pick(r.get("sparkle") or []),
                    "app_store": pick(r.get("mas") or []),
                    "note": "升级请在工具箱的「更新」里点。"}
        return r

    def t_junk_clean(self, a, emit):
        import apptools
        pid = str(a.get("plan_id") or "")
        plan = apptools.PLANS.get(pid)
        if not plan or plan.get("kind") != "junk":
            return {"error": "清单过期了，先 toolbox_scan(junk) 重新扫"}
        rules = plan["cplan"]["rules"]
        want = [str(x) for x in (a.get("rules") or [])] or [r["id"] for r in rules if r["on"]]
        pick = [r for r in rules if r["id"] in want]
        if not pick:
            return {"error": "没有勾选任何项目"}
        size = sum(r["bytes"] for r in pick)
        return self._ask("把 %s 垃圾移到废纸篓（%s）" % (apptools.human(size), "、".join(r.get("label", r["id"]) for r in pick[:4])),
                         lambda: apptools.junk_execute(pid, [r["id"] for r in pick]), emit)

    # ---------- Agent 进度（11-09） ----------
    def t_agent_progress(self, a, emit):
        import agentpace
        act, ag = a.get("action"), a.get("agent")
        if act in ("on", "off"):
            if ag not in agentpace.AGENTS:
                return {"error": "agent 填 claude / codex / deepseek"}
            name = agentpace.AGENTS[ag]

            def go():
                r = agentpace.setup(ag, act == "on")
                try:
                    self.f.hub.refresh("agents")
                except Exception:  # noqa: BLE001
                    pass
                if r.get("ok"):
                    r["note"] = (name + " 装好了，新开的会话才会报进度" if act == "on" else "已关掉 " + name + " 的进度上报") + \
                        ("；" + r["note"] if r.get("note") else "")
                return r
            return self._ask(("打开 %s 的进度上报（给它装一个本机小工具）" if act == "on" else "关掉 %s 的进度上报") % name, go, emit)
        d = agentpace.snapshot()
        now = time.time()
        st = {"running": "进行中", "quiet": "超过 15 分钟没报（可能在等他回复）", "done": "完成", "stopped": "会话已关"}
        tasks = [{"agent": t["agent_name"], "task": t["task"] or t["project"], "project": t["project"], "percent": t["percent"],
                  "where_from": "从会话日志看到的（Agent 没自报百分比%s）" % ("，百分比按它列的计划清单算" if t.get("pct_from") == "plan" else "") if t.get("source") == "log" else "Agent 自己报的",
                  "state": st[t["state"]], "step": t["step"], "minutes_ago": round((now - t["at"]) / 60, 1),
                  "running_minutes": round((now - t["since"]) / 60) if t.get("since") else None,
                  "recent_steps": [{"minutes_ago": round((now - x["t"]) / 60, 1), "percent": x["p"], "step": x["s"]} for x in (t.get("log") or [])[-5:]],
                  "deepseek_summary": (d.get("summaries") or {}).get(t["id"], {}).get("text")} for t in d["tasks"]]
        return {"tasks": tasks, "reporting_on": {v["name"]: v["on"] for v in d["setup"].values()},
                "note": "百分比是 Agent 自己估的。" if tasks else ("没有任务。" if d["any_on"] else "还没打开任何 Agent 的进度上报，可以用 on 打开。")}

    # ---------- 设置 / 显示方式 ----------
    def t_deck_setting(self, a, emit):
        name, val = a.get("name"), str(a.get("value") or "").strip().lower()
        if name == "card":
            key = str(a.get("card") or "").strip()
            snap = self.f.hub.snapshot()
            if key not in snap["sources"]:
                hit = [k for k, s in snap["sources"].items() if key and (key in s["title"] or s["title"] in key)]
                if not hit:
                    return {"error": "没有这张卡片", "cards": {k: s["title"] for k, s in snap["sources"].items()}}
                key = hit[0]
            show = val in ("show", "on", "true", "1", "显示")
            title = snap["sources"][key]["title"]
            emit({"t": "ui", "action": "deck_setting", "args": {"name": "card", "card": key, "value": "show" if show else "hide"}, "title": title})
            return {"ok": True, "note": ("显示了「%s」" if show else "隐藏了「%s」（设置里能再打开）") % title}
        opts = SETTINGS.get(name)
        if not opts:
            return {"error": "没有这个设置"}
        if deckos.WIN and name in ("skin", "glass"):
            return {"error": "Windows 版只有新拟态一种皮肤，没有玻璃效果，这个不用改"}
        if name == "lang":
            val = {"english": "en", "英文": "en", "英语": "en", "chinese": "zh", "中文": "zh", "system": "auto", "跟随系统": "auto"}.get(val, val)
        if name in ("sfx", "reduce"):
            val = "on" if val in ("on", "true", "1", "开", "打开") else "off" if val in ("off", "false", "0", "关", "关闭") else val
        if val not in opts:
            return {"error": "可选值：%s" % "、".join("%s=%s" % kv for kv in opts.items())}
        emit({"t": "ui", "action": "deck_setting", "args": {"name": name, "value": val}, "title": "%s：%s" % (SETTING_NAMES[name], opts[val])})
        return {"ok": True, "note": "已经改成%s「%s」" % (SETTING_NAMES[name], opts[val])}

    def t_display_mode(self, a, emit):
        m = a.get("mode")
        if m not in ("auto", "ext", "notch"):
            return {"error": "只能是 auto / ext / notch"}
        label = ({"auto": "自动", "ext": "窗口", "notch": "顶部面板"} if deckos.WIN else {"auto": "自动", "ext": "扩展屏", "notch": "刘海"})[m]
        emit({"t": "ui", "action": "display_mode", "args": {"mode": m}, "title": label})
        return {"ok": True, "note": "显示方式改成「%s」了（只在 Deck 应用里有效，网页里打开时没这个开关）" % label}

    # ---------- 每日清理 ----------
    def t_daily_cleanup(self, a, emit):
        import daily_clean
        act = a.get("action")
        if act in ("auto_on", "auto_off"):
            daily_clean.set_auto(act == "auto_on")
            hub = self.f.hub
            try:
                hub.refresh("cleanup")
            except Exception:  # noqa: BLE001
                pass
            return {"ok": True, "note": "每晚 23:30 核对完直接移进废纸篓" if act == "auto_on" else "每晚 23:30 先问他再清"}
        if act == "run_now":
            pend = (daily_clean.state().get("pending") or {})
            what = "现在按每日清理的规则清一次（DeepSeek 核对，移进废纸篓，能放回；上次检测约能腾出 %s）" % _human(pend.get("bytes") or 0)

            def go():
                import threading
                box = {}
                th = threading.Thread(target=lambda: box.update(rec=daily_clean.run_now()), name="vesper-clean", daemon=True)
                th.start()
                th.join(45)  # 一般几十秒；DeepSeek 慢时别一直卡着对话，后台接着清
                if th.is_alive():
                    return {"running": True, "note": "还在清（DeepSeek 在逐项核对），一两分钟后用 daily_cleanup(status) 看结果；每日清理卡片也会更新。"}
                rec = box.get("rec") or {"error": "清理出错了"}
                try:
                    self.f.hub.refresh("cleanup")
                except Exception:  # noqa: BLE001
                    pass
                if rec.get("error"):
                    return rec
                return {"moved": rec.get("count"), "freed_after_emptying_trash": _human(rec.get("bytes") or 0), "run_id": rec.get("run_id"),
                        "kept_by_deepseek": rec.get("kept"), "failed": rec.get("failed"), "deepseek_down": rec.get("deepseek_down"),
                        "trash_bytes": _trash(),
                        "note": "东西在废纸篓里，清空废纸篓才真正腾出空间；正开着的应用的缓存、Chrome 正在用的副本这次不会清。"}
            return self._ask(what, go, emit)
        if act == "undo":
            rid = str(a.get("run_id") or "")
            if not rid:
                runs = list(self.f._runs())
                if not runs:
                    return {"error": "没有可以放回的清理记录"}
                rid = sorted(runs, key=lambda k: self.f._runs()[k]["at"])[-1]
            r = self.f.cleanup_undo(rid)
            if not r.get("error"):
                emit({"t": "ui", "action": "done", "args": {"ok": True}, "title": "放回了 %s 项" % r.get("restored")})
                self.f.hub.refresh("cleanup")
            return r
        st = daily_clean.state()
        st = {k: (_hm(v) if k in ("next_at", "checked_at") and isinstance(v, (int, float)) else v)
              for k, v in st.items() if k in ("auto", "last_daily", "next_at", "checked_at", "pending")}
        sysd = daily_clean.state().get("sysdata") or {}
        st["leaks_now"] = [{"label": x["label"], "size": _human(x["bytes"])} for x in sysd.get("leaks") or []]
        st["trash_bytes"] = _trash()
        st["note"] = "Chrome 残留副本里包含 Chrome 正在用的那份（约 1.4GB），退出 Chrome 才会消失，不能清。移进废纸篓的东西要清空废纸篓才腾出空间。"
        runs = self.f._runs()
        st["undo_runs"] = [{"run_id": k, "at": _hm(v["at"]), "count": len(v.get("moved") or [])} for k, v in sorted(runs.items(), key=lambda kv: -kv[1]["at"])]
        return st
