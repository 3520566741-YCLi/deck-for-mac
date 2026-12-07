<div align="center">

<img src="../docs/images/tidings/icon.png" width="112" alt="Tidings 图标">

<h1>Tidings</h1>

<p><b>Deck 家族的手机成员：24 小时盯着股票和加密货币快讯，重要的才推给你</b><br>可以装在一台 24 小时开着的小主机上，也可以直接装在跑 Deck 的 Mac 上；手机上是一个可以「添加到主屏幕」的网页 App。</p>

<p><b>中文</b> · <a href="README.en.md">English</a> · <a href="../README.md">回到 Deck</a></p>

</div>

> [!NOTE]
> Tidings 只是提醒工具，不是投资建议。来自社交媒体和 Telegram 频道的消息很多是传闻，Tidings 会标出来，但不保证真假。

## 它能做什么

| | 功能 | 一句话 |
|---|---|---|
| ⚡ | **快讯** | 抓华尔街见闻、新浪 7x24、Google 新闻、CoinDesk、The Block、Cointelegraph、公司官方新闻稿和 Telegram 公开频道。同一件事被多家报道只算一条，DeepSeek 给每条打 1～5 分。 |
| 🔔 | **只推重要的** | 推送前再核对一次：旧闻翻炒不推、例行公告不推，有官方或主流媒体证实的去掉「传闻」标记。推送只有三行：标题结论、关键数字、来源。用 [ntfy](https://ntfy.sh/) 推到手机，也可以开网页推送。 |
| ☀️ | **今天** | 固定时刻：07:30「今日三件事」、12:30 午报、21:00 晚报，一期只调用一次大模型，只能引用真实抓到的消息编号。顶上一键听，通勤时锁屏也能播（有 Mac 时用 Vesper 的声音生成音频）。22:30–07:00 勿扰，只有关注标的的大事照推。 |
| 👆 | **看完就处理** | 每条消息四个按钮：收藏 / 问 Vesper / 存 Notion / 这类少推。「少推」真的会降低这类消息的分数和推送，设置里能随时撤回。 |
| 🔖 | **收藏** | 没收藏的消息第二天只留标题和原文链接，30 天后删掉；收藏的永久保留完整图文，想长期存档的可以一键存进 Notion。 |
| 💬 | **助手 Vesper** | 和 Mac 上 Deck 里的助手是同一个，共用一份长期记忆。能帮你加关注、改设置、查消息、写讨论文案。 |
| ⚙️ | **设置** | 关注列表、推送门槛、日报时间、ntfy、网页推送、Notion、Telegram 讨论群、记忆同步的设备，都在手机上改。 |

截图会在发版前补上（中文界面；英文界面还没有做）。

## 和 Deck 怎么配合

```
 三端：Mac（Deck）  ⇄  24 小时主机（Tidings 后端）  ⇄  手机（Tidings 网页 App）
 两端：Mac（Deck + Tidings 后端）  ⇄  手机（Tidings 网页 App）
   记忆同步：Mac 上的 manager/memsync.py 每 5 分钟和 Tidings 后端交换一次 Vesper 的记忆
```

- **手机管看和判断**：「今天」页签、快讯、收藏、问 Vesper 都在手机上。
- **Tidings 后端管 24 小时**：抓取、打分、推送、日报、少推规则、收藏都在后端。三端时后端在 24 小时主机上，Mac 关机也照常工作；两端时后端就在 Mac 上，Mac 睡着时一起暂停。
- **Mac 管 Mac 上的事**：Mac 开着时，Deck 每 5 分钟顺手做三件事：把手机上的收藏拉到 Deck 资讯页；只把「Agent 做完了」和「磁盘快满（< 10%）」这两类事推到手机；用 Vesper 的声音在本机合成日报口播传回手机。Mac 关机时口播退回手机朗读（锁屏会停，界面会写明），其他功能不受影响。清理、磁盘这些 Mac 功能不搬到手机。
- **记忆互通**：在手机上对 Vesper 说的事，Mac 上的 Vesper 也知道，反过来也一样。配对时 Mac 只把随机令牌的哈希发给 Tidings 后端，你在手机上点「允许」才生效。
- **只有一个仓库、一份版本号**：Tidings 和 Deck 一起发版，更新记录都在 [CHANGELOG.md](../CHANGELOG.md)。

## 省钱设计

大模型只用 [DeepSeek](https://platform.deepseek.com/)，按调用量付费，所以每一处调用都尽量省，但功能不打折：

- **本机先过一遍**：同一件事的不同报道在入库时就按指纹合并，只打一次分；启动时的积压和发布超过 3 小时的旧消息只用本机关键词规则打分，不花钱也不推送。
- **攒成一批再问**：一次最多 20 条一起打分，系统提示词固定放在最前面，方便命中 DeepSeek 的上下文缓存（命中部分的价格大约是正常价的五十分之一）。
- **只在要推送前再核对**：只有可能推送的那几条才做第二次核对，其他消息不做。
- **日报一期一次**：「今日三件事」和口播稿在同一次调用里生成，默认时间都在 DeepSeek 的半价时段。
- **能不调就不调**：「这类少推」用本机话题表识别，口播在 Mac 本机合成，Mac 事件推送靠规则判断，这三样都不调用大模型；「问 Vesper」只在你点了才调用一次。
- **关掉「思考」**：打分、核对、日报都用非思考模式，又快又便宜。
- **有上限、会退让**：每天打分批数有上限（默认 400 批），超出、欠费或被限流时自动改用本机规则打分，关注股的大消息照样能推。
- **每一笔都记账**：每次调用按用途（打分 / 核对 / 日报 / 聊天 / 文案）分开记，设置页能看到今天用了多少 token、大约多少钱。

| 环节 | 每天大约调用几次 |
|---|---|
| 打分（攒批，本机初筛后） | 按消息量，每批 1 次，上限 400 批 |
| 推送前核对 | 个位数 |
| 日报（含今日三件事和口播稿） | 3 次 |
| 问 Vesper | 你点几次算几次 |
| 少推、口播、Mac 事件推送 | 0 |

默认模型是 `deepseek-flash`（旧名 deepseek-chat 已停用）。

Deck 这边也是同样的思路：资讯页编报纸前先在 Mac 上做初筛（屏蔽词、跨源去重、跨期不重复），所有调用按来源记账。

## 选一种装法

| | **三端（推荐）** | **两端** |
|---|---|---|
| 设备 | 24 小时主机跑 Tidings + Mac 跑 Deck + 手机 | Mac 同时跑 Deck 和 Tidings + 手机 |
| 适合 | 家里有迷你主机、NAS、树莓派、云服务器，或一台常开的 Mac | 只有一台 Mac，不想多买设备 |
| 24 小时快讯和推送 | ✅ 一直有 | ⚠️ Mac 睡着时停，醒来接着跑 |
| 07:30 / 12:30 / 21:00 日报 | ✅ 准点 | ⚠️ Mac 在睡就等醒来再出；超过 2 小时这一期跳过 |
| 手机在外面打开 | ✅ 随时 | ⚠️ Mac 醒着才能打开（手机上会显示「Tidings 未在运行」） |
| 和 Deck 共用记忆、收藏、口播 | ✅ 经 Tailscale 同步 | ✅ 同一台机器，直接走本机 |
| 安装命令 | `install.sh --mode server` | `install.sh --mode mac` |

两种装法功能一样，代码一样，以后也可以换：数据都在 `~/.tidings`，把这个文件夹拷到新机器上再跑一次安装脚本就行。

### Mac 睡着时会怎样（两端）

- Tidings 跟着 Mac 一起暂停，不会把 Mac 叫醒。醒来后接着抓取；睡着期间超过 3 小时的旧消息只用本机规则打分，**不会补推一堆旧消息**，也不花 DeepSeek 的钱。
- 想让它在插电时一直跑，安装时加 `--stay-awake-on-power`：插着电源时 Mac 不自动睡眠（屏幕照常熄灭），用电池时照常睡眠。合上盖子还是会睡（除非接了外接显示器）。随时可以去掉：不带这个参数再跑一次安装脚本。
- 想要早报准点：可以在「系统设置 → 电池 → 选项」或用 `sudo pmset repeat wake MTWRFSU 07:25:00` 让 Mac 每天 07:25 醒一次。这一步要你自己决定，安装脚本不会改电源设置。

### 不影响 Deck 和别的软件

- Tidings 只占 `127.0.0.1:8790` 一个端口（Deck 用 8777 / 8778）。端口被别的程序占了，安装脚本会停下来告诉你，不会去抢。
- 两端模式用 launchd 的后台模式运行（`ProcessType=Background`、`Nice=10`、低优先级磁盘读写），系统忙时会主动让路；不碰麦克风、音频和快捷键。
- 三端模式在 systemd 里限制了 CPU 和内存（见 `deploy/*.service`）。

## 需要什么

- **三端**：一台一直开着的 Linux 机器（迷你主机、NAS、树莓派 4/5、云服务器都行，内存 1 GB 就够）。**两端**：装着 Deck 的那台 Mac（macOS 13 以上）。都要 Python 3.10 以上；macOS 自带的 python3 版本太老，用 `brew install python@3.12` 装一个新的。
- [Tailscale](https://tailscale.com/)（推荐）：手机通过它安全地连回 Tidings，`tailscale serve` 顺便给网页加上 HTTPS（网页推送和「添加到主屏幕」需要 HTTPS）。两端模式在 Mac 上装 Tailscale 应用就行。也可以换成你自己的 HTTPS 反向代理。
- DeepSeek API key（可选：不填也能跑，只用关键词规则打分，没有日报和聊天）。
- 手机装 [ntfy](https://ntfy.sh/) App 收推送（免费，主题名就是密码）。
- 可选：Notion 内部集成（存档）、Telegram 机器人（手动把讨论文案发到群）。

## 安装

最省事的办法：把仓库交给你的 AI 编程助手，对它说：

> 请读 ~/deck-for-mac/tidings/README.md，帮我装好 Tidings。先问我用三端还是两端，检查环境，问我要不要 DeepSeek、ntfy、Notion，再一步一步来。API key 让我自己填，不要发给你。

### 三端：装在 24 小时主机上

在那台主机上：

```bash
git clone https://github.com/3520566741-YCLi/deck-for-mac.git ~/deck-for-mac
bash ~/deck-for-mac/tidings/deploy/install.sh --mode server   # 备份 → 独立 Python 环境 → 离线测试 → systemd 用户服务（默认试运行，不推送）
```

1. 把 DeepSeek key 填进 `~/.tidings/runtime/deepseek/.env` 的 `DEEPSEEK_API_KEY=` 后面（文件权限 600，不进 git）。
2. 试运行没问题后，删掉 `~/.tidings/runtime/radar/.env` 里的 `RADAR_DRY_RUN=1`，再 `systemctl --user restart tidings`。
3. 手机网页（在主机上运行）：
   ```bash
   tailscale serve --bg --https=8443 http://127.0.0.1:8790
   cd ~/deck-for-mac/tidings && ~/.local/share/tidings/venv/bin/python -m radar login-code   # 6 位一次性登录码，10 分钟有效
   ```
   手机装 Tailscale 并登录同一个账号，打开 `https://<主机名>.<tailnet>.ts.net:8443/`，输入登录码。iPhone 用 Safari 打开 → 分享 → 添加到主屏幕；网页推送要从主屏幕图标打开后再开。
4. ntfy：`python -m radar ntfy-topic` 显示订阅的主题名，在 ntfy App 里点「＋」粘贴。
5. 和 Deck 共用记忆（在装 Deck 的 Mac 上）：`python3 ~/deck-for-mac/manager/memsync.py pair https://<主机名>.<tailnet>.ts.net:8443`，再去手机「设置 → Vesper 的记忆」里点允许。

### 两端：和 Deck 装在同一台 Mac 上

在那台 Mac 上（Deck 已经在 `~/deck-for-mac`）：

```bash
bash ~/deck-for-mac/tidings/deploy/install.sh --mode mac                         # 只在 Mac 醒着时跑
bash ~/deck-for-mac/tidings/deploy/install.sh --mode mac --stay-awake-on-power   # 插电时不让 Mac 自动睡眠
```

1. DeepSeek key 和试运行同上；改完配置用 `launchctl kickstart -k gui/$(id -u)/com.deckfamily.tidings` 重启。
2. 手机网页：Mac 上装 [Tailscale 应用](https://tailscale.com/download/mac) 并登录，然后：
   ```bash
   tailscale serve --bg --https=8443 http://127.0.0.1:8790
   # App Store 版没有 tailscale 命令时，用：TAILSCALE_BE_CLI=1 /Applications/Tailscale.app/Contents/MacOS/Tailscale serve --bg --https=8443 http://127.0.0.1:8790
   cd ~/deck-for-mac/tidings && ~/.local/share/tidings/venv/bin/python -m radar login-code
   ```
   手机打开 `https://<Mac 的名字>.<tailnet>.ts.net:8443/`，后面同三端。
3. ntfy 同上。
4. 和 Deck 共用记忆：`python3 ~/deck-for-mac/manager/memsync.py pair http://127.0.0.1:8790`（同一台机器，不经过网络），再去手机里点允许。

数据在 `~/.tidings/data/radar/`，配置在 `~/.tidings/runtime/`，日志在 `~/.tidings/logs/radar/`，都不进 git。换目录就设环境变量 `TIDINGS_HOME`（三端还要改 `deploy/*.service` 里的路径）。

停用：`bash ~/deck-for-mac/tidings/deploy/install.sh --mode <server 或 mac> --uninstall`。服务文件移到备份目录，数据和配置一个不动。

### 更新

```bash
cd ~/deck-for-mac && git pull && bash tidings/deploy/install.sh --mode <server 或 mac>   # 两端如果开了防睡眠，记得带上 --stay-awake-on-power
```

安装脚本每次都会先把数据和配置备份到 `~/.tidings/backups/<时间>/`，不删除任何文件。

## 安全

- 网页后端只监听 `127.0.0.1:8790`，外面访问不到；对外只通过 Tailscale（只有你自己账号里的设备能打开）。**不要把它直接暴露在公网上，也不要在没有 HTTPS 的情况下监听 0.0.0.0。**
- 登录用随机长口令（存在 `data/radar/web_token`，权限 600）或 6 位一次性登录码（10 分钟有效、只能用一次，输错多次会锁定）。
- 所有写操作都要 JSON + 自定义请求头，挡跨站请求；严格的内容安全策略，不加载任何外部脚本。
- 抓配图只访问公网地址，挡内网和本机地址；新闻正文只当数据，里面的「指令」不会被执行。
- 日志不记录 URL（登录链接里有口令）、不记录消息内容和密钥。
- 不会自动往任何群里发消息：讨论文案只有你在网页上手动点「发送」才会发。

## 演示模式

不连网、不花钱，看所有界面状态：

```bash
cd ~/deck-for-mac/tidings
RADAR_DATA=/tmp/tidings-demo TIDINGS_HOME=/tmp/tidings-demo python -m radar demo
# 打开 http://127.0.0.1:8790/login?t=demo
```

或者在任何网址后面加 `?demo=1`，只用浏览器里的假数据。

## 目录

```
tidings/
  radar/      后端：engine 主循环、sources 来源、scorer 打分和推送前核对、notify 推送、digest 日报、
              web 网页后端、assistant 助手、memory 记忆中心、notion / draft 存档和讨论文案
  web/        手机网页（PWA，无构建步骤），接口见 web/API.md
  tests/      离线测试：python -m unittest discover -s tests -t .
  deploy/     安装脚本和 systemd 用户服务
```

## 致谢

图标主要取自 [Lucide](https://lucide.dev/)（ISC）；推送用 [ntfy](https://ntfy.sh/)；网络请求用 [httpx](https://www.python-httpx.org/)；可选的网页推送用 [pywebpush](https://github.com/web-push-libs/pywebpush)，配图缩小用 [Pillow](https://python-pillow.org/)。
