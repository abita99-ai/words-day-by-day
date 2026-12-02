# Words Day by Day

폴더의 Word(`.docx`) 파일에 수록된 영어 단어 및 표현을 매일 10개씩 원어민(미국식 우선) 음성으로 듣고 따라하며, 11일차마다 누적 복습(100개 빠른 듣기 + 중요도 20단어 퀴즈)을 진행하는 웹 앱입니다.

## 실행 방법
- `start_app.bat` 파일을 더블클릭하거나, 터미널에서 아래 명령어를 실행하세요:
  ```powershell
  .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
- 브라우저에서 `http://127.0.0.1:8000` 접속

## 새로운 Word(.docx) 파일 추가 시
폴더에 새 `VOCA Exercise*.docx` 파일을 넣은 뒤 아래 순서대로 실행하면 데이터가 갱신됩니다:
```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/parse_docx.py
.\.venv\Scripts\python.exe -X utf8 scripts/enrich_vocab.py
```

## 클라우드 무료 배포 (PC 꺼도 모바일 24시간 접속)
`render.yaml`과 `Procfile`이 포함되어 있어 **Render** 등에 바로 배포할 수 있습니다.
1. 이 폴더를 GitHub 저장소(Private 권장)에 업로드합니다.
2. [Render](https://render.com)에 로그인 후 **New + → Blueprint** (또는 **Web Service**)를 선택하고 GitHub 저장소를 연결합니다.
3. **Free** 플랜으로 배포하면 `https://words-day-by-day-xxxx.onrender.com` 주소가 발급됩니다.
4. 스마트폰 브라우저에서 해당 주소로 접속 후 **「홈 화면에 추가」**를 누르면 앱처럼 사용할 수 있습니다. (모바일 환경에서는 녹음 UI가 자동으로 숨겨집니다.)
