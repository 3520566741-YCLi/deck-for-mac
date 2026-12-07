<div align="center">

<img src="docs/images/icon.png" width="128" alt="Deck icon">

<h1>Deck</h1>

<p><b>A free, open-source butler for your MacBook, now on Windows too, with Tidings for your phone</b><br>An always-on dashboard plus a local-first voice assistant. Put it on an external screen or an old iPad, or let it drop down from the notch; when you are out, Tidings keeps an eye on market news.</p>

<p><a href="README.md">中文</a> · <b>English</b></p>

[![Release](https://img.shields.io/github/v/release/3520566741-YCLi/deck-for-mac?style=flat-square&color=2f6fe0)](https://github.com/3520566741-YCLi/deck-for-mac/releases/latest)
[![License](https://img.shields.io/github/license/3520566741-YCLi/deck-for-mac?style=flat-square)](LICENSE)
![Platform](https://img.shields.io/badge/macOS-14%2B%20%C2%B7%20Apple%20silicon-111?style=flat-square&logo=apple)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078d4?style=flat-square)](docs/windows.en.md)
![Local first](https://img.shields.io/badge/local--first-only%20the%20LLM%20is%20cloud-139a63?style=flat-square)
[![Setup](https://img.shields.io/badge/setup-by%20your%20AI-7259e0?style=flat-square)](AI_SETUP.en.md)
[![Stars](https://img.shields.io/github/stars/3520566741-YCLi/deck-for-mac?style=flat-square&color=c27a0c)](https://github.com/3520566741-YCLi/deck-for-mac/stargazers)

<a href="#gallery"><img src="docs/images/en/banner.jpg" width="900" alt="Deck: dashboard and notch mode"></a>

<a href="https://github.com/3520566741-YCLi/deck-for-mac/releases/latest"><img src="https://img.shields.io/github/v/release/3520566741-YCLi/deck-for-mac?style=for-the-badge&label=Download&logo=apple&logoColor=white&color=2f6fe0" alt="Download the latest release" height="40"></a>
&nbsp;
<a href="docs/windows.en.md"><img src="https://img.shields.io/badge/Windows-installer-0078d4?style=for-the-badge" alt="Windows installer" height="40"></a>
&nbsp;
<a href="CHANGELOG.md"><img src="https://img.shields.io/github/release-date/3520566741-YCLi/deck-for-mac?style=for-the-badge&label=Updated&color=7259e0" alt="Last updated" height="40"></a>

<p><a href="#the-deck-family">Deck family</a> · <a href="#what-it-does">Features</a> · <a href="#three-ways-to-show-it">Display modes</a> · <a href="#windows">Windows</a> · <a href="#gallery">Gallery</a> · <a href="#download-and-install">Download &amp; install</a> · <a href="#whats-new">What's new</a> · <a href="#faq">FAQ</a> · <a href="#contributing">Contributing</a> · <a href="#-release-history">Releases</a></p>

</div>

> [!NOTE]
> Deck is not a one-click installer. It is a Python service, a web page, small Swift apps and local voice models, so **the recommended way is to hand this repo to your own AI coding assistant and have it follow [AI_SETUP.en.md](AI_SETUP.en.md)**. It will ask what you want first.
> **The Windows version has an installer**: just double-click it. See [docs/windows.en.md](docs/windows.en.md).

## The Deck family

<table>
<tr>
<td width="33%" align="center"><img src="docs/images/icon.png" width="72" alt="Deck"><br><b>Deck (Mac)</b><br><sub>Dashboard + voice assistant Vesper<br>External screen, old iPad or the notch</sub></td>
<td width="33%" align="center"><img src="docs/images/icon.png" width="72" alt="Deck for Windows"><br><b>Deck (Windows)</b><br><sub>Same page and backend, with an installer<br><a href="docs/windows.en.md">Windows guide</a></sub></td>
<td width="33%" align="center"><img src="docs/images/tidings/icon.png" width="72" alt="Tidings"><br><b>Tidings (phone)</b><br><sub>Stock and crypto news 24/7, pushes only what matters<br><a href="tidings/README.en.md">Tidings guide</a></sub></td>
</tr>
</table>

**One assistant, one memory**: tell Vesper something on your phone and Vesper on your Mac knows it too. By default Tidings lives on the same Mac as Deck, with no extra hardware; if you have a machine that stays on (small home server, NAS, Raspberry Pi, cloud server), put it there and pushes keep coming when your Mac is off. All three live in this one repository, ship together and share one release history.

**Cheap by design**: apart from the LLM, everything that can run locally does (de-duplication, filtering, rule scoring, simple commands). LLM calls are batched, scheduled into half-price hours and logged by source. See [how Tidings keeps costs down](tidings/README.en.md#built-to-be-cheap).

## What it does

> The screenshots show Deck's English mode (Settings → Appearance → Language: System / 中文 / English), available since v0.3.0. News headlines, chats and app names in the screenshots are demo content.

| | Feature | In one line |
|---|---|---|
| 🖥️ | **Dashboard** | A local web page shown on an external screen or an old iPad, or dropped down from the MacBook notch (⌥Space). Neumorphic skin, automatic day / night, cards you can drag and resize. |
| 📊 | **Live status** | CPU, memory, GPU, disk, network, top processes; Claude Code / Codex quota left; DeepSeek balance; GitHub repos. Each card answers one question. |
| 💽 | **Disk watch** | Tap the disk ring: what is growing, what was added recently, who is writing to the disk. |
| 🎙️ | **Voice assistant** | Wake it by name. Speech recognition and synthesis run on your Mac; only the "brain" is a cloud LLM. A voiceprint makes sure only you can wake or interrupt it. It reads cards and the daily brief, checks quotes, manages processes and apps, changes Deck settings, searches the web and can click things for you. |
| 🗞️ | **News page** | A personal tech paper three times a day: frontier tech, trending open source, AI labs, art × code, and news on your watchlist (Longbridge Securities as the example broker). Capped at about ¥1 a day. |
| 💡 | **Inspiration library** | Bookmark web pages worth learning from (not code repos). Every day the LLM finds one new candidate for you to keep or drop. Just two buttons, Save and Delete, and deleted items can be restored. |
| 📱 | **Tidings (phone)** | Stock and crypto news watched around the clock, scored by the LLM, and only the important ones pushed to your phone with ntfy; three briefs a day; shares memory with the assistant on your Mac. See [tidings/](tidings/README.en.md). |
| 🧹 | **Toolbox + daily cleanup** | Uninstall apps with leftovers, clear caches, find large and duplicate files, update apps. **Everything goes to the Trash, nothing is deleted outright**, and one tap puts it back. The **Tools** tab adds **keyboard cleaning**: lock the keyboard (optionally black out the screen) while you wipe it, with several ways to unlock and no way to get stuck. |

## Three ways to show it

One web page, one set of features, wherever you like: **Settings → Display**, or menu bar Deck icon → Display, then pick **Auto / External screen / Notch**; ⌥Space at any time.

| External screen / old iPad | Dropped down from the notch |
|:---:|:---:|
| <img src="docs/images/en/home-day.png" alt="External screen"> | <img src="docs/images/en/notch-l.png" alt="Notch mode"> |
| Fills a second screen when one is plugged in | Hover the notch to open, move away to close |

**Notch mode** comes in large, medium and small, laid out in a row (swipe left / right) or a column (scroll), and you can talk to the assistant right inside it.

| Medium | Small |
|:---:|:---:|
| <img src="docs/images/en/notch-m.png" alt="Notch mode, medium"> | <img src="docs/images/en/notch-s.png" alt="Notch mode, small"> |

## Windows

The same web UI and backend as on the Mac, neumorphic skin only, **with an installer**: download `Deck-Setup-<version>.exe` under Assets on the [latest release](https://github.com/3520566741-YCLi/deck-for-mac/releases/latest) and run it; no admin rights needed. Notch mode becomes the **top panel** on Windows: touch the middle of the top edge of the screen and it slides down. Voice, letting the assistant use the PC, the toolbox and daily cleanup (Recycle Bin only) are all there. See [docs/windows.en.md](docs/windows.en.md).

<img src="docs/images/windows/win-home-day-en.png" width="860" alt="Deck for Windows home">

| Top panel | Toolbox |
|:---:|:---:|
| <img src="docs/images/windows/win-panel-en.png" alt="Windows top panel"> | <img src="docs/images/windows/win-toolbox-en.png" alt="Windows toolbox"> |
| Touch the middle of the top edge to open; never pops over full-screen games | Uninstall with leftovers, junk cleanup, large files, winget updates; Recycle Bin only |

## Gallery

#### Dark at night, automatically
<img src="docs/images/en/home-night.png" width="860" alt="Dashboard at night">

#### Swipe, scroll and chat in the notch
| Row · swipe | Column · scroll |
|:---:|:---:|
| <img src="docs/images/en/notch-row.png" alt="Row layout"> | <img src="docs/images/en/notch-col.png" alt="Column layout"> |

<img src="docs/images/en/notch-vesper.png" width="860" alt="Chatting with the assistant in the notch">

#### Voice assistant: call its name
<img src="docs/images/en/assistant.png" width="860" alt="Talking to the assistant">

#### "Read today's brief": the assistant reads it in its own voice, sentence by sentence
<img src="docs/images/en/vesper-brief.png" width="860" alt="The assistant playing the daily brief">

#### Disk: what grows, what's new, who writes
<img src="docs/images/en/disk.png" width="860" alt="Disk panel">

#### Toolbox and daily cleanup: Trash only, one tap to undo
| Toolbox | Daily cleanup |
|:---:|:---:|
| <img src="docs/images/en/toolbox.png" alt="Toolbox"> | <img src="docs/images/en/cleanup.png" alt="Daily cleanup"> |

#### Tools: lock the keyboard while you wipe it
| Keyboard cleaning | Display mode in Settings |
|:---:|:---:|
| <img src="docs/images/en/toolbox-tools.png" alt="Toolbox · Tools · keyboard cleaning"> | <img src="docs/images/en/settings-display.png" alt="Settings · display mode"> |
| Duration, black screen, trackpad too; unlock by holding the on-screen button 1 s, both ⌘ keys 2 s, the timer, or telling the assistant | Auto / External screen / Notch, same setting as the menu bar |

#### Assistant: your own name, your own voiceprint
| Rename | Voiceprint |
|:---:|:---:|
| <img src="docs/images/en/settings-assistant.png" alt="Settings · Assistant · Name"> | <img src="docs/images/en/settings-voiceprint.png" alt="Settings · Assistant · Voiceprint"> |
| English or Chinese names, with an optional pronunciation hint; "check" a name first, wake switches instantly | Step-by-step prompts that advance on their own; then test the wake rate and whether someone else can impersonate you |

#### Butler and GitHub: which app crashed, which repo went red
| Butler | GitHub |
|:---:|:---:|
| <img src="docs/images/en/butler.png" alt="Butler page"> | <img src="docs/images/en/github.png" alt="GitHub manager"> |

#### News: a personal tech paper three times a day
<img src="docs/images/en/news.png" width="860" alt="News page">

#### Settings: turn cards on and off, switch skins
<img src="docs/images/en/settings.png" width="860" alt="Settings">

> App names, repo names and conversations in the screenshots are demo content; the numbers come from a real running Mac.

## Download and install

**1. Download:** open the [latest release](https://github.com/3520566741-YCLi/deck-for-mac/releases/latest), click **Source code (zip)** under **Assets** at the bottom, unzip it, rename the folder to `deck-for-mac` and put it in your home folder (`~/deck-for-mac`). With git, updating later is easier:

```bash
git clone https://github.com/3520566741-YCLi/deck-for-mac.git ~/deck-for-mac
```

> Deck is a Python service, a web page, small Swift apps and local voice models, and every Mac needs a different subset, so there is no `.dmg`: the download is the full source.

**2. Hand it to your AI:** open your AI coding assistant (Claude Code, Codex, Cursor…), let it work on your Mac, and send it:

> Read ~/deck-for-mac/AI_SETUP.en.md (or `AI_SETUP.en.md` in https://github.com/3520566741-YCLi/deck-for-mac) and install Deck on my Mac step by step. Check my machine and ask me what I want first.

**3. Answer its questions** (which cards, which LLM, voice or not, the assistant's name). **Never paste an API key into the chat**; it will give you one command to store the key in the macOS Keychain yourself.

You can also follow [AI_SETUP.en.md](AI_SETUP.en.md) by hand; every step has its commands.

**Windows**: download `Deck-Setup-<version>.exe` from the release and run it; store your LLM key in Credential Manager with one `cmdkey` line. See [docs/windows.en.md](docs/windows.en.md).

### Updating

Click **Watch → Custom → Releases** at the top right of the repo to get notified of new versions. To update, tell your AI:

> Update Deck to the latest version following section 10 of ~/deck-for-mac/AI_SETUP.en.md.

Your settings (`config.json`, `apps.json`), chat history, memories and voiceprint are never overwritten.

## What's new

**v0.5.0** (Deck family)

- 📱 **Tidings joins the Deck family**: the 24/7 news app for your phone is now open source in [tidings/](tidings/README.en.md). It runs on the same Mac as Deck by default, or on a machine that stays on, and shares one memory with Vesper on your Mac.
- 💡 **Inspiration library**: a fourth tab for bookmarking web pages worth learning from, with one new candidate a day for you to decide on.
- 🗞️ **Local pre-filter for the news page**: before the paper is edited, your Mac drops ads, merges reports of the same story and skips what ran in the last edition, so the LLM costs less.
- 💰 **LLM usage logged by source**: every call records who spent it, and simple commands are handled locally.
- 💽 **NTFS read/write (experimental)**: under Toolbox → Tools you can enable writing to NTFS drives. Read-only by default; enabling writes asks for your password every time.

**v0.4.0** (2026-11-09, Mac only)

- 📊 **Agent progress**: how far Claude Code, Codex and DeepSeek Harness have got, right inside their cards. Agents report their own percent; tasks that started before you turned it on are read from their logs; tap to see every step.
- 🧠 **Automatic tidy-up**: the agent's own words are used as-is when they read fine, rewritten plainly when they don't, plus two or three sentences on how it's going.
- 🌙 Smoother notch opening; more accurate Claude / Codex limits; the voice helper no longer holds the mic after headphones disconnect.

**v0.3.0** (2026-11-08)

- 🪟 **Windows version**: neumorphic skin only, with an installer; installs into your user folder, no admin rights. Home, Butler, processes, disk, toolbox, daily cleanup, news and the assistant all work; every "delete" goes to the Recycle Bin.
- ⬆️ **Top panel**: the Windows take on notch mode. Touch the middle of the top edge to open it; it never pops over full-screen games or video.
- 🎙️ **Talk to it and let it use the PC on Windows too**: Ctrl+Alt+M toggles the mic, hold Ctrl+Alt+J to talk; PC control is off by default and Ctrl+Alt+Esc stops it at once.
- 🌐 **English mode**: Settings → Appearance → Language (System / 中文 / English), on both Mac and Windows.

See every version in the [release history](#-release-history) below, and the details in [CHANGELOG.md](CHANGELOG.md).

## Requirements

- A Mac with Apple silicon (M1 or later). Voice needs macOS 14+; the system Liquid Glass assistant panel needs macOS 26+ (older systems get a web-drawn panel).
- An LLM API key for the assistant. The default is [DeepSeek](https://platform.deepseek.com/); any OpenAI-compatible API with streaming and tool calls works.
- About 3 GB of disk for local voice models.
- Windows version: Windows 10 / 11 (64-bit); see [docs/windows.en.md](docs/windows.en.md).
- Every outside service is listed in [docs/services.en.md](docs/services.en.md), with what we found on 2026-11-07 and how to re-check it.

## Principles

- **Local first**: wake word, voiceprint, recognition, synthesis and data collection all run on your Mac. Recordings and voiceprints never leave it.
- **Localhost only**: every service listens on 127.0.0.1; writes need a random token and a same-origin request; DNS rebinding is blocked.
- **No idle spending**: the LLM is called only when you talk, click, or at times you set.
- **Ask before acting**: cleanup, killing processes and clicking all show a confirmation first.
- **Trash, never delete**: every removal is a move to the Trash and can be undone.

## Roadmap

- [x] Dashboard: live status, AI quota, DeepSeek balance, GitHub, my apps, toolbox, daily cleanup
- [x] Three display modes: external screen, notch (large / medium / small, row / column), auto
- [x] Disk panel, news page, Longbridge watchlist news
- [x] Voice assistant: local wake word, voiceprint, recognition and synthesis, barge-in
- [x] DeckHands: clicks via the Accessibility API, risky steps confirmed first
- [x] Keyboard cleaning: lock the keyboard while you wipe it, several ways to unlock
- [x] English UI
- [x] Windows version (neumorphic, installer, top panel, voice, PC control)
- [x] Inspiration library, local news pre-filter, usage logged by source
- [x] Tidings: news app for your phone, sharing the assistant's memory with your Mac
- [ ] Tidings English UI; assistant rename carried over to Tidings
- [ ] More LLM presets (PRs welcome)
- [ ] Code-signed Windows installer

## FAQ

<details><summary><b>Does it cost anything?</b></summary>

Deck is free. Only the assistant's "brain" calls a cloud LLM (DeepSeek by default, with your own key); the news page is capped at about ¥1 a day and adjustable. Without the assistant and news page it costs nothing.
</details>

<details><summary><b>Is my data uploaded?</b></summary>

Recordings, voiceprints, file contents and screenshots never leave your Mac. Only what you say, card summaries, memories and news headlines go to the LLM. See <a href="docs/services.en.md#privacy">docs/services.en.md</a>.
</details>

<details><summary><b>No notch, no iPad?</b></summary>

Use external-screen mode on any second screen, or just open <code>http://127.0.0.1:8777</code> in a browser.
</details>

<details><summary><b>Does it run on Windows?</b></summary>

Yes. Windows 10 / 11 has an installer; just double-click it. See <a href="docs/windows.en.md">docs/windows.en.md</a>. It has the neumorphic skin only, notch mode becomes the top panel, and voice has no echo cancellation (say "stop" to interrupt the assistant while it talks).
</details>

<details><summary><b>Intel Macs?</b></summary>

Apple silicon only for now (M1 and later): the native shell is built for arm64 and the local voice models use the Apple GPU.
</details>

<details><summary><b>Can I rename the assistant?</b></summary>

Yes, in Deck Settings → Assistant (English or Chinese names). You can "check" a name first to see how easy it is to wake; then re-record the voiceprint and run the wake tests in the same place. See <a href="AI_SETUP.en.md">AI_SETUP.en.md</a>.
</details>

<details><summary><b>Only Longbridge for stocks?</b></summary>

The code uses Longbridge Securities as the example (read-only watchlist scope). Other brokers may not offer a market-data API for individuals; check the three points in <a href="docs/services.en.md">docs/services.en.md</a> first.
</details>

<details><summary><b>Could it delete my files?</b></summary>

No. Every removal is a move to the Trash, Deck never empties the Trash, and daily cleanup has a one-tap undo.
</details>

## Layout

```
manager/            Butler service (Python stdlib, :8777) + dashboard page
  monitor/          Data collectors for each card
  assistant.py      Assistant: chat, tools, long-term memory
  newsroom/         News page (free sources → one DeepSeek editing pass)
  voice/            Voice: DeckVoice.app (Swift) + voice service (Python, sherpa-onnx)
  hands/            DeckHands.app: clicks through the Accessibility API
  winport/          Windows system layer (processes, disk, Recycle Bin, toolbox, PC control)
windows/            Windows shell (tray, top panel, voice helper), packaging and installer, CI tests
  inspo/            Inspiration library
  memsync.py        Shares the assistant's memory with Tidings
app/                Deck.app native shell (SwiftPM): fills an external screen / drops from the notch
tidings/            Tidings for your phone: backend (Mac or always-on machine) + phone web app + installer
scripts/            Claude status line bridge, UI self-check script
docs/               Service list, voice latency notes, screenshots
```

## Contributing

Issues and PRs are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Report security issues privately as described in [SECURITY.md](SECURITY.md).

## Docs

- [AI_SETUP.en.md](AI_SETUP.en.md): install and configuration guide for AI assistants
- [docs/windows.en.md](docs/windows.en.md): installing and using the Windows version
- [tidings/README.en.md](tidings/README.en.md): installing Tidings, how it keeps costs down, security
- [docs/services.en.md](docs/services.en.md): outside services, how to verify them, the Longbridge example
- [docs/voice-latency.en.md](docs/voice-latency.en.md): how the assistant starts speaking 2–3 s after you stop
- [CHANGELOG.md](CHANGELOG.md): release notes

## 📦 Release history

| Version | Date | What changed | Download |
|---|---|---|---|
| **v0.5.0** `latest` | 2026-12-07 | Deck family: Tidings for your phone, sharing the assistant's memory; inspiration library; local news pre-filter; usage logged by source; NTFS read/write (experimental) · [details](CHANGELOG.md#v050--2026-12-07) | [Download](https://github.com/3520566741-YCLi/deck-for-mac/releases/tag/v0.5.0) |
| v0.4.0 | 2026-11-09 | Agent progress (self-reported + session logs, tidied up by the assistant); smoother notch, accurate limits, voice helper releases the mic (Mac only) · [details](CHANGELOG.md#v040--2026-11-09) | [Download](https://github.com/3520566741-YCLi/deck-for-mac/releases/tag/v0.4.0) |
| v0.3.0 | 2026-11-08 | Windows version (installer, top panel, voice, PC control); English mode · [details](CHANGELOG.md#v030--2026-11-08) | [Download](https://github.com/3520566741-YCLi/deck-for-mac/releases/tag/v0.3.0) |
| v0.2.1 | 2026-11-08 | Stock prices in the daily brief are checked against live quotes; wrong sentences are removed · [details](CHANGELOG.md#v021--2026-11-08) | [Download](https://github.com/3520566741-YCLi/deck-for-mac/releases/tag/v0.2.1) |
| v0.2.0 | 2026-11-08 | The assistant reads the daily brief and operates all of Deck; button feedback and sound; keyboard cleaning; name the assistant and record your voiceprint; display mode in Settings · [details](CHANGELOG.md#v020--2026-11-08) | [Download](https://github.com/3520566741-YCLi/deck-for-mac/releases/tag/v0.2.0) |
| v0.1.1 | 2026-11-08 | Wakes up reliably; "let me check" searches right away; optional voice watchdog · [details](CHANGELOG.md#v011--2026-11-08) | [Download](https://github.com/3520566741-YCLi/deck-for-mac/releases/tag/v0.1.1) |
| v0.1.0 | 2026-11-07 | First public release: dashboard, voice assistant, news page, toolbox, notch mode · [details](CHANGELOG.md#v010--2026-11-07) | [Download](https://github.com/3520566741-YCLi/deck-for-mac/releases/tag/v0.1.0) |

Every version stays on [Releases](https://github.com/3520566741-YCLi/deck-for-mac/releases); each release page has the full source code of that version under **Assets**, plus the Windows installer from v0.3.0 on.

## Acknowledgements

Built on [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), [Qwen3-ASR / Qwen3-TTS](https://huggingface.co/Qwen), [mlx-audio](https://github.com/Blaizzy/mlx-audio), [3D-Speaker](https://github.com/modelscope/3D-Speaker), [Silero VAD](https://github.com/snakers4/silero-vad), [GridStack.js](https://github.com/gridstack/gridstack.js), [React Bits](https://github.com/DavidHDev/react-bits), [snd-lib](https://github.com/snd-lib/snd-lib) and [Kenney](https://kenney.nl/); the Windows version also uses [pywebview](https://github.com/r0x0r/pywebview), [psutil](https://github.com/giampaolo/psutil), [pystray](https://github.com/moses-palmer/pystray), [comtypes](https://github.com/enthought/comtypes), [python-sounddevice](https://github.com/spatialaudio/python-sounddevice), [PyInstaller](https://pyinstaller.org/) and [Inno Setup](https://jrsoftware.org/isinfo.php). Tidings uses [Lucide](https://lucide.dev/) icons, [ntfy](https://ntfy.sh/), [httpx](https://www.python-httpx.org/), [pywebpush](https://github.com/web-push-libs/pywebpush) and [Pillow](https://python-pillow.org/). Full list in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

[MIT](LICENSE) © Deck for Mac contributors. Third-party components keep their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

<div align="center"><sub>If Deck helps you, a ⭐ helps others find it.</sub></div>
