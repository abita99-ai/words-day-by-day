"""FastAPI backend for Words Day by Day daily English review app."""

from __future__ import annotations

import hashlib
import json
import os
import random
from pathlib import Path
from typing import Any

import edge_tts
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
VOCAB_PATH = DATA_DIR / "vocab.json"
IS_VERCEL = bool(os.environ.get("VERCEL"))
PROGRESS_PATH = Path("/tmp/progress.json") if IS_VERCEL else (DATA_DIR / "progress.json")
CACHE_DIR = Path("/tmp/audio_cache") if IS_VERCEL else (BASE_DIR / "audio_cache")
STATIC_DIR = BASE_DIR / "static"

ALLOWED_VOICES = {
    "en-US-JennyNeural": "미국식 여성 (Jenny)",
    "en-US-GuyNeural": "미국식 남성 (Guy)",
    "en-US-AriaNeural": "미국식 여성 (Aria)",
    "en-US-AndrewNeural": "미국식 남성 (Andrew)",
    "en-GB-SoniaNeural": "영국식 여성 (Sonia)",
    "en-IN-NeerjaNeural": "인도식 여성 (Neerja)",
    "en-IN-PrabhatNeural": "인도식 남성 (Prabhat)",
}
DEFAULT_VOICE = "en-US-JennyNeural"
INDIAN_VOICES = {
    "en-IN-PrabhatNeural": "인도식 남성 (Prabhat)",
    "en-IN-NeerjaNeural": "인도식 여성 (Neerja)",
}
DEFAULT_INDIAN_VOICE = "en-IN-PrabhatNeural"
_UNAVAILABLE_VOICES: set[str] = set()

app = FastAPI(title="Words Day by Day")


class ProgressUpdate(BaseModel):
    day: int | None = None
    completed: bool | None = None
    toggle_star_id: int | None = None
    quiz_result: dict[str, bool] | None = None  # { "word_id": is_correct }
    last_session: dict[str, Any] | None = None  # { "day": int, "word_index": int, "word": str }


def load_vocab() -> list[dict[str, Any]]:
    if not VOCAB_PATH.exists():
        return []
    with open(VOCAB_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_progress() -> dict[str, Any]:
    if not PROGRESS_PATH.exists():
        return {
            "completed_days": [],
            "starred_ids": [],
            "mistakes": {},
            "streak_dates": [],
            "last_session": None,
        }
    with open(PROGRESS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("completed_days", [])
    data.setdefault("starred_ids", [])
    data.setdefault("mistakes", {})
    data.setdefault("streak_dates", [])
    data.setdefault("last_session", None)
    return data


def save_progress(progress: dict[str, Any]) -> None:
    PROGRESS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(PROGRESS_PATH, "w", encoding="utf-8") as f:
        json.dump(progress, f, ensure_ascii=False, indent=2)


def build_curriculum(vocab: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build 10-words/day schedule with a Review Day after every 10 study days, keeping comparison cards in one day."""
    normal_words = [w for w in vocab if w.get("type") != "comparison"]
    comp_words = [w for w in vocab if w.get("type") == "comparison"]

    days: list[dict[str, Any]] = []
    day_num = 1
    study_batch: list[dict[str, Any]] = []
    study_day_range_start = 1

    for i in range(0, len(normal_words), 10):
        chunk = normal_words[i : i + 10]
        source_files = sorted({w["source_file"] for w in chunk})
        days.append(
            {
                "day": day_num,
                "type": "study",
                "title": f"Day {day_num}",
                "subtitle": f"{chunk[0]['word']} 외 {len(chunk) - 1}개",
                "source_files": source_files,
                "word_ids": [w["id"] for w in chunk],
                "count": len(chunk),
            }
        )
        study_batch.extend(chunk)
        last_study_day = day_num
        day_num += 1

        # Insert a Review Day every 10 study days (Day 11, Day 22, Day 33...)
        if len(study_batch) >= 100:
            days.append(
                {
                    "day": day_num,
                    "type": "review",
                    "title": f"Day {day_num} · 누적 복습",
                    "subtitle": f"Day {study_day_range_start}~{last_study_day} ({len(study_batch)}개 빠른 듣기 + 중요도 20 퀴즈)",
                    "source_files": sorted({w["source_file"] for w in study_batch}),
                    "word_ids": [w["id"] for w in study_batch],
                    "count": len(study_batch),
                    "review_range": [study_day_range_start, last_study_day],
                }
            )
            day_num += 1
            study_batch = []
            study_day_range_start = day_num

    # Group all comparison cards into one dedicated Day (never split across days)
    if comp_words:
        days.append(
            {
                "day": day_num,
                "type": "study",
                "title": f"Day {day_num} · 비교 표현",
                "subtitle": f"Better not to use vs Better to use ({len(comp_words)}쌍)",
                "source_files": sorted({w["source_file"] for w in comp_words}),
                "word_ids": [w["id"] for w in comp_words],
                "count": len(comp_words),
            }
        )
        study_batch.extend(comp_words)
        day_num += 1

    # Final review day for remaining words if any
    if study_batch:
        last_study_day = day_num - 1
        days.append(
            {
                "day": day_num,
                "type": "review",
                "title": f"Day {day_num} · 마무리 복습",
                "subtitle": f"Day {study_day_range_start}~{last_study_day} ({len(study_batch)}개 빠른 듣기 + 중요도 20 퀴즈)",
                "source_files": sorted({w["source_file"] for w in study_batch}),
                "word_ids": [w["id"] for w in study_batch],
                "count": len(study_batch),
                "review_range": [study_day_range_start, last_study_day],
            }
        )

    return days


def short_meaning(meaning_ko: str) -> str:
    """Return a concise single-line Korean meaning for quiz choices."""
    first = meaning_ko.splitlines()[0].strip() if meaning_ko else ""
    return first[:65] + ("..." if len(first) > 65 else "")


def select_priority_quiz(
    pool: list[dict[str, Any]],
    all_vocab: list[dict[str, Any]],
    progress: dict[str, Any],
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Select up to `limit` words ranked by importance (starred + mistakes + spread)."""
    starred = set(progress.get("starred_ids", []))
    mistakes = progress.get("mistakes", {})

    def score_word(w: dict[str, Any]) -> tuple[int, int, int]:
        wid = w["id"]
        is_star = 1 if wid in starred else 0
        err_cnt = int(mistakes.get(str(wid), 0))
        # Deterministic pseudo-spread so unstarred words are sampled evenly
        spread = (wid * 2654435761) % 100
        return (is_star * 1000 + err_cnt * 100, is_star, spread)

    ranked = sorted(pool, key=score_word, reverse=True)
    selected = ranked[: min(limit, len(ranked))]

    rng = random.Random(42 + len(starred) + sum(mistakes.values()))
    quiz_items = []
    for w in selected:
        correct_meaning = short_meaning(w["meaning_ko"])
        distractor_pool = [
            short_meaning(other["meaning_ko"])
            for other in all_vocab
            if other["id"] != w["id"] and short_meaning(other["meaning_ko"]) != correct_meaning
        ]
        distractors = rng.sample(distractor_pool, k=min(3, len(distractor_pool)))
        options = [correct_meaning] + distractors
        rng.shuffle(options)

        wid = w["id"]
        reason = []
        if wid in starred:
            reason.append("중요 표시")
        if int(mistakes.get(str(wid), 0)) > 0:
            reason.append(f"오답 {mistakes[str(wid)]}회")
        if not reason:
            reason.append("핵심 복습")

        quiz_items.append(
            {
                "id": wid,
                "word": w["word"],
                "phonetic": w.get("phonetic", ""),
                "correct_meaning": correct_meaning,
                "full_meaning": w["meaning_ko"],
                "options": options,
                "priority_reason": " · ".join(reason),
                "starred": wid in starred,
            }
        )

    return quiz_items


@app.get("/api/curriculum")
def get_curriculum() -> dict[str, Any]:
    vocab = load_vocab()
    vocab_map = {w["id"]: w for w in vocab}
    curriculum = build_curriculum(vocab)
    progress = load_progress()

    search_index = []
    for d in curriculum:
        if d["type"] != "study":
            continue
        for w_idx, wid in enumerate(d["word_ids"]):
            w = vocab_map.get(wid)
            if not w:
                continue
            search_index.append(
                {
                    "id": wid,
                    "day": d["day"],
                    "word_index": w_idx,
                    "word": w["word"],
                    "meaning": w["meaning_ko"],
                    "expressions": [
                        f"{e.get('en', '')} {e.get('ko', '')}".strip()
                        for e in w.get("expressions", [])
                    ],
                }
            )

    return {
        "total_words": len(vocab),
        "total_days": len(curriculum),
        "voices": ALLOWED_VOICES,
        "default_voice": DEFAULT_VOICE,
        "indian_voices": INDIAN_VOICES,
        "default_indian_voice": DEFAULT_INDIAN_VOICE,
        "days": curriculum,
        "search_index": search_index,
        "progress": progress,
    }


@app.get("/api/day/{day_number}")
def get_day(day_number: int) -> dict[str, Any]:
    vocab = load_vocab()
    vocab_map = {w["id"]: w for w in vocab}
    curriculum = build_curriculum(vocab)
    day_info = next((d for d in curriculum if d["day"] == day_number), None)
    if not day_info:
        raise HTTPException(status_code=404, detail="Day not found")

    progress = load_progress()
    starred = set(progress.get("starred_ids", []))
    words = []
    for wid in day_info["word_ids"]:
        w = dict(vocab_map[wid])
        w["starred"] = wid in starred
        words.append(w)

    response: dict[str, Any] = {
        **day_info,
        "words": words,
    }

    if day_info["type"] == "review":
        response["quiz"] = select_priority_quiz(words, vocab, progress, limit=20)

    return response


@app.post("/api/progress")
def update_progress(payload: ProgressUpdate) -> dict[str, Any]:
    progress = load_progress()

    if payload.day is not None and payload.completed is not None:
        completed = set(progress["completed_days"])
        if payload.completed:
            completed.add(payload.day)
        else:
            completed.discard(payload.day)
        progress["completed_days"] = sorted(completed)

    if payload.toggle_star_id is not None:
        starred = set(progress["starred_ids"])
        if payload.toggle_star_id in starred:
            starred.remove(payload.toggle_star_id)
        else:
            starred.add(payload.toggle_star_id)
        progress["starred_ids"] = sorted(starred)

    if payload.quiz_result:
        mistakes = progress["mistakes"]
        for wid_str, is_correct in payload.quiz_result.items():
            if not is_correct:
                mistakes[wid_str] = int(mistakes.get(wid_str, 0)) + 1

    if payload.last_session is not None:
        progress["last_session"] = payload.last_session

    save_progress(progress)
    return progress


@app.get("/api/tts")
async def get_tts(
    text: str = Query(..., min_length=1, max_length=500),
    voice: str = Query(DEFAULT_VOICE),
) -> FileResponse:
    if voice not in ALLOWED_VOICES:
        voice = DEFAULT_VOICE

    clean_text = " ".join(text.split())
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{voice}:{clean_text}".encode("utf-8")).hexdigest()
    mp3_path = CACHE_DIR / f"{key}.mp3"

    if not mp3_path.exists() or mp3_path.stat().st_size == 0:
        if voice in _UNAVAILABLE_VOICES and voice.startswith("en-IN-"):
            try:
                communicate = edge_tts.Communicate(clean_text, "en-IN-NeerjaNeural", pitch="-22Hz")
                await communicate.save(str(mp3_path))
            except Exception as exc:
                if mp3_path.exists():
                    mp3_path.unlink(missing_ok=True)
                raise HTTPException(status_code=502, detail=f"TTS generation failed: {exc}")
        else:
            try:
                communicate = edge_tts.Communicate(clean_text, voice)
                await communicate.save(str(mp3_path))
            except Exception as exc:
                if mp3_path.exists():
                    mp3_path.unlink(missing_ok=True)
                if voice.startswith("en-IN-") and voice != "en-IN-NeerjaNeural":
                    _UNAVAILABLE_VOICES.add(voice)
                    try:
                        communicate = edge_tts.Communicate(clean_text, "en-IN-NeerjaNeural", pitch="-22Hz")
                        await communicate.save(str(mp3_path))
                    except Exception as exc2:
                        if mp3_path.exists():
                            mp3_path.unlink(missing_ok=True)
                        raise HTTPException(status_code=502, detail=f"TTS generation failed: {exc2}")
                else:
                    raise HTTPException(status_code=502, detail=f"TTS generation failed: {exc}")

    return FileResponse(
        path=mp3_path,
        media_type="audio/mpeg",
        headers={"Cache-Control": "public, max-age=31536000"},
    )


@app.get("/manifest.json")
def serve_manifest() -> FileResponse:
    return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/sw.js")
def serve_sw() -> FileResponse:
    return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript")


@app.get("/")
@app.get("/api/index")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
