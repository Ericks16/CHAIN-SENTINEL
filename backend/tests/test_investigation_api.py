"""Investigation endpoint/service tests. CoinGecko and the LLM are both MOCKED."""

import httpx

from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_TOKEN_PAYLOAD
from tests.fakes import finding, scripted


def _coingecko(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/info"):
        return httpx.Response(200, json=MOCK_INFO_PAYLOAD)
    if MOCK_ADDRESS in request.url.path:
        return httpx.Response(200, json=MOCK_TOKEN_PAYLOAD)
    return httpx.Response(404, json={})


URL = f"/api/v1/investigations/solana/{MOCK_ADDRESS}"


def test_without_gemini_key_reports_not_configured_but_keeps_deterministic_results(make_client) -> None:
    response = make_client(_coingecko).post(URL)

    assert response.status_code == 200
    body = response.json()
    assert body["agent_status"] == "not_configured"
    assert "GEMINI_API_KEY" in body["status_message"]
    assert body["findings"] == [] and body["model"] is None
    assert body["summary_source"] == "deterministic"
    assert body["risk_index"]["score"] is not None


def test_with_llm_returns_audited_report(make_client) -> None:
    llm = scripted(
        [finding("No mint authority exists.", "ev.mint_authority")],
        [finding("Invented 99% liquidity.", "ev.volume_24h_usd")],
        "No mint authority was found.",
    )
    body = make_client(_coingecko, llm=llm).post(URL).json()

    assert body["agent_status"] == "completed"
    assert [f["claim"] for f in body["findings"]] == ["No mint authority exists."]
    assert len(body["rejected_findings"]) == 1
    assert body["rejected_findings"][0]["audit"]["status"] == "rejected"


def test_reports_are_cached_so_the_llm_is_not_called_twice(make_client) -> None:
    llm = scripted([finding("No mint authority exists.", "ev.mint_authority")], [], "No mint authority was found.")
    client = make_client(_coingecko, llm=llm)
    client.post(URL)
    calls_after_first = len(llm.calls)
    client.post(URL)
    assert len(llm.calls) == calls_after_first


def test_failed_reports_are_not_cached(make_client) -> None:
    llm = scripted(RuntimeError("a"), RuntimeError("b"), RuntimeError("c"))
    client = make_client(_coingecko, llm=llm)
    assert client.post(URL).json()["agent_status"] == "failed"
    calls_after_first = len(llm.calls)
    client.post(URL)
    assert len(llm.calls) > calls_after_first  # retried, not served from cache


def test_invalid_address_and_unknown_token(make_client) -> None:
    client = make_client(_coingecko)
    assert client.post("/api/v1/investigations/solana/nope").status_code == 422
    unknown = client.post("/api/v1/investigations/solana/So11111111111111111111111111111111111111112")
    assert unknown.status_code == 404


def test_investigations_have_their_own_stricter_rate_limit(make_client) -> None:
    client = make_client(_coingecko)  # test settings: 2 investigations per window
    codes = [client.post(URL).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    # The token analysis limit is separate and unaffected.
    assert client.get(f"/api/v1/tokens/solana/{MOCK_ADDRESS}").status_code == 200


def test_get_is_not_allowed_on_the_paid_endpoint(make_client) -> None:
    assert make_client(_coingecko).get(URL).status_code == 405
