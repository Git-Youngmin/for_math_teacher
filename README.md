# for_math_teacher

수학 시험지 PDF나 문제 이미지를 **수능 형식(2단, 페이지당 4문항)의 편집 가능한 한컴 한글(`.hwpx`) 문제지 및 해설지**로 변환하는 AI 스킬 저장소입니다.

## 포함된 스킬: `ym-math-hwpx`

- **수능형 2단 레이아웃**: 페이지당 정확히 4문항(상단 2문항 + 중단 정렬 2문항) 배치, 함초롬바탕 10pt 기준 타이포그래피
- **한컴 네이티브 수식 (`HancomEQN`)**: LaTeX 수식을 역슬래시 없는 한컴 OWPML 네이티브 수식 객체(`<hp:equation>`)로 변환하여 한글 데스크톱 및 모바일 뷰어에서 깨짐 없이 편집 가능
- **`<보기>` / `<조건>` 박스 및 5지선다 표**: 수식 폭에 맞춘 자동 1열·2열·3열·5열 선지 배치
- **300 DPI 도형 재생성 & SymPy 정답 검증**: 문제 속 그래프/기하 도형 재생성 및 `sympy` 기반 정답·해설 검증 지원
- **정답표 및 상세 해설 분리**: 문제지 이후 별도 페이지에 정답 요약표와 문항별 풀이 수록

## 디렉터리 구조

```text
for_math_teacher/
├── README.md
├── .gitignore
└── ym-math-hwpx/
    ├── SKILL.md                          # 스킬 정의 및 워크플로우 지침
    ├── scripts/
    │   ├── extract_pdf_pages.py          # PDF 특정 페이지를 고해상도 PNG로 추출
    │   ├── latex_to_hwp_eq.py            # LaTeX → 한컴 수식 스크립트 변환기 및 린터
    │   ├── test_equations.py             # 36개 수식 변환 스트레스 테스트
    │   ├── build_hwpx.py                 # JSON → 수능형 HWPX 조립기
    │   └── validate_hwpx.py              # OWPML / ZIP / 수식 / 이미지 무결성 검증기
    └── references/
        ├── hwp_equation_syntax.md        # 한컴 수식 문법 매핑 레퍼런스
        └── problem_schema.md             # 입력 JSON 스키마 명세
```

## 사용 방법

### 1. AI 스킬로 사용하기 (Gemini / Claude 등)

1. `ym-math-hwpx/` 폴더(또는 zip 압축 파일)를 사용 중인 AI 에이전트의 스킬로 등록합니다.
2. 대화창에 수학 문제지 PDF나 문제 이미지를 첨부하고 아래와 같이 요청합니다.
   - `"첨부한 PDF 8~10페이지 문제를 수능형 HWPX 문제지로 만들어줘"`
   - `"이 문제들을 ym-math-hwpx 스킬로 HWPX 파일로 변환하고 정답/해설도 같이 넣어줘"`

### 2. 로컬 터미널에서 직접 실행하기

#### 필수 Python 패키지 설치

```bash
pip install pypdfium2 pillow lxml sympy matplotlib
```

#### 단계별 실행 명령

```bash
cd ym-math-hwpx

# 1) (선택) 스캔본 PDF에서 대상 페이지 추출
python3 scripts/extract_pdf_pages.py --pdf input.pdf --pages 8,9,10 --out work/pages

# 2) references/problem_schema.md 형식에 맞춰 work/problems.json 작성
#    도형 이미지가 있다면 work/figures/ 폴더에 300 DPI PNG로 저장

# 3) 수식 변환기 테스트 실행
python3 scripts/test_equations.py

# 4) 수능형 HWPX 생성
python3 scripts/build_hwpx.py --input work/problems.json --figures work/figures --output output/exam.hwpx

# 5) 생성된 HWPX 엄격 검증 ([PASS] 확인)
python3 scripts/validate_hwpx.py output/exam.hwpx
```

## 참고 사항

- 스킬을 다시 패키징하거나 업데이트하기 전에는 `ym-math-hwpx/scripts/__pycache__` 폴더를 삭제해 주세요.
- 본문 문단의 어절 단위 줄바꿈(`BREAK_WORD`)과 수식 기준선(`baseLine`) 보정값이 적용되어 있어 한컴오피스 한글과 한컴독스 모바일 뷰어에서 동일하게 정렬됩니다.
