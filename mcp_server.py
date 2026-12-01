import json
import os
from typing import Optional
import requests
from mcp.server.fastmcp import FastMCP
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
import uvicorn

# Disable strict localhost-only DNS rebinding protection so Render's *.onrender.com Host header is accepted
try:
    from mcp.server.transport_security import TransportSecuritySettings

    mcp = FastMCP(
        "AlphaVantage",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        ),
    )
except ImportError:
    mcp = FastMCP(
        "AlphaVantage",
        stateless_http=True,
        json_response=True,
    )

BASE_URL = "https://www.alphavantage.co/query"


def _call_av(params: dict) -> dict:
    """Execute GET request against Alpha Vantage API using ALPHA_VANTAGE_API_KEY."""
    api_key = os.environ.get("ALPHA_VANTAGE_API_KEY", "").strip()
    if not api_key:
        return {
            "status": "error",
            "message": "ALPHA_VANTAGE_API_KEY environment variable is not set on Render.",
        }

    query_params = {**params, "apikey": api_key}
    try:
        resp = requests.get(BASE_URL, params=query_params, timeout=20)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        return {"status": "error", "message": f"Request failed: {str(e)}"}

    if "Error Message" in data:
        return {"status": "error", "message": data["Error Message"]}
    if "Note" in data:
        return {"status": "rate_limited", "message": data["Note"]}
    if "Information" in data and len(data) == 1:
        return {"status": "info_or_limit", "message": data["Information"]}

    return {"status": "success", "data": data}


@mcp.tool()
def get_company_overview(symbol: str) -> dict:
    """
    Fetch US stock/company fundamental overview, valuation ratios (PE, PEG, PB, EV/EBITDA),
    EPS, dividend yield, profit margin, beta, and 52-week high/low via Alpha Vantage.

    Args:
        symbol: US ticker symbol (e.g., "BRK-B", "AAPL", "MSFT", "NVDA", "PLTR").
    """
    res = _call_av({"function": "OVERVIEW", "symbol": symbol.strip().upper()})
    if res.get("status") != "success":
        return res
    if not res.get("data"):
        return {
            "status": "empty",
            "symbol": symbol.strip().upper(),
            "message": "No company overview returned (note: ETFs like SCHG/IAUM may not have corporate OVERVIEW data).",
        }
    return {"status": "success", "symbol": symbol.strip().upper(), "overview": res["data"]}


@mcp.tool()
def get_earnings_history(symbol: str, quarters: int = 8) -> dict:
    """
    Fetch historical annual and quarterly EPS (reported vs estimated EPS and surprise %) for a US stock.

    Args:
        symbol: US ticker symbol (e.g., "AAPL", "MSFT", "PLTR", "BRK-B").
        quarters: Number of recent quarterly earnings records to return (default 8).
    """
    res = _call_av({"function": "EARNINGS", "symbol": symbol.strip().upper()})
    if res.get("status") != "success":
        return res
    raw = res["data"]
    return {
        "status": "success",
        "symbol": raw.get("symbol", symbol.strip().upper()),
        "annualEarnings": raw.get("annualEarnings", [])[:5],
        "quarterlyEarnings": raw.get("quarterlyEarnings", [])[:quarters],
    }


@mcp.tool()
def get_stock_daily(symbol: str, limit_days: int = 30) -> dict:
    """
    Fetch daily OHLCV price history for a US stock or ETF via Alpha Vantage.

    Args:
        symbol: Ticker symbol (e.g., "SCHG", "BRK-B", "IAUM", "PLTR").
        limit_days: Number of most recent trading days to return (default 30, max 100).
    """
    res = _call_av({
        "function": "TIME_SERIES_DAILY",
        "symbol": symbol.strip().upper(),
        "outputsize": "compact",
    })
    if res.get("status") != "success":
        return res
    raw = res["data"]
    ts = raw.get("Time Series (Daily)", {})
    sorted_dates = sorted(ts.keys(), reverse=True)[: min(max(limit_days, 1), 100)]
    records = [{"date": d, **ts[d]} for d in sorted_dates]
    return {
        "status": "success",
        "symbol": symbol.strip().upper(),
        "meta": raw.get("Meta Data", {}),
        "rows_returned": len(records),
        "daily_prices": records,
    }


@mcp.tool()
def get_macro_indicator(
    indicator: str = "FEDERAL_FUNDS_RATE",
    interval: str = "monthly",
    maturity: str = "10year",
    limit: int = 12,
) -> dict:
    """
    Fetch US macroeconomic indicators from Alpha Vantage.

    Args:
        indicator: One of "FEDERAL_FUNDS_RATE", "CPI", "INFLATION", "TREASURY_YIELD", "REAL_GDP", "UNEMPLOYMENT", "NONFARM_PAYROLL".
        interval: Time interval ("daily", "weekly", "monthly", "quarterly", "annual"). Default "monthly".
        maturity: Used only when indicator="TREASURY_YIELD" ("3month", "2year", "5year", "7year", "10year", "30year").
        limit: Number of most recent observations to return (default 12).
    """
    func = indicator.strip().upper()
    params = {"function": func}
    if func == "TREASURY_YIELD":
        params["interval"] = interval
        params["maturity"] = maturity
    elif func in ("FEDERAL_FUNDS_RATE", "CPI", "REAL_GDP"):
        params["interval"] = interval

    res = _call_av(params)
    if res.get("status") != "success":
        return res
    raw = res["data"]
    series = raw.get("data", [])[:limit]
    return {
        "status": "success",
        "name": raw.get("name", func),
        "interval": raw.get("interval", interval),
        "unit": raw.get("unit", ""),
        "data": series,
    }


@mcp.tool()
def get_technical_indicator(
    symbol: str,
    function: str = "RSI",
    interval: str = "daily",
    time_period: int = 14,
    series_type: str = "close",
    limit: int = 15,
) -> dict:
    """
    Fetch technical indicators (RSI, SMA, EMA, MACD, BBANDS, ADX, ATR) for a US ticker.

    Args:
        symbol: US ticker symbol (e.g., "SCHG", "BRK-B", "IAUM", "PLTR").
        function: Indicator name ("RSI", "SMA", "EMA", "MACD", "BBANDS", "ADX", "ATR").
        interval: Bar interval ("daily", "weekly", "monthly"). Default "daily".
        time_period: Lookback window (default 14).
        series_type: Price type ("close", "open", "high", "low"). Default "close".
        limit: Number of latest data points to return (default 15).
    """
    func = function.strip().upper()
    params = {
        "function": func,
        "symbol": symbol.strip().upper(),
        "interval": interval,
        "series_type": series_type,
    }
    if func != "MACD":
        params["time_period"] = time_period

    res = _call_av(params)
    if res.get("status") != "success":
        return res
    raw = res["data"]
    tech_key = next((k for k in raw.keys() if k.startswith("Technical Analysis:")), None)
    if not tech_key:
        return {"status": "success", "data": raw}
    ts = raw[tech_key]
    sorted_dates = sorted(ts.keys(), reverse=True)[:limit]
    records = [{"date": d, **ts[d]} for d in sorted_dates]
    return {
        "status": "success",
        "symbol": symbol.strip().upper(),
        "indicator": func,
        "data": records,
    }


@mcp.tool()
def query_alpha_vantage(function: str, params_json: str = "{}") -> dict:
    """
    Generic Alpha Vantage API tool for any supported function (e.g., NEWS_SENTIMENT, CURRENCY_EXCHANGE_RATE, WTI, BRENT, TOP_GAINERS_LOSERS).

    Args:
        function: Exact Alpha Vantage API function name (e.g., "NEWS_SENTIMENT", "CURRENCY_EXCHANGE_RATE").
        params_json: Optional JSON string of additional query parameters (e.g., '{"tickers": "AAPL", "limit": 5}').
    """
    try:
        extra = json.loads(params_json) if params_json.strip() else {}
        if not isinstance(extra, dict):
            return {"status": "error", "message": "params_json must be a JSON object."}
    except json.JSONDecodeError as e:
        return {"status": "error", "message": f"Invalid params_json: {str(e)}"}

    params = {"function": function.strip().upper(), **extra}
    return _call_av(params)


@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    """Lightweight health endpoint for Render & external keep-alive pings."""
    return JSONResponse({"status": "ok", "service": "AlphaVantage-MCP"})


class BearerAuthMiddleware:
    """Optional Bearer token guard (inactive unless MCP_AUTH_TOKEN is explicitly set)."""

    def __init__(self, app, token: Optional[str]):
        self.app = app
        self.token = token

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not self.token:
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path == "/health":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        auth_header = headers.get(b"authorization", b"").decode("utf-8")
        expected = f"Bearer {self.token}"
        if auth_header != expected:
            res = JSONResponse({"error": "Unauthorized: Invalid or missing Bearer token"}, status_code=401)
            await res(scope, receive, send)
            return

        await self.app(scope, receive, send)


base_app = CORSMiddleware(
    mcp.streamable_http_app(),
    allow_origins=["*"],
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id"],
)

app = BearerAuthMiddleware(
    base_app,
    token=os.environ.get("MCP_AUTH_TOKEN"),
)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
