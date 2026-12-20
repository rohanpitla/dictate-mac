# Dictate

Tap a key, talk, tap again, and clean, formatted text appears wherever your cursor is: Mail, Slack, Notes, a browser form. Speech recognition and cleanup both run on your Mac, so your audio and text never leave it. Free, no account.

<!-- DEMO -->

## What you get

You say, with all the pauses and filler:

> i want you to do three things for me um first go through the resume and fix any grammar mistakes second make the summary shorter third uh add the new project keep it to one page

Dictate pastes something like this (illustrative; the exact cleanup depends on the model):

```text
I want you to do three things for me.

1. Go through the resume and fix any grammar mistakes.
2. Make the summary shorter.
3. Add the new project.

Keep it to one page.
```

Turning that cleaned-up sentence into a numbered list is a check in `smoke_test.py`, so it can't quietly stop working.

## How it works

```mermaid
flowchart LR
  key([Tap Fn]) --> mic[Mic helper<br/>audio saved to disk<br/>as you speak]
  mic --> whisper[Whisper large-v3-turbo<br/>on Apple Silicon GPU, MLX]
  whisper --> llm[Local LLM cleanup<br/>qwen2.5:3b via Ollama]
  llm --> guard{Guardrails<br/>pass?}
  guard -- yes --> fmt[Layout: lists,<br/>paragraphs, emails]
  guard -- "no, or Ollama down" --> raw[Raw transcript]
  fmt --> paste[Paste at cursor,<br/>restore your clipboard]
  raw --> paste
```

1. **Record.** A small Swift helper captures the mic and writes audio to disk while you talk. If the app crashes or quits mid-dictation, recordings from the last 24 hours are transcribed on the next launch.
2. **Transcribe.** Whisper `large-v3-turbo` runs on the Mac's GPU through Apple's [MLX](https://github.com/ml-explore/mlx).
3. **Clean up.** A 3B-parameter local model removes filler words and fixes punctuation, at temperature 0, with a prompt that forbids rewording.
4. **Check.** Small models sometimes over-edit, so the result is thrown away and the raw transcript is used if it changes length too much, drops a clause, changes a number, or starts answering instead of transcribing. The worst case is unpolished text: the cleanup step can't drop or change what Whisper heard.
5. **Format and paste.** Spoken lists become lists, long dictations become paragraphs, and in an email the greeting and sign-off you spoke go on their own lines. Then it pastes with Cmd+V and puts back whatever was on your clipboard, images and files included.

Every stage is timed, and **Latency Stats** in the menu shows p50/p95 for each one on your own dictations.

## Features

- **Per-app style:** warm and professional in Mail and Gmail, casual in Slack, Discord and Messages, raw (no LLM) in code editors and terminals.
- **Custom vocabulary:** a misheard → correct list for names, acronyms and jargon Whisper gets wrong.
- **Modifier-safe hotkey:** Fn+arrow or Option+letter shortcuts never start a recording; only a clean tap does.
- **Audio ducking:** other audio is muted while you talk, so it isn't transcribed.
- **History and re-transcribe:** the last 20 dictations are in the menu, and the latest recording can be transcribed again.
- **Private by design:** after the one-time model download, the only network calls are to Ollama on `localhost`; nothing you say is written to the log, and only the 5 newest recordings are kept.

Design notes and the reasoning behind the trickier parts (the cleanup prompt, guardrails, reliability fixes) are in [docs/DESIGN.md](docs/DESIGN.md).

## Requirements

- **A Mac with Apple Silicon** (M1 or newer). MLX doesn't run on Intel Macs.
- [Ollama](https://ollama.com), for the cleanup step. Setup installs it.
- About 5 GB of disk for the two models.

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
