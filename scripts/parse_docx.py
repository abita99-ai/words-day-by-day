"""Parse VOCA Exercise .docx files into structured JSON vocabulary data."""

import glob
import json
import re
from pathlib import Path
import docx


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_RAW = DATA_DIR / "vocab_raw.json"

POS_TAG_RE = re.compile(
    r"^(?:"
    r"(?:[nvap]|adj|adv|vi|vt|prep|conj|pron|pl|sg|cf|opp|fig|usu|esp)\.?"
    r"(?:\s*[nvap]\.?)?"
    r"(?:\s*\d+\.?)?"
    r"|\d+\.?"
    r"|[nva]\.?\)?"
    r"|[a-z]+\s+[nvap]\.?"
    r")$",
    re.IGNORECASE,
)


def is_pos_or_grammar_tag(s: str) -> bool:
    """Return True if string is a part-of-speech tag, numbering, or grammar note, not an English expression."""
    t = s.strip()
    if not t:
        return True
    if POS_TAG_RE.match(t):
        return True
    # Pure parenthetical grammar/note like "(a. harrowing) (n. ...)" or "(비교급: ...)"
    if re.match(r"^\([^)]*\)(?:\s*\([^)]*\))*$", t):
        return True
    # Single word shorter than 3 letters or lacking >=2 consecutive ASCII letters
    if not re.search(r"[A-Za-z]{2,}", t):
        return True
    return False


def clean_headword(raw: str) -> tuple[str, str]:
    """Extract clean English word/phrase and optional phonetic transcription."""
    text = raw.replace("\xa0", " ").replace("·", "").strip()
    phonetic = ""

    m_phon = re.search(r"\[([^\]]+)\]", text)
    if m_phon:
        phonetic = f"[{m_phon.group(1).strip()}]"
        text = text[: m_phon.start()] + text[m_phon.end() :]

    text = re.sub(r"\([^)]*[가-힣][^)]*\)", "", text)

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    word = lines[0] if lines else text.strip()
    m_ko = re.search(r"\s+[가-힣]", word)
    if m_ko:
        word = word[: m_ko.start()].strip()
    word = re.sub(r"\s+", " ", word).strip()
    return word, phonetic


def is_mostly_english(s: str) -> bool:
    """Return True if string has ASCII letters and no Korean characters."""
    has_en = bool(re.search(r"[A-Za-z]{2,}", s))
    has_ko = bool(re.search(r"[가-힣]", s))
    return has_en and not has_ko


def extract_expressions_from_cell(cell_text: str) -> tuple[str, list[dict[str, str]]]:
    """Separate Korean meanings from English expressions/collocations."""
    text = cell_text.replace("\xa0", " ").strip()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    meaning_lines: list[str] = []
    expressions: list[dict[str, str]] = []
    seen_en: set[str] = set()

    # Split ONLY when an English phrase/sentence is followed by a Korean character (never split on '(')
    inline_split_re = re.compile(
        r"^([A-Za-z][A-Za-z0-9\s,'’\"\-./~?!:;()\[\]$%]+?)\s+([가-힣].*)$"
    )

    i = 0
    while i < len(lines):
        line = lines[i]

        # Skip synonym/grammar notes or POS-prefixed meaning lines like "v. 1. ..." or "n. 3. ..."
        if (
            line.startswith("(=")
            or line.startswith("*")
            or re.match(r"^(?:[nvap]|adj|adv|vi|vt)\.?\s*(?:\d+\.?)?\s*[가-힣(]", line, re.I)
            or re.match(r"^[nva]\)\s*[가-힣(<]", line, re.I)
        ):
            meaning_lines.append(line)
            i += 1
            continue

        # Case 1: Pure English line followed by a Korean translation line
        if is_mostly_english(line) and not is_pos_or_grammar_tag(line):
            en_part = re.sub(r"\s+", " ", line).strip()
            ko_part = ""
            if (
                i + 1 < len(lines)
                and re.search(r"[가-힣]", lines[i + 1])
                and not inline_split_re.match(lines[i + 1])
            ):
                ko_part = lines[i + 1].strip()
                i += 2
            else:
                i += 1

            if len(en_part) >= 3 and not is_pos_or_grammar_tag(en_part):
                key = en_part.lower()
                if key not in seen_en:
                    seen_en.add(key)
                    expressions.append({"en": en_part, "ko": ko_part})
            continue

        # Case 2: English phrase/sentence followed by Korean on the same line
        m_inline = inline_split_re.match(line)
        if m_inline:
            en_part = m_inline.group(1).strip()
            ko_part = m_inline.group(2).strip()
            if len(en_part) >= 4 and not is_pos_or_grammar_tag(en_part):
                key = en_part.lower()
                if key not in seen_en:
                    seen_en.add(key)
                    expressions.append({"en": en_part, "ko": ko_part})
                i += 1
                continue

        # Case 3: Korean meaning line with an embedded English phrase/sentence at the end
        m_mid = re.search(
            r"(?:^|[가-힣\])]\s+)([A-Za-z][A-Za-z0-9\s,'’\"\-?!()]{4,}[.?!]?)(?:\s+([가-힣].*))?$",
            line,
        )
        if m_mid and len(m_mid.group(1).strip().split()) >= 2:
            en_part = m_mid.group(1).strip()
            ko_part = (m_mid.group(2) or "").strip()
            if not is_pos_or_grammar_tag(en_part):
                prefix = line[: m_mid.start(1)].strip()
                if prefix:
                    meaning_lines.append(prefix)
                key = en_part.lower()
                if key not in seen_en:
                    seen_en.add(key)
                    expressions.append({"en": en_part, "ko": ko_part})
                i += 1
                continue

        meaning_lines.append(line)
        i += 1

    meaning_ko = "\n".join(meaning_lines).strip()
    if not meaning_ko and expressions:
        meaning_ko = expressions[0]["ko"] or "(뜻 참고)"

    return meaning_ko, expressions


def parse_all_docx() -> list[dict]:
    files = [
        f
        for f in sorted(glob.glob(str(BASE_DIR / "VOCA Exercise*.docx")))
        if not Path(f).name.startswith("~$")
    ]
    items: list[dict] = []
    idx = 1

    for file_path in files:
        fname = Path(file_path).name
        doc = docx.Document(file_path)
        for table in doc.tables:
            for row in table.rows:
                if len(row.cells) != 2:
                    continue
                raw_word = row.cells[0].text.strip()
                raw_body = row.cells[1].text.strip()
                if not raw_word or raw_word.isdigit():
                    continue

                word, phonetic = clean_headword(raw_word)
                meaning_ko, expressions = extract_expressions_from_cell(raw_body)

                items.append(
                    {
                        "id": idx,
                        "source_file": fname,
                        "word": word,
                        "phonetic": phonetic,
                        "meaning_ko": meaning_ko,
                        "expressions": expressions,
                        "raw_body": raw_body,
                    }
                )
                idx += 1

    return items


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    items = parse_all_docx()
    with open(OUTPUT_RAW, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)

    no_expr = [it for it in items if len(it["expressions"]) == 0]
    print(f"Parsed {len(items)} words from docx files -> {OUTPUT_RAW}")
    print(f"Words with >=1 expression: {len(items) - len(no_expr)}")
    print(f"Words with 0 expressions: {len(no_expr)}")


if __name__ == "__main__":
    main()
