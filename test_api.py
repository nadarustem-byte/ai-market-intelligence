from unittest.mock import patch
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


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
    ):
        response = client.post(
            "/analyze",
            json={
                "competitors": ["Laurel Bodycare"],
                "focus_area": "pricing, news",
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert data["report_id"] == "test-id"
    assert data["executive_summary"] == "Summary text"
    mock_run.assert_called_once_with(
        competitors=["Laurel Bodycare"],
        focus_area="pricing, news",
    )
    mock_save.assert_called_once()