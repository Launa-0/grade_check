from pathlib import Path
import sqlite3
from collections.abc import Iterable

import pandas as pd

REQUIRED_COLUMNS = ["sid", "name", "dept", "mid", "fin", "absent", "hw"]


def sample_records() -> pd.DataFrame:
    """Build deterministic fictional student inputs for an otherwise empty app."""
    names = [
        "김하늘", "이도윤", "박서연", "최민준", "정지우", "강유진", "조현우",
        "윤서아", "장민재", "임수빈", "한지호", "오다은", "서준혁", "신예린",
        "권태윤", "황채원", "안시우", "송나연", "전우진", "홍가은", "유건우",
        "문소희", "양준서", "손예은", "배현수", "백지민", "남도현", "노유나",
    ]
    departments = ["통계학과", "수학과", "데이터사이언스학과", "경제학과"]
    rows = [
        {
            "sid": f"DEMO{i:04d}",
            "name": name,
            "dept": departments[(i - 1) % len(departments)],
            "mid": 22 + (i * 7 % 19),
            "fin": 21 + (i * 11 % 20),
            "absent": (i * 3) % 7,
            "hw": 4 + (i * 3 % 7),
        }
        for i, name in enumerate(names, start=1)
    ]
    return calculate_grades(pd.DataFrame(rows))


def load_or_create_records(
    source_paths: Iterable[str | Path], db_path: str | Path
) -> pd.DataFrame:
    """Prefer a supplied source, then existing DB records, else persist demo data."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                sid TEXT PRIMARY KEY, name TEXT NOT NULL, dept TEXT,
                mid REAL NOT NULL, fin REAL NOT NULL, absent REAL NOT NULL,
                hw REAL NOT NULL, att INTEGER NOT NULL, total REAL NOT NULL,
                rank INTEGER NOT NULL, grade TEXT NOT NULL
            )
            """
        )

    source = next((Path(path) for path in source_paths if Path(path).exists()), None)
    if source is not None:
        records = calculate_grades(load_source(source))
        save_database(records, db_path)
        return load_database(db_path)

    records = load_database(db_path)
    if not records.empty:
        return records

    records = sample_records()
    save_database(records, db_path)
    return load_database(db_path)


def load_source(path: str | Path) -> pd.DataFrame:
    """Load CSV/TSV or Excel input and validate the expected source columns."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"성적 파일을 찾을 수 없습니다: {path}")
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        frame = pd.read_excel(path)
    elif suffix in {".csv", ".tsv", ".txt"}:
        try:
            frame = pd.read_csv(path, sep=None, engine="python", encoding="utf-8-sig")
        except UnicodeDecodeError:
            frame = pd.read_csv(path, sep=None, engine="python", encoding="cp949")
    else:
        raise ValueError("CSV, TSV, TXT 또는 Excel(.xlsx/.xlsm/.xls) 파일을 지원합니다.")
    frame.columns = [str(column).strip().lower() for column in frame.columns]
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"필수 컬럼이 없습니다: {', '.join(missing)}")
    return frame[REQUIRED_COLUMNS].copy()


def calculate_grades(frame: pd.DataFrame) -> pd.DataFrame:
    """Calculate attendance, total, rank, and cumulative rank-percentile grades.

    A/B/C are capped at 30/70/95 percent of the full class respectively.
    Forced-F students (attendance 0 or homework 0) do not consume those caps.
    """
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"필수 컬럼이 없습니다: {', '.join(missing)}")
    if frame.empty:
        raise ValueError("성적 데이터가 비어 있습니다.")

    result = frame[REQUIRED_COLUMNS].copy()
    for column in ("mid", "fin", "absent", "hw"):
        result[column] = pd.to_numeric(result[column], errors="coerce")
        if result[column].isna().any():
            raise ValueError(f"{column} 컬럼에 숫자가 아닌 값 또는 빈 값이 있습니다.")
    if (result["absent"] < 0).any():
        raise ValueError("absent 결석 횟수는 음수일 수 없습니다.")
    if (result["absent"] % 1 != 0).any():
        raise ValueError("absent 결석 횟수는 정수여야 합니다.")
    if (result["mid"] < 0).any() or (result["mid"] > 40).any():
        raise ValueError("mid 점수는 0~40점이어야 합니다.")
    if (result["fin"] < 0).any() or (result["fin"] > 40).any():
        raise ValueError("fin 점수는 0~40점이어야 합니다.")
    if (result["hw"] < 0).any() or (result["hw"] > 10).any():
        raise ValueError("hw 점수는 0~10점이어야 합니다.")
    if result["sid"].isna().any() or result["name"].isna().any():
        raise ValueError("sid와 name은 비워둘 수 없습니다.")
    result["sid"] = result["sid"].astype(str).str.strip()
    result["name"] = result["name"].astype(str).str.strip()
    result["dept"] = result["dept"].fillna("").astype(str).str.strip()
    if result["sid"].duplicated().any():
        raise ValueError("sid 학번은 중복될 수 없습니다.")
    result["att"] = result["absent"].map(
        lambda absent: 10 if absent <= 1 else 8 if absent <= 3 else 6 if absent < 6 else 0
    ).astype(int)
    result["total"] = result["mid"] + result["fin"] + result["att"] + result["hw"]

    result = result.sort_values(["total", "sid"], ascending=[False, True]).reset_index(drop=True)
    result["rank"] = result["total"].rank(method="min", ascending=False).astype(int)
    total_students = len(result)
    forced_fail = (result["att"] == 0) | (result["hw"] == 0)
    eligible = result.index[~forced_fail].tolist()
    result["grade"] = "F"

    # Floor cutoffs ensure the class-wide cumulative grade caps are never exceeded.
    a_cap = int(total_students * 0.30)
    b_cap = int(total_students * 0.70)
    c_cap = int(total_students * 0.95)
    eligible_rank = result.loc[eligible, "total"].rank(method="min", ascending=False)
    for index in eligible:
        if eligible_rank.loc[index] <= a_cap:
            result.at[index, "grade"] = "A"
        elif eligible_rank.loc[index] <= b_cap:
            result.at[index, "grade"] = "B"
        elif eligible_rank.loc[index] <= c_cap:
            result.at[index, "grade"] = "C"
    return result


def save_database(frame: pd.DataFrame, db_path: str | Path) -> None:
    """Replace the students table transactionally with calculated records."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    columns = [*REQUIRED_COLUMNS, "att", "total", "rank", "grade"]
    with sqlite3.connect(db_path) as connection:
        frame[columns].to_sql("students", connection, if_exists="replace", index=False)
        connection.execute("CREATE INDEX IF NOT EXISTS idx_students_sid ON students(sid)")


def load_database(db_path: str | Path) -> pd.DataFrame:
    """Load calculated student records from SQLite."""
    with sqlite3.connect(db_path) as connection:
        return pd.read_sql_query("SELECT * FROM students ORDER BY rank, sid", connection)
