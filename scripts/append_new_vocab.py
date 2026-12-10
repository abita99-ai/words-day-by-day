"""Incrementally append newly added words from .docx files to data/vocab.json without altering existing entries."""

import glob
import json
from pathlib import Path
import docx

from parse_docx import clean_headword, extract_expressions_from_cell

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
VOCAB_PATH = DATA_DIR / "vocab.json"

NEW_SUPPLEMENTAL_EXPRESSIONS: dict[str, list[dict[str, str]]] = {
    "cut and dry": [
        {"en": "The presentation felt a bit too cut and dry.", "ko": "그 발표는 다소 너무 틀에 박히고 무미건조하게 느껴졌다."},
        {"en": "a cut-and-dry speech", "ko": "미리 준비된 틀에 박힌 연설"},
    ],
    "cut and dried": [
        {"en": "The decision isn't as cut and dried as it seems.", "ko": "그 결정은 겉보기처럼 그렇게 이미 확정된 것이 아니다."},
        {"en": "a cut-and-dried outcome", "ko": "이미 정해진 결과"},
    ],
    "rouse": [
        {"en": "His passionate speech roused the crowd to action.", "ko": "그의 열정적인 연설이 군중을 행동으로 분발하게 했다."},
        {"en": "rouse someone from a deep sleep", "ko": "깊은 잠에서 누군가를 깨우다"},
    ],
    "iterate": [
        {"en": "We iterate on the design every week based on user feedback.", "ko": "우리는 사용자 피드백을 바탕으로 매주 디자인을 반복 개선한다."},
        {"en": "iterate through a list of items", "ko": "항목 목록을 순차적으로 반복 처리하다"},
    ],
    "fool's errand": [
        {"en": "Trying to change his mind is a fool's errand.", "ko": "그의 마음을 바꾸려고 하는 것은 헛고생이다."},
        {"en": "send someone on a fool's errand", "ko": "누군가에게 헛걸음을 시키다"},
    ],
    "postliterate": [
        {"en": "Some media critics argue we are entering a postliterate society.", "ko": "일부 미디어 비평가들은 우리가 문자에 의존하지 않는 탈문자 사회로 진입하고 있다고 주장한다."},
    ],
    "slopaganda": [
        {"en": "Social feeds are increasingly flooded with AI-generated slopaganda.", "ko": "소셜 피드가 AI가 대량 생성한 저품질 선전물(슬로파간다)로 점점 넘쳐나고 있다."},
    ],
    "doomerism": [
        {"en": "Climate doomerism can discourage people from taking practical action.", "ko": "기후 파국론은 사람들이 실질적인 행동을 취하는 것을 오히려 위축시킬 수 있다."},
    ],
    "Microdrama": [
        {"en": "Vertical microdramas have become hugely popular on mobile apps.", "ko": "세로형 초단편 마이크로드라마가 모바일 앱에서 엄청난 인기를 얻고 있다."},
    ],
}


def main() -> None:
    with open(VOCAB_PATH, "r", encoding="utf-8") as f:
        existing = json.load(f)

    seen_words = {item["word"].lower() for item in existing}
    next_id = max((item["id"] for item in existing), default=0) + 1

    files = [
        f
        for f in sorted(glob.glob(str(BASE_DIR / "VOCA Exercise*.docx")))
        if not Path(f).name.startswith("~$")
    ]

    added = []
    for file_path in files:
        fname = Path(file_path).name
        doc = docx.Document(file_path)
        for table in doc.tables:
            for row in table.rows:
                if len(row.cells) < 2:
                    continue
                raw_word = row.cells[0].text.strip()
                raw_body = row.cells[1].text.strip()
                if not raw_word:
                    continue

                word, phonetic = clean_headword(raw_word)
                if not word or word.lower() in seen_words:
                    continue

                meaning_ko, expressions = extract_expressions_from_cell(raw_body)
                if not expressions:
                    supp = NEW_SUPPLEMENTAL_EXPRESSIONS.get(word)
                    if not supp:
                        for k, v in NEW_SUPPLEMENTAL_EXPRESSIONS.items():
                            if k.lower() == word.lower():
                                supp = v
                                break
                    if supp:
                        expressions = supp

                expressions = expressions[:4]
                seen_words.add(word.lower())

                new_entry = {
                    "id": next_id,
                    "source_file": fname,
                    "word": word,
                    "phonetic": phonetic,
                    "meaning_ko": meaning_ko,
                    "expressions": expressions,
                }
                added.append(new_entry)
                next_id += 1

    updated = existing + added
    with open(VOCAB_PATH, "w", encoding="utf-8") as f:
        json.dump(updated, f, ensure_ascii=False, indent=2)

    still_empty = [x["word"] for x in added if not x["expressions"]]
    print(f"Existing words kept untouched: {len(existing)}")
    print(f"Newly appended words: {len(added)}")
    print(f"Total words in {VOCAB_PATH}: {len(updated)}")
    print(f"New words with 0 expressions: {len(still_empty)} {still_empty}")


if __name__ == "__main__":
    main()
