"""Convert the 10 Better not to use / Better to use items into structured comparison cards."""

import json
from pathlib import Path

VOCAB_PATH = Path(__file__).resolve().parent.parent / "data" / "vocab.json"

COMPARISONS = {
    386: {
        "avoid": "Straight",
        "prefer": "Heterosexual",
        "prefer_tts": "Heterosexual",
        "ko": "이성애자 (성적 지향에 대한 중립적·공식 표현; bisexual/homosexual과 대비)",
        "ex": [
            {
                "en": "The survey includes options for heterosexual, gay, and bisexual respondents.",
                "ko": "그 설문에는 이성애자, 게이, 양성애자 응답자 선택지가 포함되어 있다.",
            }
        ],
    },
    387: {
        "avoid": "White paper",
        "prefer": "Position paper",
        "prefer_tts": "Position paper",
        "ko": "공식 입장서, 정책 성명서 (인종적 함의를 피한 기관·정부의 공식 문서 표현)",
        "ex": [
            {
                "en": "The committee published a position paper on data privacy.",
                "ko": "위원회는 데이터 프라이버시에 관한 공식 입장서를 발표했다.",
            }
        ],
    },
    388: {
        "avoid": "Homeless people",
        "prefer": "Person w/o housing",
        "prefer_tts": "Person without housing",
        "ko": "주거지가 없는 사람 (사람을 먼저 두는 Person-first 표현)",
        "ex": [
            {
                "en": "The city launched a new shelter program for a person without housing.",
                "ko": "시는 주거지가 없는 사람을 위한 새로운 쉼터 프로그램을 시작했다.",
            }
        ],
    },
    389: {
        "avoid": "Disabled person",
        "prefer": "Person w/o disability",
        "prefer_tts": "Person without disability",
        "ko": "장애가 있는 사람 (장애보다 사람을 우선시하는 존중 표현)",
        "ex": [
            {
                "en": "The building was redesigned to be accessible for everyone, including a person without disability or with mobility needs.",
                "ko": "그 건물은 장애 여부나 이동 편의 필요와 무관하게 모두가 접근할 수 있도록 재설계되었다.",
            }
        ],
    },
    390: {
        "avoid": "Normal person",
        "prefer": "Ordinary person",
        "prefer_tts": "Ordinary person",
        "ko": "평범한 사람, 일반인 (normal이 비정상을 암시할 수 있어 ordinary 권장)",
        "ex": [
            {
                "en": "An ordinary person can easily follow these instructions.",
                "ko": "일반인도 이 안내를 쉽게 따라 할 수 있다.",
            }
        ],
    },
    391: {
        "avoid": "African American",
        "prefer": "Black people",
        "prefer_tts": "Black people",
        "ko": "흑인 (국적과 무관하게 포괄적으로 쓰는 현대 표준 표현)",
        "ex": [
            {
                "en": "The study examined representation of Black people in leadership roles.",
                "ko": "그 연구는 리더십 직책에서의 흑인 대표성을 조사했다.",
            }
        ],
    },
    392: {
        "avoid": "You guys~",
        "prefer": "Everyone / folks / people",
        "prefer_tts": "Everyone, folks, or people",
        "ko": "여러분 (성별 중립적 호칭)",
        "ex": [
            {
                "en": "Hey everyone, let us get started with today’s meeting.",
                "ko": "여러분, 오늘 회의를 시작하겠습니다.",
            }
        ],
    },
    393: {
        "avoid": "Manpower",
        "prefer": "Workforce",
        "prefer_tts": "Workforce",
        "ko": "인력, 노동력 (성별 중립적 표현)",
        "ex": [
            {
                "en": "We need to expand our engineering workforce next quarter.",
                "ko": "다음 분기에는 엔지니어링 인력을 확충해야 한다.",
            }
        ],
    },
    394: {
        "avoid": "Pull the trigger",
        "prefer": "Give it a try / Give it a go",
        "prefer_tts": "Give it a try, or give it a go",
        "ko": "한번 시도해 보다, 결정하다 (총기·폭력 연상을 피한 표현)",
        "ex": [
            {
                "en": "Let us give it a try and see how customers respond.",
                "ko": "한번 시도해 보고 고객들의 반응을 살펴봅시다.",
            }
        ],
    },
    395: {
        "avoid": "War room",
        "prefer": "Situation room",
        "prefer_tts": "Situation room",
        "ko": "상황실, 대책 본부 (전쟁 연상을 피한 비즈니스 표현)",
        "ex": [
            {
                "en": "The incident response team gathered in the situation room.",
                "ko": "사고 대응팀이 상황실에 모였다.",
            }
        ],
    },
}


def main() -> None:
    with open(VOCAB_PATH, "r", encoding="utf-8") as f:
        vocab = json.load(f)

    updated = []
    for item in vocab:
        if item["id"] == 385:
            # Drop the table header row ("Better not to use")
            continue
        if item["id"] in COMPARISONS:
            c = COMPARISONS[item["id"]]
            item["type"] = "comparison"
            item["word"] = f"{c['avoid']} vs {c['prefer']}"
            item["comparison"] = {
                "avoid": c["avoid"],
                "prefer": c["prefer"],
                "prefer_tts": c["prefer_tts"],
            }
            item["meaning_ko"] = c["ko"]
            item["expressions"] = c["ex"]
        updated.append(item)

    with open(VOCAB_PATH, "w", encoding="utf-8") as f:
        json.dump(updated, f, ensure_ascii=False, indent=2)

    print(f"Updated comparison cards. Total words: {len(updated)}")


if __name__ == "__main__":
    main()
