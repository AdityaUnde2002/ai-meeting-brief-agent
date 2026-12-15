import re
from dataclasses import dataclass
from pathlib import Path
from docx import Document

VTT_VOICE_RE = re.compile(r"<v\s+([^>]+)>(.*?)</v>", re.IGNORECASE)
TIMESTAMP_RE = re.compile(r"^\d{2}:\d{2}:\d{2}\.\d{3}\s*-->\s*\d{2}:\d{2}:\d{2}\.\d{3}")
SPEAKER_COLON_RE = re.compile(r"^([A-Z][A-Za-z .'-]{1,40}):\s+(.+)$")


@dataclass
class ParsedTranscript:
    filename: str
    project: str
    text: str
    speakers: list[str]


def _infer_project(filename: str) -> str:
    """Infer a project label from filename, e.g. 'phoenix_sprint_sync.vtt' -> 'Phoenix'."""
    stem = Path(filename).stem
    prefix = re.split(r"[_\-\s]+", stem)[0]
    return prefix.capitalize() if prefix else "General"


def _clean_vtt(raw: str) -> tuple[str, list[str]]:
    turns: list[tuple[str, str]] = []
    speakers_seen: list[str] = []

    for line in raw.splitlines():
        line = line.strip()
        if not line or line.upper().startswith("WEBVTT") or TIMESTAMP_RE.match(line):
            continue
        if line.isdigit():  # cue index
            continue

        voice_match = VTT_VOICE_RE.search(line)
        if voice_match:
            speaker, spoken = voice_match.group(1).strip(), voice_match.group(2).strip()
        else:
            colon_match = SPEAKER_COLON_RE.match(line)
            if colon_match:
                speaker, spoken = colon_match.group(1).strip(), colon_match.group(2).strip()
            else:
                speaker, spoken = (turns[-1][0] if turns else "Unknown"), line

        if speaker not in speakers_seen and speaker != "Unknown":
            speakers_seen.append(speaker)

        # Merge consecutive lines by the same speaker
        if turns and turns[-1][0] == speaker:
            turns[-1] = (speaker, f"{turns[-1][1]} {spoken}")
        else:
            turns.append((speaker, spoken))

    cleaned = "\n".join(f"{spk}: {txt}" for spk, txt in turns)
    return cleaned, speakers_seen


def parse_transcript_file(path: Path) -> ParsedTranscript:
    suffix = path.suffix.lower()

    if suffix == ".vtt":
        raw = path.read_text(encoding="utf-8", errors="ignore")
        text, speakers = _clean_vtt(raw)
    elif suffix == ".docx":
        doc = Document(str(path))
        raw = "\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
        text, speakers = _clean_vtt(raw)
    elif suffix in {".md", ".txt"}:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        text, speakers = _clean_vtt(raw)
    else:
        raise ValueError(f"Unsupported transcript format: {suffix}")

    return ParsedTranscript(
        filename=path.name,
        project=_infer_project(path.name),
        text=text,
        speakers=speakers,
    )