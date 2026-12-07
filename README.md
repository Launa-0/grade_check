# STAT2030 성적 조회 시스템

Pandas로 성적 파일을 읽고 계산한 결과를 SQLite의 `stat2030.db`에 저장하며, Streamlit 대시보드에서 등급/총점 분포와 학생별 조회를 제공합니다.

## 환경 및 설치

WSL2 Ubuntu, Python 3.12 이상, `uv`가 필요합니다. 새 프로젝트를 준비할 때:

```bash
mkdir -p /home/kilroy/prj/grading/data
cd /home/kilroy/prj/grading
uv init --app --python 3.12 .
uv venv --python 3.12
uv add streamlit pandas openpyxl
uv add --dev pytest
```

`sqlite3`는 Python 표준 라이브러리이므로 `uv add sqlite3`로 설치하지 않습니다. 프로젝트 가상환경 경로는 `.venv`입니다. `uv venv grading`을 명시적으로 쓰면 프로젝트 내부 대신 `grading/` 디렉터리에 가상환경을 만들므로, 프로젝트 내 환경을 원하면 위와 같이 사용하세요.

## 데이터 파일

다음 위치에 제공된 파일을 둡니다.

```text
data/scr.csv
```

`data/scr.csv` 또는 `data/scr.xls`가 있으면 앱 시작/새로고침 시 해당 파일을 계산해 DB를 갱신합니다. 실제 파일이 없으면 기존 DB 레코드를 사용하며, DB도 비어 있으면 가상 학생 28명의 샘플 데이터를 생성해 저장합니다. CSV/TSV/TXT와 Excel(`.xlsx`, `.xlsm`, `.xls`)을 지원합니다. 필수 컬럼은 `sid,name,dept,mid,fin,absent,hw`입니다. CSV 헤더는 소문자로 정규화합니다.

## 실행

```bash
cd /home/kilroy/prj/grading
uv run streamlit run app.py
```

브라우저에서 http://localhost:8501 에 접속하세요. 개별 성적은 학번과 이름이 모두 일치해야 조회됩니다.

## 테스트

```bash
uv run pytest -q
```

## 구현 메모

- 출석점수: 결석 0~1회 10점, 2~3회 8점, 4~5회 6점, 6회 이상 0점
- 총점: mid + fin + att + hw, 동점자는 같은 `rank`(최상위 순위 방식)
- A/B/C 누적 비율 상한은 학급 전체 인원을 기준으로 각각 30%/70%/95%로 계산하고 정수 인원은 내림하여 상한을 넘지 않게 합니다. 동점자가 경계에 있으면 같은 순위를 유지해 해당 경계를 넘는 등급 인원은 배정하지 않습니다.
- `att == 0` 또는 `hw == 0`인 학생은 점수/순위와 무관하게 F이며, 비율 등급 상한 계산에서 상위 등급 자리를 차지하지 않습니다.
- 저장 DB: `stat2030.db` (프로젝트 루트)

## 파일 구조

```text
app.py
src/grading/data.py
data/scr.csv       # 사용자 제공 입력
stat2030.db        # 앱 자동 생성
tests/test_data.py
```
