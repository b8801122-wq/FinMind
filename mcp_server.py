import os
from datetime import datetime, timedelta
from typing import Optional
import pandas as pd
from FinMind.data import DataLoader
from mcp.server.fastmcp import FastMCP
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
import uvicorn

# Disable strict localhost-only DNS rebinding protection so Render's *.onrender.com Host header is accepted
try:
    from mcp.server.transport_security import TransportSecuritySettings

    mcp = FastMCP(
        "FinMind",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        ),
    )
except ImportError:
    mcp = FastMCP(
        "FinMind",
        stateless_http=True,
        json_response=True,
    )


def _get_loader() -> DataLoader:
    """Initialize FinMind DataLoader and authenticate if FINMIND_API_TOKEN is configured."""
    dl = DataLoader()
    token = os.environ.get("FINMIND_API_TOKEN", "").strip()
    if token:
        dl.login_by_token(api_token=token)
    return dl


def _default_dates(days_back: int = 90) -> tuple[str, str]:
    """Return (start_date, end_date) in YYYY-MM-DD format."""
    end_dt = datetime.utcnow() + timedelta(hours=8)  # Taiwan time (UTC+8)
    start_dt = end_dt - timedelta(days=days_back)
    return start_dt.strftime("%Y-%m-%d"), end_dt.strftime("%Y-%m-%d")


def _df_to_records(df: pd.DataFrame, max_rows: int = 120) -> dict:
    """Convert DataFrame to clean JSON-serializable dict with row cap."""
    if df is None or df.empty:
        return {"rows_returned": 0, "total_rows": 0, "data": []}
    total = len(df)
    sliced = df.tail(max_rows).copy()
    # Replace NaN/NaT with None for valid JSON
    sliced = sliced.where(pd.notnull(sliced), None)
    return {
        "rows_returned": len(sliced),
        "total_rows": total,
        "truncated": total > max_rows,
        "data": sliced.to_dict(orient="records"),
    }


@mcp.tool()
def search_taiwan_stock_info(keyword: str) -> dict:
    """
    Search Taiwan stock/ETF basic info (stock_id, stock_name, industry_category, type) by code or Chinese name.

    Args:
        keyword: Stock code (e.g., "2330", "0050", "2881") or name keyword (e.g., "台積電", "永豐金", "高股息").
    """
    dl = _get_loader()
    df = dl.taiwan_stock_info()
    if df is None or df.empty:
        return {"status": "empty", "data": []}

    kw = keyword.strip().upper()
    mask = (
        df["stock_id"].astype(str).str.upper().str.contains(kw, na=False)
        | df["stock_name"].astype(str).str.upper().str.contains(kw, na=False)
    )
    matched = df[mask].drop_duplicates(subset=["stock_id"])
    return {
        "status": "success",
        "keyword": keyword,
        **_df_to_records(matched, max_rows=30),
    }


@mcp.tool()
def get_taiwan_stock_daily(
    stock_id: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    days_back: int = 60,
    max_rows: int = 100,
) -> dict:
    """
    Fetch daily OHLCV price, trading volume, and spread for a Taiwan stock or ETF via FinMind.

    Args:
        stock_id: Taiwan stock/ETF symbol (e.g., "2330", "0050", "2881").
        start_date: Start date in YYYY-MM-DD format. If omitted, uses days_back from today.
        end_date: End date in YYYY-MM-DD format. Defaults to today (UTC+8).
        days_back: Number of calendar days to look back when start_date is omitted (default 60).
        max_rows: Maximum rows returned (default 100, keeps latest rows).
    """
    default_start, default_end = _default_dates(days_back)
    s_date = start_date or default_start
    e_date = end_date or default_end

    dl = _get_loader()
    df = dl.taiwan_stock_daily(
        stock_id=stock_id.strip(),
        start_date=s_date,
        end_date=e_date,
    )
    return {
        "status": "success",
        "stock_id": stock_id.strip(),
        "start_date": s_date,
        "end_date": e_date,
        **_df_to_records(df, max_rows=max_rows),
    }


@mcp.tool()
def get_taiwan_stock_chips(
    stock_id: str,
    chip_type: str = "institutional",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    days_back: int = 45,
    max_rows: int = 100,
) -> dict:
    """
    Fetch Taiwan stock chip/flow data: Three Major Institutional Investors or Margin Trading & Short Selling.

    Args:
        stock_id: Taiwan stock/ETF symbol (e.g., "2330", "2881", "0050").
        chip_type: "institutional" (三大法人買賣超) or "margin" (融資融券餘額).
        start_date: Start date in YYYY-MM-DD format.
        end_date: End date in YYYY-MM-DD format.
        days_back: Lookback days if start_date is omitted (default 45).
        max_rows: Maximum rows returned (default 100).
    """
    default_start, default_end = _default_dates(days_back)
    s_date = start_date or default_start
    e_date = end_date or default_end

    dl = _get_loader()
    if chip_type == "margin":
        df = dl.taiwan_stock_margin_purchase_short_sale(
            stock_id=stock_id.strip(),
            start_date=s_date,
            end_date=e_date,
        )
    else:
        df = dl.taiwan_stock_institutional_investors(
            stock_id=stock_id.strip(),
            start_date=s_date,
            end_date=e_date,
        )

    return {
        "status": "success",
        "stock_id": stock_id.strip(),
        "chip_type": chip_type,
        "start_date": s_date,
        "end_date": e_date,
        **_df_to_records(df, max_rows=max_rows),
    }


@mcp.tool()
def get_taiwan_stock_fundamentals(
    stock_id: str,
    report_type: str = "month_revenue",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    max_rows: int = 100,
) -> dict:
    """
    Fetch Taiwan stock fundamental data: monthly revenue, dividend history, income statement, balance sheet, or cash flow.

    Args:
        stock_id: Taiwan stock symbol (e.g., "2330", "2881", "2891").
        report_type: One of "month_revenue" (月營收), "dividend" (股利政策), "financial_statement" (綜合損益表), "balance_sheet" (資產負債表), or "cash_flows" (現金流量表).
        start_date: Start date in YYYY-MM-DD format (defaults to ~2 years ago).
        end_date: End date in YYYY-MM-DD format (defaults to today).
        max_rows: Maximum rows returned (default 100).
    """
    default_start, default_end = _default_dates(730)
    s_date = start_date or default_start
    e_date = end_date or default_end

    dl = _get_loader()
    sid = stock_id.strip()

    if report_type == "dividend":
        df = dl.taiwan_stock_dividend(stock_id=sid, start_date=s_date)
    elif report_type == "financial_statement":
        df = dl.taiwan_stock_financial_statement(stock_id=sid, start_date=s_date, end_date=e_date)
    elif report_type == "balance_sheet":
        df = dl.taiwan_stock_balance_sheet(stock_id=sid, start_date=s_date, end_date=e_date)
    elif report_type == "cash_flows":
        df = dl.taiwan_stock_cash_flows_statement(stock_id=sid, start_date=s_date, end_date=e_date)
    else:
        df = dl.taiwan_stock_month_revenue(stock_id=sid, start_date=s_date, end_date=e_date)

    return {
        "status": "success",
        "stock_id": sid,
        "report_type": report_type,
        "start_date": s_date,
        "end_date": e_date,
        **_df_to_records(df, max_rows=max_rows),
    }


@mcp.tool()
def query_finmind_dataset(
    dataset: str,
    data_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    days_back: int = 60,
    max_rows: int = 100,
) -> dict:
    """
    Generic query tool for any FinMind dataset (e.g., TaiwanFuturesDaily, TaiwanOptionDaily, USStockPrice, GoldPrice, CrudeOilPrices, TaiwanStockPER).

    Args:
        dataset: Exact FinMind dataset name (e.g., "TaiwanStockPER", "TaiwanFuturesDaily", "USStockPrice", "GoldPrice").
        data_id: Optional asset/contract ID (e.g., "2330", "TX", "AAPL").
        start_date: Start date in YYYY-MM-DD format.
        end_date: End date in YYYY-MM-DD format.
        days_back: Lookback days when start_date is omitted (default 60).
        max_rows: Maximum rows returned (default 100).
    """
    default_start, default_end = _default_dates(days_back)
    s_date = start_date or default_start
    e_date = end_date or default_end

    dl = _get_loader()
    kwargs = {"dataset": dataset.strip(), "start_date": s_date, "end_date": e_date}
    if data_id and data_id.strip():
        kwargs["data_id"] = data_id.strip()

    df = dl.get_data(**kwargs)
    return {
        "status": "success",
        "dataset": dataset.strip(),
        "data_id": data_id,
        "start_date": s_date,
        "end_date": e_date,
        **_df_to_records(df, max_rows=max_rows),
    }


@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    """Lightweight health endpoint for Render & external keep-alive pings."""
    return JSONResponse({"status": "ok", "service": "FinMind-MCP"})


class BearerAuthMiddleware:
    """Optional Bearer token guard (active only if MCP_AUTH_TOKEN is explicitly set)."""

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
