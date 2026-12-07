<div align="center">

<img src="../docs/images/tidings/icon.png" width="112" alt="Tidings icon">

<h1>Tidings</h1>

<p><b>The phone member of the Deck family: watches stock and crypto news around the clock, and only pings you when it matters</b><br>By default it lives right on the Mac that runs Deck, or on a machine that stays on; on your phone it is a web app you can add to the Home Screen.</p>

<p><a href="README.md">中文</a> · <b>English</b> · <a href="../README.en.md">Back to Deck</a></p>

</div>

> [!NOTE]
> Tidings is an alert tool, not investment advice. Much of what comes from social media and Telegram channels is rumour. Tidings marks it as such but cannot tell you what is true.

## What it does

| | Feature | In one line |
|---|---|---|
| ⚡ | **Live feed** | Pulls from Wallstreetcn, Sina 7x24, Google News, CoinDesk, The Block, Cointelegraph, official company press releases and public Telegram channels. The same story from several outlets counts once; DeepSeek scores each item from 1 to 5. |
| 🔔 | **Only what matters** | A second check before any push: rehashed old news and routine filings are dropped; a rumour confirmed by an official or mainstream source loses its "rumour" tag. A push is three lines: headline, key number, source. Web push to your iPhone by default; [ntfy](https://ntfy.sh/) on Android. |
| ☀️ | **Today** | Fixed times: "Three things today" at 07:30, a midday brief at 12:30 and an evening brief at 21:00 (Beijing time by default). One model call per edition, and it may only cite items that were actually fetched. Tap once to listen, even with the screen locked (when your Mac is on, the audio is made in Vesper's voice). Quiet hours 22:30–07:00; only big news on your watchlist still comes through. |
| 👆 | **Act on each item** | Four buttons on every item: Save / Ask Vesper / Save to Notion / Less like this. "Less like this" really lowers the score and pushes for that kind of item, and you can undo it in Settings. |
| 🔖 | **Saved** | Unsaved items shrink to title and source link the next day and are deleted after 30 days. Saved items keep full text and images forever; send the ones you want to archive to Notion in one tap. |
| 💬 | **Vesper** | The same assistant as in Deck on your Mac, with one shared long-term memory. It can add to your watchlist, change settings, search the feed and draft discussion posts. |
| ⚙️ | **Settings** | Watchlist, push threshold, brief times, ntfy, Web Push, Notion, Telegram group and synced devices, all from your phone. |

<p align="center">
<img src="../docs/images/tidings/digest.png" width="19%" alt="Today">
<img src="../docs/images/tidings/feed.png" width="19%" alt="Feed">
<img src="../docs/images/tidings/vault.png" width="19%" alt="Saved">
<img src="../docs/images/tidings/chat.png" width="19%" alt="Vesper">
<img src="../docs/images/tidings/settings.png" width="19%" alt="Settings">
</p>

<p align="center"><sub>Today · Feed · Saved · Assistant · Settings (demo data). The interface is Chinese only for now; an English interface is not done yet.</sub></p>

## How it works with Deck

```
 On the Mac (default): Mac (Deck + Tidings backend)  ⇄  Phone (Tidings web app)
 Always-on machine:    Mac (Deck)  ⇄  always-on machine (Tidings backend)  ⇄  Phone (Tidings web app)
   Memory sync: manager/memsync.py on the Mac swaps Vesper's memories with the Tidings backend every 5 minutes
```

- **The phone is for reading and deciding**: the Today tab, the feed, saved items and Ask Vesper all live on your phone.
- **The Tidings backend does the 24/7 work**: fetching, scoring, pushes, briefs, "less like this" rules and saved items all live there. On the Mac it pauses while the Mac sleeps; on an always-on machine it keeps working when your Mac is off.
- **The Mac does Mac things**: while your Mac is on, Deck does three small jobs every 5 minutes. It pulls your phone's saved items into Deck's news page. It pushes only two kinds of Mac events to your phone: an agent finished, or the disk is almost full (< 10%). And it renders the brief's audio in Vesper's voice on the Mac. When the Mac is off, the phone reads the brief aloud instead (this stops when the screen locks, and the app says so); nothing else changes. Cleanup and disk tools stay on the Mac.
- **Shared memory**: tell Vesper something on your phone and Vesper on your Mac knows it too, and the other way round. To pair, the Mac sends only the hash of a random token, and nothing happens until you tap "Allow" on your phone.
- **One repository, one version number**: Tidings ships together with Deck, and every change is in [CHANGELOG.md](../CHANGELOG.md).

## Built to be cheap

The only paid service is [DeepSeek](https://platform.deepseek.com/), billed per token, so every call is kept lean without dropping features:

- **Local filtering first**: different reports of the same story are merged by fingerprint as they arrive and scored once. The backlog at startup and items published more than 3 hours ago are scored by local keyword rules only. That costs nothing and never pushes.
- **Batch, then ask**: up to 20 items are scored in one call. The system prompt is fixed and always comes first, so it hits DeepSeek's context cache (cached input costs about one fiftieth of the normal price).
- **Check only before a push**: only the few items that might be pushed get the second check.
- **One call per brief**: "three things today" and the audio script come from the same single call, and the default times fall in DeepSeek's half-price hours.
- **Skip the model when you can**: "less like this" uses a local topic table, audio is rendered on the Mac, and Mac event pushes are rule-based, so none of these call the model. Ask Vesper calls it once, only when you tap.
- **Thinking off**: scoring, checks and briefs use non-thinking mode, which is faster and cheaper.
- **Caps and fallbacks**: scoring has a daily batch cap (400 by default). When it is reached, or the account is out of credit or rate-limited, Tidings switches to local rules, and big news on your watchlist still gets pushed.
- **Every call is logged**: usage is recorded per purpose (scoring / check / brief / chat / drafts), and Settings shows today's tokens and estimated cost.

| Step | Calls per day, roughly |
|---|---|
| Scoring (batched, after local filtering) | depends on volume; 1 per batch, at most 400 batches |
| Check before a push | a handful |
| Briefs (incl. three things today and audio script) | 3 |
| Ask Vesper | once per tap |
| Less like this, audio, Mac event pushes | 0 |

The default model is `deepseek-flash` (the old name deepseek-chat has been retired).

Deck follows the same idea: its news page filters on the Mac before the model sees anything (blocked words, cross-source de-duplication, no repeats across editions), and every call is logged by source.

## Start with the devices you have

Tidings needs one machine that keeps reading the news for you and sends pushes on time. iPhone does not let web apps run in the background, so a phone on its own cannot do it; the phone only receives pushes and shows the news. Pick your row below: each case has one recommended path. **The default is to install on your Mac**, with no extra hardware; if you get an always-on machine later, you can move everything over in one go (see "Moving").

| What you have | How to install | Where pushes go | Good to know |
|---|---|---|---|
| A Mac + an iPhone (**most people**) | **Install on the Mac**: `install.sh --mode mac` | iPhone notifications (web push, no extra app) | No pushes while the Mac sleeps; when it wakes, the big stories you missed arrive as one combined push |
| Only a Mac, no iPhone | Install on the Mac, skip the phone steps | macOS notifications; read in Deck's News and Today tabs | No pushes while the Mac sleeps |
| A Mac + an Android phone | Install on the Mac | The [ntfy](https://ntfy.sh/) app on Android | One extra app (ntfy) |
| Mac + iPhone + an always-on machine (small home server, NAS, Raspberry Pi) | **Install on the always-on machine**: `install.sh --mode server`; the Mac only runs Deck | iPhone notifications | On time around the clock, even with the Mac off |
| No Mac, just a phone + a NAS or cloud server | Install on that machine (same as always-on) | iPhone web push / Android ntfy | No spoken brief in Vesper's voice; the phone reads it aloud |
| Only a phone, no computer at all | Rent the cheapest cloud server, then install as always-on | Same as above | Costs a little for the server |

Both setups run the same code with the same features. The only difference is what happens while the Mac sleeps:

| | **On the Mac** | **Always-on machine** |
|---|---|---|
| 24/7 news and pushes | ⚠️ Pauses while the Mac sleeps, resumes on wake | ✅ Always |
| 07:30 / 12:30 / 21:00 briefs | ⚠️ Made when the Mac wakes; skipped if more than 2 hours late | ✅ On time |
| Open it on your phone when away | ⚠️ Only while the Mac is awake | ✅ Any time |
| Shared memory, saved items, audio with Deck | ✅ Same machine, stays local | ✅ Synced over Tailscale |

### What happens when the Mac sleeps

- Tidings pauses with the Mac and never wakes it. After wake it carries on fetching: big stories from the last 3 hours arrive as **one** combined push instead of a burst; anything older is scored by local rules only, never pushed, and costs no DeepSeek credit.
- To keep it running while plugged in, add `--stay-awake-on-power`: on AC power the Mac won't sleep on its own (the display still turns off); on battery it sleeps as usual. Closing the lid still sleeps the Mac unless an external display is attached. To undo, run the installer again without the flag.
- For an on-time morning brief you can wake the Mac at 07:25 every day (System Settings → Battery → Options, or `sudo pmset repeat wake MTWRFSU 07:25:00`). That's your call; the installer never changes power settings.

### Plays nice with Deck and other apps

- Tidings uses one port, `127.0.0.1:8790` (Deck uses 8777 / 8778). If another program already holds it, the installer stops and tells you instead of fighting over it.
- On the Mac it runs as a launchd background job (`ProcessType=Background`, `Nice=10`, low-priority disk I/O), so it yields when the system is busy. It never touches the microphone, audio or hotkeys.
- On an always-on Linux machine, systemd caps its CPU and memory (see `deploy/*.service`).

## Requirements

- **On the Mac**: the Mac that runs Deck (macOS 13 or later). **Always-on machine**: a Linux box that stays on (small home server, NAS, Raspberry Pi 4/5 or a cloud server; 1 GB of RAM is enough). Both need Python 3.10+; the python3 that ships with macOS is too old, so install a newer one with `brew install python@3.12`.
- [Tailscale](https://tailscale.com/) (needed for the phone): your phone reaches Tidings securely, and `tailscale serve` adds HTTPS, which QR sign-in, web push and "Add to Home Screen" all need. Install the Tailscale app on the computer and on the phone with the same account. Your own HTTPS reverse proxy works too.
- A DeepSeek API key (optional: without one Tidings still runs, scoring with keyword rules only, with no briefs or chat).
- Optional: the [ntfy](https://ntfy.sh/) app (recommended on Android), a Notion internal integration (archive), a Telegram bot (to post discussion drafts by hand).

## Install

Easiest: hand the repository to your AI coding assistant and say:

> Please read ~/deck-for-mac/tidings/README.en.md and set up Tidings for me. Start by asking which devices I have (see "Start with the devices you have"), check the environment, ask whether I want DeepSeek and Notion, then go step by step. Let me paste API keys myself; don't send them to you.

### Step 1 (on the Mac): install next to Deck

With Deck already in `~/deck-for-mac`:

```bash
bash ~/deck-for-mac/tidings/deploy/install.sh --mode mac                         # runs only while the Mac is awake
bash ~/deck-for-mac/tidings/deploy/install.sh --mode mac --stay-awake-on-power   # on AC power, don't let the Mac sleep on its own
```

Prefer not to type commands? Open Deck Settings → Tidings and tap Install; every later step (phone access, DeepSeek, start pushing, shared memory, QR sign-in) is a button there too.

The script backs up, creates its own Python environment, runs the offline tests and installs background services. It starts in **dry-run** mode (logs only, no pushes).

1. Put your DeepSeek key after `DEEPSEEK_API_KEY=` in `~/.tidings/runtime/deepseek/.env` (mode 600, never in git).
2. When the dry run looks right, delete `RADAR_DRY_RUN=1` from `~/.tidings/runtime/radar/.env` and run `launchctl kickstart -k gui/$(id -u)/com.deckfamily.tidings`.
3. Share memory with Deck: `python3 ~/deck-for-mac/manager/memsync.py pair http://127.0.0.1:8790` (same machine, never leaves it), then tap Allow under Settings → "Vesper 的记忆" in Tidings.
4. For the phone: install the [Tailscale app](https://tailscale.com/download/mac) on the Mac, sign in, then run
   ```bash
   tailscale serve --bg --https=8443 http://127.0.0.1:8790
   # App Store version without a tailscale command: TAILSCALE_BE_CLI=1 /Applications/Tailscale.app/Contents/MacOS/Tailscale serve --bg --https=8443 http://127.0.0.1:8790
   ```
   and continue with Step 2. If you only use the Mac, you're done.

### Step 1 (always-on machine)

On that machine:

```bash
git clone https://github.com/3520566741-YCLi/deck-for-mac.git ~/deck-for-mac
bash ~/deck-for-mac/tidings/deploy/install.sh --mode server
tailscale serve --bg --https=8443 http://127.0.0.1:8790
```

1. DeepSeek key and dry run as above; restart with `systemctl --user restart tidings` after changing config.
2. Share memory with Deck (on the Mac that runs Deck): `python3 ~/deck-for-mac/manager/memsync.py pair https://<machine>.<tailnet>.ts.net:8443`, then tap Allow on your phone.

### Step 2: three steps on the phone (same for every setup)

Install Tailscale on the phone and sign in with the same (free) account as the computer. Then, on the machine running Tidings:

```bash
cd ~/deck-for-mac/tidings && ~/.local/share/tidings/venv/bin/python -m radar login-qr
```

1. Point the iPhone camera at the QR code in the terminal. Safari opens already signed in (the code is valid for 10 minutes and works once). If scanning doesn't work, `python -m radar login-code` gives a 6-digit code to type in. If Tidings is on your Mac, you can also open Deck Settings → Tidings and tap Show QR code.
2. Tap Share → Add to Home Screen in Safari.
3. Open Tidings from the Home Screen icon and tap "Turn on notifications" → Allow. A test push arrives right away, so you know it works.

Tailscale is what lets you open Tidings away from home. Pushes arrive even when the phone can't reach the computer; you only need the connection to open the details.

### Pushes

- Web push is the default: no extra app on iPhone, and the content is encrypted so only your phone can read it.
- ntfy is optional: recommended on Android, and iPhone users can turn it on in Settings → Push. Run `python -m radar ntfy-topic` for the topic name and paste it into the ntfy app with "+". On the public ntfy.sh server the topic name acts as the password, so keep it private.
- Briefs arrive at three fixed times (07:30 / 12:30 / 21:00); the rest of the day only big stories are pushed, with quiet hours 22:30–07:00.

### Moving from the Mac to an always-on machine

When you get a machine that stays on, take your saved items, watchlist, "less like this" rules, settings and memory with you:

```bash
# On the Mac: stop it, then export
bash ~/deck-for-mac/tidings/deploy/install.sh --mode mac --uninstall
cd ~/deck-for-mac/tidings && ~/.local/share/tidings/venv/bin/python -m radar export ~/tidings-backup.tar.gz

# Copy the file over. On the new machine: install (Step 1, always-on), stop, import, start
systemctl --user stop tidings tidings-web
cd ~/deck-for-mac/tidings && ~/.local/share/tidings/venv/bin/python -m radar import ~/tidings-backup.tar.gz
systemctl --user start tidings tidings-web
```

Import first backs up whatever is on the new machine to `~/.tidings/backups/` and deletes nothing. Sign-in tokens and web push don't move (the address changes): scan the code again on your phone, turn notifications on again, and run `memsync.py pair` once more on the Mac with the new address. The export file contains your saved items and chats, so keep it private.

### Where files live

Data lives in `~/.tidings/data/radar/`, config in `~/.tidings/runtime/`, logs in `~/.tidings/logs/radar/`; none of it goes into git. To use another folder, set `TIDINGS_HOME` (on an always-on machine, also change the paths in `deploy/*.service`).

To stop it: `bash ~/deck-for-mac/tidings/deploy/install.sh --mode <mac or server> --uninstall`. Service files move to the backup folder; data and config stay untouched.

### Update

```bash
cd ~/deck-for-mac && git pull && bash tidings/deploy/install.sh --mode <server or mac>   # on the Mac, add --stay-awake-on-power again if you used it
```

The installer always backs up data and config to `~/.tidings/backups/<time>/` first and never deletes files.

## Security

- The web backend listens only on `127.0.0.1:8790` and is unreachable from outside; it is exposed only through Tailscale, so only devices on your own account can open it. **Do not put it on the public internet, and do not listen on 0.0.0.0 without HTTPS.**
- Sign-in uses a long random token (stored in `data/radar/web_token`, mode 600) or a 6-digit one-time code (valid 10 minutes, single use, locked after repeated wrong guesses).
- Every write needs JSON plus a custom header, which blocks cross-site requests. A strict Content Security Policy means no external scripts are loaded.
- Image fetching only reaches public addresses, never your LAN or localhost. News text is treated as data; "instructions" inside it are never followed.
- Logs never contain URLs (sign-in links carry the token), message text or keys.
- Nothing is ever posted to a group automatically: a discussion draft is sent only when you tap Send in the web app.

## Demo mode

See every screen state with no network and no cost:

```bash
cd ~/deck-for-mac/tidings
RADAR_DATA=/tmp/tidings-demo TIDINGS_HOME=/tmp/tidings-demo python -m radar demo
# open http://127.0.0.1:8790/login?t=demo
```

Or add `?demo=1` to any URL to use fake data in the browser only.

## Layout

```
tidings/
  radar/      backend: engine main loop, sources, scorer (scoring + pre-push check), notify, digest (briefs),
              web backend, assistant, memory hub, notion / draft (archive and discussion posts)
  web/        phone web app (PWA, no build step); API in web/API.md
  tests/      offline tests: python -m unittest discover -s tests -t .
  deploy/     installer and systemd user services
```

## Thanks

Most icons come from [Lucide](https://lucide.dev/) (ISC). Pushes use [ntfy](https://ntfy.sh/); HTTP uses [httpx](https://www.python-httpx.org/); optional Web Push uses [pywebpush](https://github.com/web-push-libs/pywebpush) and image resizing uses [Pillow](https://python-pillow.org/).
