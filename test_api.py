
from unittest.mock import ANY, patch

from fastapi.testclient import TestClient
import main

client = TestClient(main.app)


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "ai-market-intelligence",
    }


def test_analyze_success_with_mock():
    fake_result = {
        "executive_summary": "Summary text",
        "findings": "Findings text",
        "opportunities": "Opportunities text",
        "recommendations": "Recommendations text",
    }

    with (
        patch("main.run_competitor_analysis", return_value=fake_result) as mock_run,
        patch("main.save_competitor_report", return_value={"id": "test-id"}) as mock_save,
        patch("main.get_latest_report_for_competitor", return_value=None),
    ):
        response = client.post(
            "/analyze",
            json={
                "competitors": ["Laurel Bodycare"],
                "focus_area": "pricing, news",
            },
            headers={"X-API-Key": main.API_KEY},
        )

    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "completed"
    assert data["report_id"] == "test-id"
    assert data["executive_summary"] == "Summary text"

    mock_run.assert_called_once_with(
        competitors=["Laurel Bodycare"],
        focus_area="pricing, news",
        previous_reports_context=ANY,
    )

    mock_save.assert_called_once()
