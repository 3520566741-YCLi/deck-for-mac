<div align="center">

<img src="../docs/images/tidings/icon.png" width="112" alt="Tidings icon">

<h1>Tidings</h1>

<p><b>The phone member of the Deck family: watches stock and crypto news around the clock, and only pings you when it matters</b><br>Runs on your own always-on Linux box; on your phone it is a web app you can add to the Home Screen.</p>

<p><a href="README.md">中文</a> · <b>English</b> · <a href="../README.en.md">Back to Deck</a></p>

</div>

> [!NOTE]
> Tidings is an alert tool, not investment advice. Much of what comes from social media and Telegram channels is rumour. Tidings marks it as such but cannot tell you what is true.

## What it does

| | Feature | In one line |
|---|---|---|
| ⚡ | **Live feed** | Pulls from Wallstreetcn, Sina 7x24, Google News, CoinDesk, The Block, Cointelegraph, official company press releases and public Telegram channels. The same story from several outlets counts once; DeepSeek scores each item from 1 to 5. |
| 🔔 | **Only what matters** | A second check before any push: rehashed old news and routine filings are dropped; a rumour confirmed by an official or mainstream source loses its "rumour" tag. A push is three lines: headline, key number, source. Delivered with [ntfy](https://ntfy.sh/), with optional Web Push. |
| ☀️ | **Today** | Fixed times: "Three things today" at 07:30, a midday brief at 12:30 and an evening brief at 21:00 (Beijing time by default). One model call per edition, and it may only cite items that were actually fetched. Tap once to listen, even with the screen locked (when your Mac is on, the audio is made in Vesper's voice). Quiet hours 22:30–07:00; only big news on your watchlist still comes through. |
| 👆 | **Act on each item** | Four buttons on every item: Save / Ask Vesper / Save to Notion / Less like this. "Less like this" really lowers the score and pushes for that kind of item, and you can undo it in Settings. |
| 🔖 | **Saved** | Unsaved items shrink to title and source link the next day and are deleted after 30 days. Saved items keep full text and images forever; send the ones you want to archive to Notion in one tap. |
| 💬 | **Vesper** | The same assistant as in Deck on your Mac, with one shared long-term memory. It can add to your watchlist, change settings, search the feed and draft discussion posts. |
| ⚙️ | **Settings** | Watchlist, push threshold, brief times, ntfy, Web Push, Notion, Telegram group and synced devices, all from your phone. |

Screenshots will be added before release. The interface is Chinese only for now; an English interface is not done yet.

## How it works with Deck

```
 Mac (Deck)  ⇄  Linux box (Tidings backend, 24/7)  ⇄  Phone (Tidings web app)
   Memory sync: manager/memsync.py on the Mac swaps Vesper's memories with the box every 5 minutes
```

- **The phone is for reading and deciding**: the Today tab, the feed, saved items and Ask Vesper all live on your phone.
- **The box is always on**: fetching, scoring, pushes, briefs, "less like this" rules and saved items all live there, so they keep working when your Mac is off.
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

## Requirements

- An always-on Linux machine: a small home server, NAS, Raspberry Pi 4/5 or a cloud server, with Python 3.10+. 1 GB of RAM is plenty.
- [Tailscale](https://tailscale.com/) (recommended): your phone reaches the box at home securely, and `tailscale serve` adds HTTPS, which Web Push and "Add to Home Screen" need. Your own HTTPS reverse proxy works too.
- A DeepSeek API key (optional: without it Tidings still runs on keyword rules, but there are no briefs and no chat).
- The [ntfy](https://ntfy.sh/) app on your phone for pushes (free; the topic name acts as the password).
- Optional: a Notion internal integration (archive) and a Telegram bot (to post discussion drafts to a group by hand).

## Install

The easy way: hand the repository to your AI coding assistant and say:

> Please read ~/deck-for-mac/tidings/README.en.md and set up Tidings on this Linux machine. Check the environment first, ask me whether I want DeepSeek, ntfy and Notion, then go step by step. Let me type any API keys myself; don't ask me to send them to you.

By hand:

```bash
git clone https://github.com/3520566741-YCLi/deck-for-mac.git ~/deck-for-mac
bash ~/deck-for-mac/tidings/deploy/install.sh     # backup → own Python env → offline tests → systemd user services (dry run by default, no pushes)
```

1. Put your DeepSeek key after `DEEPSEEK_API_KEY=` in `~/.tidings/runtime/deepseek/.env` (mode 600, never committed).
2. Once the dry run looks right, delete `RADAR_DRY_RUN=1` from `~/.tidings/runtime/radar/.env` and run `systemctl --user restart tidings`.
3. Phone web app:
   ```bash
   tailscale serve --bg --https=8443 http://127.0.0.1:8790
   cd ~/deck-for-mac/tidings && ~/.local/share/tidings/venv/bin/python -m radar login-code   # 6-digit one-time code, valid 10 minutes
   ```
   Open `https://<machine>.<tailnet>.ts.net:8443/` on your phone and enter the code. On iPhone: Safari → Share → Add to Home Screen. Turn on Web Push after opening it from the Home Screen icon.
4. ntfy: `python -m radar ntfy-topic` shows the topic name. In the ntfy app tap "+" and paste it.
5. Share memory with Deck on your Mac: run `python3 ~/deck-for-mac/manager/memsync.py pair https://<machine>.<tailnet>.ts.net:8443` on the Mac, then tap Allow under Settings → "Vesper 的记忆" on your phone.

Data lives in `~/.tidings/data/radar/`, config in `~/.tidings/runtime/`, logs in `~/.tidings/logs/radar/`; none of it goes into git. To use another folder, set `TIDINGS_HOME` and change the paths in `deploy/*.service`.

### Update

```bash
cd ~/deck-for-mac && git pull && bash tidings/deploy/install.sh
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
