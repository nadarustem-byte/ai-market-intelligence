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

    with patch("main.run_competitor_analysis", return_value=fake_result) as mock_run:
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
    assert data["executive_summary"] == "Summary text"
    mock_run.assert_called_once_with(
        competitors=["Laurel Bodycare"],
        focus_area="pricing, news",
    )


def test_analyze_empty_competitors_returns_400():
    response = client.post(
        "/analyze",
        json={"competitors": []},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "competitors list cannot be empty"


def test_analyze_agent_error_returns_500():
    with patch("main.run_competitor_analysis", side_effect=RuntimeError("LLM timeout")):
        response = client.post(
            "/analyze",
            json={"competitors": ["Laurel Bodycare"]},
        )

    assert response.status_code == 500
    assert "LLM timeout" in response.json()["detail"]