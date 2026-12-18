"""Deterministically generate safe, clearly fake synthetic student data for local pipeline runs."""

from __future__ import annotations

import csv
import random
import sqlite3
from pathlib import Path

SEED = 42
MAJORS = ["Computer Science", "Data Science", "Mathematics", "Physics", "Engineering"]
COURSES = ["CS101", "DS201", "MATH101", "PHYS101", "ENG202"]
SEMESTERS = ["Fall 2025", "Spring 2026"]


def generate(base_dir: Path | None = None) -> None:
    """Generate synthetic students.csv and university.db under data/raw/."""
    root = base_dir or Path(__file__).resolve().parent.parent
    raw_dir = root / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(SEED)

    csv_path = raw_dir / "students.csv"
    student_ids = list(range(1001, 1016))
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["student_id", "name", "age", "major", "email"])
        for sid in student_ids:
            writer.writerow(
                [
                    sid,
                    f"Synthetic Student {sid}",
                    rng.randint(18, 25),
                    rng.choice(MAJORS),
                    f"student{sid}@example.edu",
                ]
            )

    db_dir = root / "database"
    db_dir.mkdir(parents=True, exist_ok=True)
    db_path = db_dir / "students.db"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE courses (
                course_id INTEGER PRIMARY KEY,
                course_name TEXT NOT NULL
            )
            """
        )
        conn.executemany(
            "INSERT INTO courses (course_id, course_name) VALUES (?, ?)",
            [(idx + 1, name) for idx, name in enumerate(COURSES)],
        )
        conn.execute(
            """
            CREATE TABLE enrollments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                course_id INTEGER NOT NULL,
                semester TEXT NOT NULL,
                score REAL NOT NULL
            )
            """
        )
        rows = []
        for sid in student_ids:
            for cid in rng.sample(range(1, len(COURSES) + 1), k=2):
                rows.append(
                    (
                        sid,
                        cid,
                        rng.choice(SEMESTERS),
                        round(rng.uniform(60.0, 99.0), 2),
                    )
                )
        conn.executemany(
            "INSERT INTO enrollments (student_id, course_id, semester, score) VALUES (?, ?, ?, ?)",
            rows,
        )
        conn.commit()
    finally:
        conn.close()

    print(f"Generated synthetic data: {csv_path} and {db_path}")


if __name__ == "__main__":
    generate()
