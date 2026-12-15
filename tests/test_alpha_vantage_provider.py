import pytest

from app.providers.alpha_vantage_provider import AlphaVantageProvider, StockDataError


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


class FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, params, timeout):
        self.calls.append(params)
        if params["function"] == "SYMBOL_SEARCH":
            return FakeResponse({
                "bestMatches": [{
                    "1. symbol": "MSFT",
                    "2. name": "Microsoft Corporation",
                    "4. region": "NASDAQ",
                    "8. currency": "USD",
                }]
            })
        return FakeResponse({
            "Global Quote": {
                "05. price": "425.00",
                "08. previous close": "420.00",
                "07. latest trading day": "2026-12-11",
            }
        })


def test_search_metadata_is_reused_and_refresh_makes_one_quote_request():
    session = FakeSession()
    provider = AlphaVantageProvider(api_key="test-key", session=session)

    results = provider.search_stocks("Microsoft")
    first = provider.get_latest_price("MSFT")
    second = provider.get_latest_price("MSFT")

    assert results[0]["symbol"] == "MSFT"
    assert first["name"] == "Microsoft Corporation"
    assert first["price"] == 425.0
    assert second["price"] == 425.0
    assert [call["function"] for call in session.calls] == [
        "SYMBOL_SEARCH",
        "GLOBAL_QUOTE",
        "GLOBAL_QUOTE",
    ]


@pytest.mark.parametrize(
    "field, message",
    [
        ("Note", "API call frequency limit reached"),
        ("Information", "This endpoint requires premium access"),
    ],
)
def test_provider_explanation_is_preserved(field, message):
    class ErrorSession:
        def get(self, url, params, timeout):
            return FakeResponse({field: message})

    provider = AlphaVantageProvider(api_key="test-key", session=ErrorSession())
    with pytest.raises(StockDataError, match=message):
        provider.search_stocks("AAPL")


def test_provider_error_does_not_expose_api_key():
    api_key = "private-alpha-token"

    class ErrorSession:
        def get(self, url, params, timeout):
            return FakeResponse({
                "Information": f'API key "{api_key}" has reached its request limit'
            })

    provider = AlphaVantageProvider(api_key=api_key, session=ErrorSession())
    with pytest.raises(StockDataError) as error:
        provider.search_stocks("AAPL")

    assert api_key not in str(error.value)
    assert "[redacted]" in str(error.value)
