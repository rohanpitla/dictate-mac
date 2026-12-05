"""Your notes for meetings: a folder of .md / .txt files on this Mac.

Put anything you may need to answer on the spot in it — your background,
project facts, numbers, prices, talking points. When the assistant writes
what to say, it gets only the passages that match what is being discussed
(word overlap, rarer words count more), so a large vault still fits.

Nothing here leaves the Mac except those passages, and only to the host in
meeting.base_url (the local model, by default, so they don't leave at all).
"""

import math
import re
from pathlib import Path

DEFAULT_DIR = Path.home() / "Documents" / "Dictate Vault"
MAX_FILE_BYTES = 1_000_000
MAX_FILES = 200
MAX_PASSAGE_CHARS = 1500

# A heading like "Honest read (for me, not to say out loud)" or "(private)"
# hides its whole section: those notes are never sent or suggested.
_PRIVATE = re.compile(r"not to say|not for them|\bprivate\b|for my eyes|don't say",
                      re.IGNORECASE)
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_DROP = re.compile(r"\**\[(?:verify|todo|tbd)\]\**", re.IGNORECASE)

_WORD = re.compile(r"[a-z0-9][a-z0-9'+.#-]*[a-z0-9+#]|[a-z0-9]")
_STOP = set("""
a about after again all also am an and any are as at be because been before
being but by can could did do does doing don't for from had has have having he
her here him his how i i'm if in into is it it's its just know let like me
more most my no not now of off on once one only or other our out over own
really right said say says she should so some still such than that that's the
their them then there these they think this those through to too um uh up us
very was we we're well were what when where which while who why will with
would yeah yes you you're your
""".split())

README = """# Dictate Vault

Notes Meeting Mode can use when you tap Right Option ("what should I say?").

- Any .md or .txt file in this folder is read when a meeting starts.
- Write plain facts, one topic per paragraph, separated by blank lines.
- Good things to put here: who you are and your background, projects and
  their results, numbers you get asked about, prices, availability, links
  you might be asked for, answers to questions you expect.
- Only the paragraphs that match the conversation are used for each answer.
- A section whose heading says "private" or "not to say out loud" is
  never used.
- A file whose name starts with "always" (for example "always - about me.md")
  is included in every answer: keep it short (who you are, your role).

Example paragraph:

Dictate (my voice app): runs 100% on the Mac, transcribes with Whisper
large-v3-turbo, cleans up with a local model, pastes where the cursor is.
Mac version is live; Windows version is in testing.
"""


def _words(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP]


def ensure(folder: Path = DEFAULT_DIR) -> Path:
    """Create the vault with a short guide the first time. Private to you."""
    folder.mkdir(parents=True, exist_ok=True)
    folder.chmod(0o700)
    guide = folder / "README.md"
    if not guide.exists():
        guide.write_text(README, encoding="utf-8")
    return folder


class Vault:
    def __init__(self, folder: Path | None = None) -> None:
        self.folder = Path(folder) if folder else DEFAULT_DIR
        self.passages: list[str] = []
        self.always: list[str] = []  # passages from always*.md files
        self._source: list[str] = []   # file of each passage
        self._weights: list[dict[str, float]] = []
        self._signature = None

    def _files(self) -> list[Path]:
        if not self.folder.is_dir():
            return []
        files = [p for p in sorted(self.folder.rglob("*"))
                 if p.suffix.lower() in (".md", ".txt") and p.is_file()
                 and not p.is_symlink() and p.name != "README.md"
                 and not any(part.startswith(".") for part in p.relative_to(self.folder).parts)]
        return files[:MAX_FILES]

    def load(self) -> None:
        """(Re)read the folder if anything in it changed. Cheap otherwise."""
        files = self._files()
        try:
            signature = tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size)
                              for p in files)
        except OSError:
            signature = None
        if signature is not None and signature == self._signature:
            return
        passages, always, source = [], [], []
        for path in files:
            target = always if path.name.lower().startswith("always") else passages
            try:
                if path.stat().st_size > MAX_FILE_BYTES:
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            title = path.stem
            hidden_at = 0  # heading level of a private section, 0 = none
            for block in re.split(r"\n\s*\n", text):
                block = _DROP.sub("", block).strip()
                if not block or set(block) <= set("-*_ "):
                    continue
                heading = _HEADING.match(block.splitlines()[0])
                if heading:
                    level = len(heading.group(1))
                    if hidden_at and level <= hidden_at:
                        hidden_at = 0
                    if not hidden_at and _PRIVATE.search(heading.group(2)):
                        hidden_at = level
                    if "\n" not in block:
                        title = heading.group(2).strip(" *#") or title
                        continue
                if hidden_at:
                    continue
                target.append(f"[{title}] {block}"[:MAX_PASSAGE_CHARS])
                if target is passages:
                    source.append(path.name)
        docs = [set(_words(p)) for p in passages]
        df: dict[str, int] = {}
        for words in docs:
            for w in words:
                df[w] = df.get(w, 0) + 1
        n = len(passages)
        self._weights = [{w: math.log(1 + n / df[w]) for w in words} for words in docs]
        self.passages, self.always, self._source = passages, always, source
        self._signature = signature

    def focus(self, conversation: str) -> str | None:
        """The notes file this meeting is about, when the conversation so far
        points clearly at one (prep for two calls on the same day must not
        mix). None while it is unclear: then every file is used."""
        self.load()
        names = sorted(set(self._source))
        if len(names) < 2:
            return None
        words = set(_words(conversation))
        per_file: dict[str, set[str]] = {n: set() for n in names}
        for weights, name in zip(self._weights, self._source):
            per_file[name] |= words & weights.keys()
        # a word found in only one file says the most about which call this is
        df: dict[str, int] = {}
        for found in per_file.values():
            for w in found:
                df[w] = df.get(w, 0) + 1
        scores = sorted(((sum(1.0 / df[w] for w in found if df[w] == 1), name)
                         for name, found in per_file.items()), reverse=True)
        (best, name), (second, _) = scores[0], scores[1]
        if best >= 3 and best >= 2 * second:
            return name
        return None

    def relevant(self, query: str, max_chars: int = 2500,
                 conversation: str = "") -> str:
        """The passages that best match `query`, best first, within max_chars.
        With `conversation`, only the notes for this meeting are used once
        it is clear which meeting it is."""
        self.load()
        only = self.focus(conversation) if conversation else None
        picked, used = [], 0
        for passage in self.always:
            if used + len(passage) <= max_chars:
                picked.append(passage)
                used += len(passage) + 2
        query_words = set(_words(query))
        scored = []
        for i, weights in enumerate(self._weights):
            if only and self._source[i] != only:
                continue
            score = sum(weights.get(w, 0.0) for w in query_words)
            if score > 0:
                scored.append((score, i))
        scored.sort(reverse=True)
        for _score, i in scored:
            passage = self.passages[i]
            if used + len(passage) > max_chars:
                continue
            picked.append(passage)
            used += len(passage) + 2
        return "\n\n".join(picked)
