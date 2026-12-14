# for_math_teacher

> 수학 시험지 PDF나 문제 이미지를 **수능 형식(2단, 페이지당 4문항)의 편집 가능한 한컴 한글(`.hwpx`) 문제지 및 해설지**로 자동 변환하는 AI 스킬 저장소입니다.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Format](https://img.shields.io/badge/Output-OWPML%20(.hwpx)-0284C7)
![Tests](https://img.shields.io/badge/Equation%20Stress%20Test-36%2F36%20PASS-16A34A)

---

## 핵심 기능 (`ym-math-hwpx`)

- **수능형 2단 레이아웃**: 페이지당 정확히 4문항(상단 2문항 + 중단 정렬 2문항) 배치, 함초롬바탕 10pt 기준 타이포그래피
- **한컴 네이티브 수식 (`HancomEQN`)**: LaTeX 수식을 역슬래시 없는 한컴 OWPML 네이티브 수식 객체(`<hp:equation>`)로 변환하고, `baseLine`·`vertical="CENTER"` 보정으로 한컴오피스 한글(PC)과 한컴독스 모바일 뷰어에서 동일하게 정렬
- **`<보기>` / `<조건>` 박스 및 자동 선지 표**: 수식 폭을 계산해 5지선다 표를 1열·2열·3열·5열로 자동 배치
- **300 DPI 도형 재생성 & SymPy 정답 검증**: 문제 속 그래프/기하 도형을 300 DPI PNG로 재생성하고 `sympy` 기반 정답·해설 수학 검증 지원
- **정답표 및 상세 해설 분리**: 문제지 이후 별도 페이지에 정답 요약표와 문항별 풀이 수록

## 변환 파이프라인

```mermaid
flowchart LR
    A["PDF / 문제 이미지"] --> B["1. 페이지 추출<br/>extract_pdf_pages.py"]
    B --> C["2. 문항 구조화 & 검산<br/>problems.json + SymPy + 300 DPI 도형"]
    C --> D["3. 수식 테스트 & HWPX 조립<br/>test_equations.py -> build_hwpx.py"]
    D --> E["4. OWPML 무결성 검증<br/>validate_hwpx.py [PASS]"]
    E --> F["수능형 문제지 · 해설지 (.hwpx)"]
```

## 디렉터리 구조

```text
for_math_teacher/
├── README.md
├── .gitignore
└── ym-math-hwpx/
    ├── SKILL.md
    ├── scripts/
    │   ├── extract_pdf_pages.py
    │   ├── latex_to_hwp_eq.py
    │   ├── test_equations.py
    │   ├── build_hwpx.py
    │   └── validate_hwpx.py
    └── references/
        ├── hwp_equation_syntax.md
        └── problem_schema.md
```

### 스크립트 및 레퍼런스 안내

| 파일 | 역할 | 주요 옵션 / 비고 |
| :--- | :--- | :--- |
| `SKILL.md` | AI 에이전트용 스킬 정의 및 워크플로우 지침 | 어절 줄바꿈(`BREAK_WORD`), `baseLine` 보정 규칙 포함 |
| `scripts/extract_pdf_pages.py` | PDF 특정 페이지를 고해상도 PNG로 추출 | `--pdf`, `--pages`, `--out`, `--scale` (기본 `2.5`) |
| `scripts/latex_to_hwp_eq.py` | LaTeX → HancomEQN 변환기 및 린터 | 분수, 제곱근, 켤레, 연립방정식, 행렬 등 지원 |
| `scripts/test_equations.py` | 수식 변환 36종 스트레스 테스트 | `python3 scripts/test_equations.py` |
| `scripts/build_hwpx.py` | JSON + 도형 → 수능형 2단 `.hwpx` 조립기 | `--input`, `--figures`, `--output` |
| `scripts/validate_hwpx.py` | OWPML / ZIP / 수식 / 이미지 무결성 검증기 | `python3 scripts/validate_hwpx.py <file.hwpx>` |
| `references/hwp_equation_syntax.md` | LaTeX ↔ 한컴 수식 문법 매핑 및 린트 규칙 | `HancomEQN` 린팅 기준 |
| `references/problem_schema.md` | `build_hwpx.py` 입력 JSON 스키마 명세 | `multiple_choice` / `short_answer`, `box`, `figure` |

---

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

# 3) 수식 변환기 36종 테스트 실행
python3 scripts/test_equations.py

# 4) 수능형 HWPX 생성
python3 scripts/build_hwpx.py --input work/problems.json --figures work/figures --output output/exam.hwpx

# 5) 생성된 HWPX 엄격 검증 ([PASS] 확인)
python3 scripts/validate_hwpx.py output/exam.hwpx
```

---

## 참고 사항

- 스킬을 다시 패키징하거나 업데이트하기 전에는 `ym-math-hwpx/scripts/__pycache__` 폴더를 삭제해 주세요.
- 본문 문단의 어절 단위 줄바꿈(`BREAK_WORD`)과 `HancomEQN` 수식 기준선(`baseLine`) 보정값이 적용되어 있어 한컴오피스 한글과 한컴독스 모바일 뷰어에서 동일하게 정렬됩니다.
- 수식 한 줄의 추정 폭은 `21,600 HWPUNIT` 이하로 유지해야 2단 컬럼을 넘지 않으며, 긴 식 전개는 `$$...$$`로 줄을 나누어 입력합니다.
