"""Offline end-to-end test for CSV, API fallback, and SQLite integration."""
from contextlib import closing
import csv
import json
import logging
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import requests

from main import PipelineOrchestrator


class TestPipelineE2E(unittest.TestCase):
    def test_end_to_end_pipeline_execution(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            csv_path = root / "students.csv"
            api_path = root / "api.json"
            db_path = root / "students.db"
            final_path = root / "final.csv"
            rejected_path = root / "rejected.csv"
            log_path = root / "pipeline.log"
            state_path = root / "state.json"
            config_path = root / "config.json"

            csv_path.write_text(
                "student_id,student_name,age,major,city\n"
                "1,Fixture A,20,Computing,Example City\n"
                "2,Fixture B,15,Computing,Example City\n",
                encoding="utf-8",
            )
            api_path.write_text(json.dumps([
                {"student_id": 1, "gpa": 3.8, "attendance": 90, "status": "active"},
                {"student_id": 2, "gpa": 3.0, "attendance": 80, "status": "active"},
            ]), encoding="utf-8")
            with closing(sqlite3.connect(db_path)) as database:
                database.executescript("""
                    CREATE TABLE courses (course_id INTEGER PRIMARY KEY, course_name TEXT);
                    CREATE TABLE enrollments (
                        student_id INTEGER, course_id INTEGER, semester TEXT, score REAL
                    );
                    INSERT INTO courses VALUES (1, 'Fixture Course');
                    INSERT INTO enrollments VALUES (1, 1, 'Fixture Term', 85);
                    INSERT INTO enrollments VALUES (2, 1, 'Fixture Term', 75);
                """)

            config_path.write_text(json.dumps({
                "paths": {
                    "csv_raw": str(csv_path),
                    "database_path": str(db_path),
                    "processed_output": str(final_path),
                    "rejected_output": str(rejected_path),
                    "log_file": str(log_path),
                    "state_file": str(state_path),
                },
                "api": {
                    "base_url": "https://example.invalid/students",
                    "mock_data_fallback": str(api_path),
                    "auto_start_mock": False,
                },
                "mongodb": {"enabled": False},
                "web_scraper": {"enabled": False},
            }), encoding="utf-8")

            logger = logging.getLogger("student_pipeline")
            with patch.object(logger, "handlers", []), patch.object(logger, "level"):
                try:
                    with patch(
                        "app.sources.api_source.requests.get",
                        side_effect=requests.exceptions.ConnectionError("fixture offline"),
                    ) as api_get:
                        metrics = PipelineOrchestrator(str(config_path)).run(force_recompute=True)
                    api_get.assert_called_once()
                finally:
                    for handler in logger.handlers:
                        handler.close()

            self.assertEqual(metrics["valid_records"], 1)
            self.assertEqual(metrics["rejected_records"], 1)
            self.assertTrue(log_path.is_file())
            self.assertTrue(state_path.is_file())

            with final_path.open(newline="", encoding="utf-8") as output:
                accepted, = csv.DictReader(output)
            self.assertEqual(accepted["student_id"], "1")
            self.assertEqual(accepted["performance_level"], "Excellent")
            self.assertEqual(accepted["attendance_status"], "Good")
            self.assertEqual(accepted["academic_standing"], "Passed")
            self.assertEqual(accepted["data_lineage"], "CSV + API + DATABASE")

            with rejected_path.open(newline="", encoding="utf-8") as output:
                rejected, = csv.DictReader(output)
            self.assertEqual(rejected["student_id"], "2")
            self.assertIn("Rule 3", rejected["error_reason"])


if __name__ == "__main__":
    unittest.main()
