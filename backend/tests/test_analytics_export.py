import csv
import io
from unittest.mock import MagicMock

import pandas as pd
import pytest

from app.api.routes.analytics import export_csv
from app.services import analytics_service


@pytest.mark.parametrize(
    "value",
    ["=1+1", "+1", "-1", "@SUM(A1:A2)", "\t=1+1", "\r=1+1", "  =1+1", " \t+1"],
)
def test_export_prefixes_formula_trigger_strings(value, monkeypatch):
    dataframe = pd.DataFrame([{"student_name": value}])
    monkeypatch.setattr(analytics_service, "_build_dataframe", lambda _db: dataframe)

    rows = list(csv.reader(io.StringIO(analytics_service.export_telemetry_csv(MagicMock()))))

    assert rows[1] == [f"'{value}"]


def test_export_preserves_normal_names_emails_and_numeric_values(monkeypatch):
    dataframe = pd.DataFrame(
        [
            {
                "student_name": "Avery Smith",
                "email": "avery@example.com",
                "completion_pct": 75.5,
                "modules_completed": 3,
            }
        ]
    )
    monkeypatch.setattr(analytics_service, "_build_dataframe", lambda _db: dataframe)

    rows = list(csv.reader(io.StringIO(analytics_service.export_telemetry_csv(MagicMock()))))

    assert rows[1] == ["Avery Smith", "avery@example.com", "75.5", "3"]


def test_export_empty_dataframe_has_header_and_no_empty_rows(monkeypatch):
    dataframe = pd.DataFrame(columns=["student_name", "modules_completed"])
    monkeypatch.setattr(analytics_service, "_build_dataframe", lambda _db: dataframe)

    rows = list(csv.reader(io.StringIO(analytics_service.export_telemetry_csv(MagicMock()))))

    assert rows == [["student_name", "modules_completed"]]


def test_export_response_uses_enrollment_snapshot_filename(monkeypatch):
    monkeypatch.setattr(analytics_service, "export_telemetry_csv", lambda _db: "student_name\n")

    response = export_csv(_admin=MagicMock(), db=MagicMock())

    assert response.headers["content-disposition"] == (
        "attachment; filename=cognis_enrollment_snapshot.csv"
    )
