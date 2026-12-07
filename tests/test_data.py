from pathlib import Path
import sqlite3

import pandas as pd
import pytest

from grading.data import calculate_grades, load_or_create_records, load_source, save_database


def sample_frame():
    return pd.DataFrame(
        [
            {"sid": f"S{i:03}", "name": f"학생{i}", "dept": "통계", "mid": 40-i, "fin": 40-i, "absent": 0, "hw": 10}
            for i in range(1, 11)
        ]
    )


def test_attendance_score_boundaries():
    frame = sample_frame()
    frame["absent"] = [0, 1, 2, 3, 4, 5, 6, 9, 2, 0]

    graded = calculate_grades(frame)

    assert graded.set_index("sid")["att"].to_dict() == {
        f"S{i:03}": score for i, score in enumerate([10, 10, 8, 8, 6, 6, 0, 0, 8, 10], start=1)
    }


def test_force_fail_overrides_score_and_rank_cutoffs():
    frame = sample_frame()
    frame.loc[0, ["mid", "fin", "absent", "hw"]] = [40, 40, 6, 10]
    frame.loc[1, ["mid", "fin", "absent", "hw"]] = [40, 40, 0, 0]

    graded = calculate_grades(frame).set_index("sid")

    assert graded.loc["S001", "grade"] == "F"
    assert graded.loc["S002", "grade"] == "F"


def test_grade_cutoffs_are_rank_based_and_respect_maximum_shares():
    graded = calculate_grades(sample_frame())

    assert graded["rank"].tolist() == list(range(1, 11))
    counts = graded["grade"].value_counts()
    assert counts.get("A", 0) <= 3
    assert counts.get("A", 0) + counts.get("B", 0) <= 7
    assert counts.get("A", 0) + counts.get("B", 0) + counts.get("C", 0) <= 9


def test_database_contains_calculated_student_records(tmp_path: Path):
    graded = calculate_grades(sample_frame())
    db_path = tmp_path / "stat2030.db"

    save_database(graded, db_path)

    with sqlite3.connect(db_path) as connection:
        row = connection.execute("SELECT sid, name, att, total, rank, grade FROM students WHERE sid='S001'").fetchone()
    assert row == ("S001", "학생1", 10, 98, 1, "A")


def test_source_loader_accepts_delimited_text_file(tmp_path: Path):
    path = tmp_path / "scr.csv"
    sample_frame().to_csv(path, index=False)

    loaded = load_source(path)

    assert len(loaded) == 10
    assert "name" in loaded.columns


def test_invalid_attendance_is_rejected():
    frame = sample_frame()
    frame.loc[0, "absent"] = -1

    with pytest.raises(ValueError, match="absent"):
        calculate_grades(frame)


def test_missing_source_and_empty_database_create_persisted_sample_records(tmp_path: Path):
    db_path = tmp_path / "stat2030.db"

    records = load_or_create_records(
        [tmp_path / "scr.csv", tmp_path / "scr.xls"], db_path
    )

    assert len(records) == 28
    assert {"sid", "name", "dept", "mid", "fin", "absent", "hw", "att", "total", "rank", "grade"}.issubset(records.columns)
    assert records["sid"].is_unique
    assert records["rank"].notna().all()
    with sqlite3.connect(db_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM students").fetchone()[0] == 28


def test_existing_database_records_are_used_without_source_files(tmp_path: Path):
    db_path = tmp_path / "stat2030.db"
    existing = calculate_grades(sample_frame())
    save_database(existing, db_path)

    records = load_or_create_records([tmp_path / "scr.csv"], db_path)

    assert records["sid"].tolist() == existing["sid"].tolist()


def test_existing_source_file_takes_priority_over_database(tmp_path: Path):
    db_path = tmp_path / "stat2030.db"
    save_database(calculate_grades(sample_frame()), db_path)
    source = tmp_path / "scr.csv"
    source_frame = sample_frame().iloc[:2].copy()
    source_frame.to_csv(source, index=False)

    records = load_or_create_records([source], db_path)

    assert set(records["sid"]) == set(source_frame["sid"])
