"""Enrich parsed vocabulary with supplemental practical expressions for words without examples."""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
INPUT_RAW = DATA_DIR / "vocab_raw.json"
OUTPUT_VOCAB = DATA_DIR / "vocab.json"

# Supplemental expressions for words that had no English examples in the source .docx
SUPPLEMENTAL_EXPRESSIONS: dict[str, list[dict[str, str]]] = {
    "resilience": [
        {"en": "She showed remarkable resilience after the setback.", "ko": "그녀는 좌절 후에도 놀라운 회복력을 보였다."},
        {"en": "build emotional resilience", "ko": "정서적 회복탄력성을 기르다"},
    ],
    "Child prodigy": [
        {"en": "Mozart was a child prodigy who composed at age five.", "ko": "모차르트는 다섯 살에 작곡을 한 신동이었다."},
        {"en": "a chess child prodigy", "ko": "체스 신동"},
    ],
    "underpin": [
        {"en": "Solid data underpins our entire strategy.", "ko": "탄탄한 데이터가 우리 전체 전략을 뒷받침한다."},
        {"en": "principles that underpin the law", "ko": "그 법의 근간이 되는 원칙들"},
    ],
    "rigorous": [
        {"en": "The product underwent rigorous quality testing.", "ko": "그 제품은 엄격한 품질 테스트를 거쳤다."},
        {"en": "rigorous training program", "ko": "철저한 훈련 프로그램"},
    ],
    "fabricated": [
        {"en": "The whole story was completely fabricated.", "ko": "그 이야기 전체가 완전히 날조된 것이었다."},
        {"en": "fabricated steel components", "ko": "조립 제작된 강철 부품"},
    ],
    "Deduction": [
        {"en": "You can claim a tax deduction for charitable donations.", "ko": "자선 기부에 대해 세금 공제를 청구할 수 있다."},
        {"en": "after deductions", "ko": "공제 후"},
    ],
    "relentless": [
        {"en": "Their relentless efforts finally paid off.", "ko": "그들의 끈질긴 노력이 마침내 결실을 맺었다."},
        {"en": "relentless heat", "ko": "수그러들지 않는 폭염"},
    ],
    "ventilate": [
        {"en": "Please open the window to ventilate the room.", "ko": "방을 환기하기 위해 창문을 열어 주세요."},
        {"en": "ventilate one's frustrations", "ko": "불만을 표출하다"},
    ],
    "mount": [
        {"en": "Tension began to mount as the deadline approached.", "ko": "마감일이 다가오자 긴장감이 고조되기 시작했다."},
        {"en": "mount a marketing campaign", "ko": "마케팅 캠페인을 시작하다"},
    ],
    "unabate": [
        {"en": "The demand for clean energy continues unabated.", "ko": "청정에너지에 대한 수요가 수그러들지 않고 계속되고 있다."},
        {"en": "continue unabated", "ko": "약화되지 않고 계속되다"},
    ],
    "PCR": [
        {"en": "PCR is widely used to amplify DNA samples.", "ko": "PCR은 DNA 샘플을 증폭하는 데 널리 사용된다."},
        {"en": "run a PCR test", "ko": "PCR 검사를 실시하다"},
    ],
    "Purify": [
        {"en": "This filter helps purify drinking water.", "ko": "이 필터는 식수를 정화하는 데 도움이 된다."},
        {"en": "purify the air indoors", "ko": "실내 공기를 정화하다"},
    ],
    "electrophoresis": [
        {"en": "Gel electrophoresis separates DNA fragments by size.", "ko": "겔 전기영동은 DNA 조각을 크기별로 분리한다."},
        {"en": "capillary electrophoresis", "ko": "모세관 전기영동"},
    ],
    "Evaporate": [
        {"en": "Heat the mixture until all the water evaporates.", "ko": "물이 모두 증발할 때까지 혼합물을 가열하세요."},
        {"en": "All our hopes suddenly evaporated.", "ko": "우리의 모든 희망이 갑자기 사라져 버렸다."},
    ],
    "tubulation": [
        {"en": "The glass flask has a side tubulation for vacuum connection.", "ko": "그 유리 플라스크에는 진공 연결용 측면 관상부가 있다."},
    ],
    "pulverization": [
        {"en": "Fine pulverization increases the surface area of the powder.", "ko": "미세 분쇄는 분말의 표면적을 넓힌다."},
    ],
    "Emulsification": [
        {"en": "Emulsification allows oil and water to mix smoothly.", "ko": "유화 작용은 기름과 물이 부드럽게 섞이게 해준다."},
    ],
    "jar tester": [
        {"en": "We used a jar tester to determine the optimal coagulant dose.", "ko": "최적의 응집제 투여량을 결정하기 위해 자 테스터를 사용했다."},
    ],
    "salinity meter": [
        {"en": "Check the water's salt level with a salinity meter.", "ko": "염분측정기로 물의 염분 농도를 확인하세요."},
    ],
    "saline": [
        {"en": "Rinse the wound gently with sterile saline solution.", "ko": "멸균 식염수로 상처를 부드럽게 헹구세요."},
        {"en": "saline water", "ko": "소금물, 염수"},
    ],
    "Autoclave": [
        {"en": "Sterilize the surgical instruments in an autoclave.", "ko": "수술 기구를 고압 멸균기(오토클레이브)로 멸균하세요."},
    ],
    "Pierce": [
        {"en": "A sharp cry pierced the silence of the night.", "ko": "날카로운 울음소리가 밤의 적막을 갈랐다."},
        {"en": "pierce through the clouds", "ko": "구름을 뚫고 나오다"},
    ],
    "thimble": [
        {"en": "She wore a metal thimble to protect her finger while sewing.", "ko": "그녀는 바느질할 때 손가락을 보호하려고 금속 골무를 끼었다."},
    ],
    "leg": [
        {"en": "The final leg of the race was the hardest.", "ko": "경주의 마지막 구간이 가장 힘들었다."},
        {"en": "the first leg of our trip", "ko": "우리 여행의 첫 번째 구간"},
    ],
    "capacitive": [
        {"en": "Most modern smartphones use capacitive touchscreens.", "ko": "대부분의 최신 스마트폰은 정전용량 방식 터치스크린을 사용한다."},
    ],
    "double down": [
        {"en": "Instead of backing off, the company decided to double down on AI.", "ko": "물러서는 대신, 그 회사는 AI에 더욱 과감히 투자하기로 결정했다."},
        {"en": "double down on one's efforts", "ko": "노력을 배가하다"},
    ],
    "estranged": [
        {"en": "He hadn't spoken to his estranged brother in ten years.", "ko": "그는 소원해진 형과 10년 동안 말을 하지 않고 지냈다."},
        {"en": "his estranged wife", "ko": "별거 중인 그의 아내"},
    ],
    "downtime": [
        {"en": "I like to read a book during my downtime.", "ko": "나는 쉬는 시간에 책 읽는 것을 좋아한다."},
        {"en": "scheduled server downtime", "ko": "예정된 서버 중단(점검) 시간"},
    ],
    "something": [
        {"en": "There's something special about this place.", "ko": "이곳에는 뭔가 특별한 점이 있다."},
        {"en": "Do you want something to drink?", "ko": "마실 것 좀 드릴까요?"},
    ],
    "act out": [
        {"en": "The kids acted out the story in front of the class.", "ko": "아이들이 반 친구들 앞에서 그 이야기를 연극으로 시연했다."},
        {"en": "act out of frustration", "ko": "좌절감에서 행동하다"},
    ],
    "lapse": [
        {"en": "It was just a brief lapse in concentration.", "ko": "그것은 단지 잠깐의 집중력 흐트러짐(실수)이었다."},
        {"en": "a lapse of memory", "ko": "일시적인 기억 상실"},
    ],
    "bow out": [
        {"en": "She decided to bow out of the competition due to an injury.", "ko": "그녀는 부상 때문에 대회에서 물러나기로 결정했다."},
        {"en": "bow out gracefully", "ko": "품위 있게 퇴장하다"},
    ],
    "sleep on it": [
        {"en": "Don't rush the decision—sleep on it and tell me tomorrow.", "ko": "결정을 서두르지 말고 하룻밤 자면서 생각해 본 뒤 내일 말해줘."},
    ],
    "tiebreaker": [
        {"en": "The match was decided in a dramatic tiebreaker.", "ko": "그 경기는 극적인 타이브레이커(연장전)에서 결정되었다."},
    ],
    "Fire away": [
        {"en": "Got any questions for me? Fire away!", "ko": "저한테 질문 있으신가요? 얼마든지 물어보세요!"},
    ],
    "You nailed it": [
        {"en": "That presentation was amazing—you nailed it!", "ko": "발표가 정말 훌륭했어요—완벽하게 해냈어요!"},
    ],
    "Set the tone": [
        {"en": "A strong opening will set the tone for the whole meeting.", "ko": "강력한 오프닝이 회의 전체의 분위기를 잡아줄 것이다."},
    ],
    "won’t bite": [
        {"en": "Go ahead and ask the manager; he won't bite.", "ko": "가서 매니저에게 물어봐; 잡아먹지 않아(두려워할 필요 없어)."},
    ],
    "Over the hump": [
        {"en": "Once we finish this report, we'll be over the hump.", "ko": "이 보고서만 끝내면 이제 큰 고비는 넘긴 거예요."},
    ],
    "Did I lose you?": [
        {"en": "Are you still following me, or did I lose you?", "ko": "내 말 아직 따라오고 있니, 아니면 놓쳤니?"},
    ],
    "Fixated on": [
        {"en": "He's completely fixated on winning the championship.", "ko": "그는 우승하는 데 완전히 집착하고(정신이 팔려) 있다."},
    ],
    "Could use": [
        {"en": "I could really use a cup of coffee right now.", "ko": "지금 커피 한 잔이 정말 있었으면 좋겠다."},
    ],
    "Flip out": [
        {"en": "My boss is going to flip out when he sees this mistake.", "ko": "상사가 이 실수를 보면 엄청 화를 낼 거야."},
    ],
    "On the fence": [
        {"en": "I'm still on the fence about accepting the job offer.", "ko": "그 일자리 제안을 수락할지 아직 결정을 못 내리고 있어요."},
    ],
    "eat away": [
        {"en": "Inflation is slowly eating away at our savings.", "ko": "인플레이션이 우리의 저축을 서서히 갉아먹고 있다."},
    ],
    "panic buying": [
        {"en": "Rumors of a shortage triggered panic buying at supermarkets.", "ko": "물량 부족 소문이 마트에서의 사재기를 촉발했다."},
    ],
    "Go without saying": [
        {"en": "It goes without saying that safety comes first.", "ko": "안전이 최우선이라는 것은 말할 필요도 없이 당연하다."},
    ],
    "manosphere": [
        {"en": "Researchers studied online communities within the manosphere.", "ko": "연구자들은 남성 중심 온라인 커뮤니티(매노스피어)를 연구했다."},
    ],
    "receptor": [
        {"en": "Pain receptors send signals directly to the brain.", "ko": "통증 수용기는 신호를 뇌로 직접 보낸다."},
    ],
    "out of ease": [
        {"en": "Growth happens when you step out of ease and embrace challenges.", "ko": "성장은 편안함에서 벗어나 도전을 받아들일 때 일어난다."},
    ],
    "persist": [
        {"en": "If the symptoms persist, please consult a doctor.", "ko": "증상이 계속되면 의사와 상담하세요."},
        {"en": "persist in doing something", "ko": "끈질기게 ~을 계속하다"},
    ],
    "culture": [
        {"en": "Scientists culture bacteria in a petri dish.", "ko": "과학자들은 페트리 접시에서 세균을 배양한다."},
    ],
    "proliferate": [
        {"en": "Coffee shops have proliferated across the neighborhood.", "ko": "동네 전역에 카페가 급격히 늘어났다."},
    ],
    "rash guard": [
        {"en": "Wear a rash guard to protect your skin from sunburn while surfing.", "ko": "서핑할 때 햇볕에 타지 않도록 래시가드를 입으세요."},
    ],
    "dormancy": [
        {"en": "Many trees enter a state of dormancy during the winter.", "ko": "많은 나무들이 겨울 동안 휴면 상태에 들어간다."},
    ],
    "reawaken": [
        {"en": "The old song reawakened fond memories of childhood.", "ko": "그 옛날 노래는 어린 시절의 소중한 기억을 되살렸다."},
    ],
    "stumble": [
        {"en": "I stumbled over a loose stone in the dark.", "ko": "어둠 속에서 헐거운 돌에 발이 걸려 비틀거렸다."},
        {"en": "stumble across an old photo", "ko": "우연히 옛 사진을 발견하다"},
    ],
    "deceleration": [
        {"en": "Gradual deceleration is safer than slamming on the brakes.", "ko": "브레이크를 급하게 밟는 것보다 서서히 감속하는 것이 더 안전하다."},
    ],
    "unlatch": [
        {"en": "She reached up to unlatch the wooden gate.", "ko": "그녀는 나무 대문의 빗장을 풀려고 손을 뻗었다."},
    ],
    "kinetic": [
        {"en": "A moving car possesses kinetic energy.", "ko": "움직이는 자동차는 운동 에너지를 가지고 있다."},
    ],
    "spore": [
        {"en": "Mushrooms reproduce by releasing tiny spores into the air.", "ko": "버섯은 공기 중으로 미세한 포자를 방출하여 번식한다."},
    ],
    "abrupt": [
        {"en": "The meeting came to an abrupt end.", "ko": "회의가 갑작스럽게 끝났다."},
        {"en": "an abrupt change in weather", "ko": "갑작스러운 날씨 변화"},
    ],
    "supernatant": [
        {"en": "Carefully pipette the clear supernatant after centrifugation.", "ko": "원심분리 후 맑은 상청액을 조심스럽게 피펫으로 옮기세요."},
    ],
    "viability": [
        {"en": "We need to assess the financial viability of this project.", "ko": "우리는 이 프로젝트의 재정적 실행 가능성을 평가해야 한다."},
    ],
    "sterility": [
        {"en": "Maintaining sterility is critical in any laboratory experiment.", "ko": "모든 실험실 실험에서 무균(멸균) 상태를 유지하는 것은 매우 중요하다."},
    ],
    "boundary layer": [
        {"en": "The boundary layer affects how air flows over an airplane wing.", "ko": "경계층은 공기가 비행기 날개 위로 흐르는 방식에 영향을 미친다."},
    ],
    "buoyancy": [
        {"en": "Life jackets provide extra buoyancy in the water.", "ko": "구명조끼는 물속에서 추가적인 부력을 제공한다."},
    ],
    "spun": [
        {"en": "The spider spun a delicate web between the branches.", "ko": "거미가 나뭇가지 사이에 섬세한 거미줄을 쳤다."},
    ],
    "scaffolding": [
        {"en": "Workers set up scaffolding around the building for repairs.", "ko": "작업자들이 수리를 위해 건물 주위에 비계(발판)를 설치했다."},
    ],
    "crisp": [
        {"en": "I love the crisp autumn air in the morning.", "ko": "나는 아침의 상쾌한 가을 공기를 좋아한다."},
        {"en": "crisp potato chips", "ko": "바삭바삭한 감자칩"},
    ],
    "synthetic": [
        {"en": "This jacket is made from synthetic fibers.", "ko": "이 재킷은 합성 섬유로 만들어졌다."},
    ],
    "as if on a signal": [
        {"en": "As if on a signal, everyone stood up and applauded.", "ko": "마치 신호라도 맞춘 것처럼 모두가 일어나 박수를 쳤다."},
    ],
    "harrow": [
        {"en": "The farmer used a harrow to break up the soil before planting.", "ko": "농부는 씨를 뿌리기 전에 써레로 흙을 고르게 갈았다."},
    ],
    "tuck something away": [
        {"en": "The cozy café is tucked away in a quiet alley.", "ko": "그 아늑한 카페는 조용한 골목에 한적하게 자리 잡고 있다."},
    ],
    "stem": [
        {"en": "Many of our problems stem from poor communication.", "ko": "우리의 많은 문제들은 소통 부족에서 비롯된다."},
        {"en": "stem the flow of traffic", "ko": "교통의 흐름을 막다"},
    ],
}


def main() -> None:
    with open(INPUT_RAW, "r", encoding="utf-8") as f:
        items = json.load(f)

    enriched_count = 0
    clean_items = []
    for item in items:
        word = item["word"]
        exprs = item["expressions"]

        if not exprs:
            # Try exact match, then case-insensitive match
            supp = SUPPLEMENTAL_EXPRESSIONS.get(word)
            if not supp:
                for k, v in SUPPLEMENTAL_EXPRESSIONS.items():
                    if k.lower() == word.lower():
                        supp = v
                        break
            if supp:
                exprs = supp
                enriched_count += 1

        # Cap expressions at 4 per word so daily 10-word sessions stay focused
        exprs = exprs[:4]

        clean_items.append(
            {
                "id": item["id"],
                "source_file": item["source_file"],
                "word": word,
                "phonetic": item.get("phonetic", ""),
                "meaning_ko": item["meaning_ko"],
                "expressions": exprs,
            }
        )

    with open(OUTPUT_VOCAB, "w", encoding="utf-8") as f:
        json.dump(clean_items, f, ensure_ascii=False, indent=2)

    still_empty = [x["word"] for x in clean_items if not x["expressions"]]
    print(f"Saved {len(clean_items)} words -> {OUTPUT_VOCAB}")
    print(f"Enriched {enriched_count} words with supplemental expressions.")
    print(f"Remaining words with 0 expressions: {len(still_empty)} {still_empty}")


if __name__ == "__main__":
    main()
