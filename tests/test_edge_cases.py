import pandas as pd

from grading.data import calculate_grades


def test_forced_fail_does_not_consume_top_grade_allocation():
    frame = pd.DataFrame(
        [
            {"sid": f"S{i:02}", "name": "학생", "dept": "통계", "mid": 40-i, "fin": 40-i, "absent": 6 if i == 1 else 0, "hw": 10}
            for i in range(1, 11)
        ]
    )

    graded = calculate_grades(frame).set_index("sid")

    assert graded.loc["S01", "grade"] == "F"
    assert graded.loc["S02", "grade"] == "A"
    assert graded.loc["S03", "grade"] == "A"
    assert graded.loc["S04", "grade"] == "A"
