# Dictate

A free, fully local voice dictation tool for macOS. Tap a hotkey anywhere
on your Mac, speak, tap again — clean, formatted text appears wherever your
cursor is. No subscriptions, no cloud, no audio ever leaves your machine.

## Why

I was paying for Wispr Flow to get good voice dictation and didn't love
handing over a monthly subscription for something that's fundamentally just
speech-to-text plus a bit of cleanup. Once local Whisper models and small
local LLMs got fast enough to run comfortably on Apple Silicon, and once the
big AI apps started shipping their own built-in voice dictation, it was
clear this didn't need to be a paid, cloud-dependent product — it could just
run entirely on-device. So I built my own.

## Requirements

- **macOS on Apple Silicon.** Transcription runs on [MLX](https://github.com/ml-explore/mlx),
  Apple's on-device ML framework — this will not run on Intel Macs or Linux.
- [Ollama](https://ollama.com) installed and running, for the local cleanup pass.
- Python 3.13 (the setup below installs it for you with `uv`).

## What it does

1. Tap **Fn / Globe** (configurable) anywhere — a sound plays and the mic
   starts recording. No need to hold the key.
2. Tap it again — the recording is transcribed locally with Whisper, then passed
   through a local LLM that strips filler words and fixes punctuation
   without changing your meaning or tone.
3. The cleaned text is pasted at your cursor, in whatever app is focused.

If Ollama isn't running, or the cleanup output looks wrong, it just pastes
the raw transcript — you never lose what you said.

## Features

- **Per-app modes** — automatically switches style depending on the focused
  app: professional-but-warm for Mail/Gmail, casual for Slack/Discord/
  Messages, raw passthrough (no LLM at all) for code editors and terminals.
- **Custom vocabulary** — a configurable list of misheard → correct term
  replacements for names, acronyms, and jargon Whisper reliably gets wrong.
- **Modifier-safe hotkey** — using the key in a shortcut (Fn+arrow,
  Option+letter) never starts a recording; only a clean tap does. If you use
  Fn, set System Settings → Keyboard → "Press 🌐 key to" → Do Nothing.
- **Audio ducking** — mutes other system audio while you're dictating so it
  isn't picked up by the mic.
- **Dictations can't be lost** — audio is saved to disk while you speak. If
  the app freezes or is restarted, the recording is transcribed on the next
  launch and copied to your clipboard. Only the 5 newest recordings are
  kept; "Re-transcribe Last Recording" in the menu redoes the latest one.
- **Clipboard-safe pasting** — your existing clipboard (including images and
  files, not just text) is restored right after the paste.
- **Menu bar settings** — enable/disable, hotkey choice, Whisper model size,
  a raw-mode toggle, dictation history, and p50/p95 latency stats.

See [docs/DESIGN.md](docs/DESIGN.md) for the architecture and the reasoning
behind the trickier parts (the cleanup prompt, guardrails, reliability
fixes).

## Setup (about 10 minutes)

**Check first:** Apple menu → About This Mac → Chip must say **Apple M1, M2,
M3, M4** or newer. Intel Macs can't run it. You need about 5 GB of free disk.

**1. Install the tools** (skip any you already have). Open the Terminal app:

```bash
# Homebrew, the Mac package manager (skip if `brew --version` works)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# uv (installs Python for you) and Ollama (runs the small cleanup AI)
brew install uv ollama
brew services start ollama          # keeps Ollama running in the background
```

**2. Download and set up Dictate:**

```bash
git clone https://github.com/rohanpitla/dictate-mac.git && cd dictate-mac
uv venv --python 3.13               # downloads Python 3.13 if needed
uv pip install --python .venv -r requirements.txt
ollama pull qwen2.5:3b              # the cleanup model, ~2 GB
```

**3. Run it:**

```bash
.venv/bin/python -m dictate
```

The first start downloads the speech model (~1.5 GB, one time only), so give
it a few minutes. A microphone icon appears in the menu bar when it's ready.
Keep the Terminal window open while you use it (you can minimize it).

**4. Fix the Fn key:** System Settings → Keyboard → "Press 🌐 key to" →
**Do Nothing**, so tapping Fn doesn't open the emoji picker.

**Use it:** click into any text box, tap **Fn**, speak, tap **Fn** again.
The menu bar icon shows 🎤 ready, 🔴 recording, ⏳ working.

**Next time:** open Terminal and run
`cd dictate-mac && .venv/bin/python -m dictate`.

**Update to the latest version:** quit Dictate first (Ctrl+C in its Terminal
window), then run
`cd dictate-mac && git pull && uv pip install --python .venv -r requirements.txt`
and start it again. (No `uv`? Run `brew install uv` first.)

If `git pull` says *"Your local changes to the following files would be
overwritten: config.toml"*, an older Dictate saved a menu choice there. Run
`git checkout -- config.toml`, then `git pull` again, and re-pick that choice
in the menu (it is now saved in `config.local.toml`, which updates never touch).

**Uninstall:** delete the `dictate-mac` folder, then optionally run
`ollama rm qwen2.5:3b` and
`rm -rf ~/.cache/huggingface/hub/models--mlx-community--whisper-large-v3-turbo ~/Library/Application\ Support/Dictate ~/Library/Logs/Dictate`.
Your dictation history is inside the `dictate-mac` folder, so it goes with it.

**Permissions:** on first launch, macOS will ask for three permissions. Grant
all of them to **Terminal**, then quit and reopen Terminal and run Dictate again:

| Permission | Where | Needed for |
|---|---|---|
| Accessibility | System Settings → Privacy & Security → Accessibility | simulating Cmd+V to paste |
| Input Monitoring | System Settings → Privacy & Security → Input Monitoring | the global hotkey |
| Microphone | prompt appears on first dictation | recording |

Full manual test script (including per-phase checks) is in
[TESTING.md](TESTING.md).

## Tech stack

Python · [MLX](https://github.com/ml-explore/mlx) + Whisper
(`whisper-large-v3-turbo`) for on-device transcription · [Ollama](https://ollama.com)
(`qwen2.5:3b`) for local cleanup · `pynput` for the global hotkey ·
`sounddevice` for audio capture · PyObjC / Quartz for macOS system
integration (paste simulation, clipboard, frontmost-app detection) ·
`rumps` for the menu bar UI.

## Non-goals

No cloud/API transcription option, no account system, no auto-update, no
Electron or Swift rewrite, no real-time streaming transcription, no UI
beyond the menu bar.

## Meeting Mode (experimental, off by default)

A private live assistant for calls (Google Meet, Zoom, Teams, anything your
Mac plays). It has been used in a handful of real calls and is still
experimental. To try it, create `config.local.toml` next to `config.toml` containing
`[meeting]` and `enabled = true` (that file stays on your Mac), restart Dictate, then menu bar > **Start Meeting Mode…**

- **Live transcript** of you ("You") and everyone else ("Them"). No bot joins the call.
- **Catch-up** every few minutes: what was decided, what is open, what was asked of you.
- **What to say** when someone asks you a question or says your name, or on
  demand by tapping Right Option: the question, one line of context, and two
  or three sentences you can read aloud.
- **A connection test at start**: a wrong key or model name shows in the
  panel within seconds, not at the first question.
- **A panel only you can see**: it is excluded from screen sharing,
  screenshots and recordings. The menu bar icon does not change, so nothing
  in a shared screen shows that Meeting Mode is on; the panel is your sign
  that it is listening. If the panel cannot be opened hidden, Meeting Mode
  stops.

### Setup

1. Install Apple's command line tools once: `xcode-select --install`
   (Dictate builds its small audio helper from `helper/sysaudio.swift` on first use).
2. System Settings > Privacy & Security > **Screen & System Audio Recording**:
   turn on the app you start Dictate from (e.g. Terminal), then reopen it.
3. In the same `config.local.toml`, under `[meeting]`, add your first name,
   so it can tell when someone speaks to you:
   ```toml
   [meeting]
   enabled = true
   your_name = "Alex"
   ```
   Suggestions use DeepSeek by default. To use another provider (any
   OpenAI-compatible API), also set `base_url` and `model` there.
4. Get your own key at [platform.deepseek.com](https://platform.deepseek.com)
   and add a small prepaid balance (with no credit, suggestions pause and the
   panel says so). Then menu bar > **Set Meeting API Key…** and paste it.
   Without a key you still get the live transcript, with no suggestions.
5. Optional but recommended: menu bar > **Open Meeting Vault** and add your
   prep notes as `.md` or `.txt` files (one topic per paragraph). For each
   suggestion, only the paragraphs matching the conversation are used, and
   once it's clear which meeting you're in, only that meeting's file.
   A file named `always….md` is used every time (keep it short: who you
   are). A section whose heading says "private" or "not to say out loud" is
   never used.
6. Optional: run suggestions on your Mac instead of a cloud provider, with
   Ollama: set `base_url = "http://localhost:11434/v1"`, a `model` you've
   pulled (e.g. `qwen2.5:7b`), and `request_extra = {}`. No key needed.

### In a call

1. Menu bar > **Start Meeting Mode…** and confirm. A dark panel appears in
   the **top-right corner** of your screen. Only you can see it; drag it
   anywhere.
2. When someone asks you a question, an answer appears under **Say this**
   by itself. Tap **Right Option** any time for an answer to what was just
   said; tap again for a different one.
3. Menu bar > **Stop Meeting Mode** when the call ends.

After updating Dictate (`git pull`), quit it and open it again: a running
copy keeps using the old version (the start dialog warns you if so).

### Privacy and security

- **Audio never leaves your Mac** and is never written to disk in Meeting Mode.
- **The transcript lives in memory** and is erased when you stop. It is saved
  only if you set `save_transcript = true` (private to your account, last 10 kept).
- **Only transcript text and the matching notes are sent**, to the one HTTPS
  endpoint in `base_url`, and only if a key is saved. Plain `http://` is
  refused, except to a model on your own Mac (`localhost`). DeepSeek, the
  default, stores data on servers in China; for a meeting where that matters,
  use the local option (setup step 6) or another provider.
- **The API key is stored in the macOS Keychain**, never in a file or a log.
  Use your own key; never share one.
- **A key is tied to its provider's address** and is only ever sent there. If
  `base_url` changes, the old key is not used; you are asked for a new one.
- **The start dialog names the address** your transcript text will go to.
  Do not use a `config.toml` someone else gives you without reading `base_url`.
- **Nothing said in a meeting or a dictation is written to the log.**
- **Screen Recording permission is used for audio only**: the helper never
  reads screen pixels, opens no files and makes no network connections.
- **It never starts by itself**: every start asks for confirmation, and a
  session stops on its own after 4 hours.
- **Consent:** recording or transcribing people without telling them is
  illegal in some places. Check the rules that apply to your meeting.
