# Alpha Vantage Streamable HTTP MCP Server

為 `b8801122-wq/alpha_vantage_mcp` 打造的純淨 **Streamable HTTP MCP Server**，免網址查詢參數（`?apikey=`），專為 Gemini 網頁版與 Render 部署設計。

## 內建 6 大美股基本面、技術指標與總經工具

1. **`get_company_overview`**：查詢美股公司基本面、估值倍數（PE、PEG、PB、EV/EBITDA）、EPS、殖利率與 52 週高低點。
2. **`get_earnings_history`**：查詢歷年與近幾季 EPS 實際值 vs 預估值與驚喜百分比（Surprise %）。
3. **`get_stock_daily`**：查詢美股或 ETF 每日開高低收量歷史行情。
4. **`get_macro_indicator`**：查詢美國總體經濟指標（`FEDERAL_FUNDS_RATE` 聯邦基金利率、`CPI` 消費者物價指數、`INFLATION` 通膨率、`TREASURY_YIELD` 美債殖利率、`REAL_GDP`、`UNEMPLOYMENT`、`NONFARM_PAYROLL`）。
5. **`get_technical_indicator`**：查詢技術指標（`RSI`、`SMA`、`EMA`、`MACD`、`BBANDS`、`ADX`、`ATR`）。
6. **`query_alpha_vantage`**：萬用查詢介面，可呼叫 Alpha Vantage 支援的任意函式（如 `NEWS_SENTIMENT` 新聞情緒、`CURRENCY_EXCHANGE_RATE` 匯率、`WTI` 原油等）。

## 部署至 Render 步驟

1. 將本壓縮檔解壓縮後的 4 個檔案上傳至 `b8801122-wq/alpha_vantage_mcp` 根目錄。
2. 前往 Render 點擊 **New +** -> **Web Service**，連結 `b8801122-wq/alpha_vantage_mcp`。
3. 設定 **Build Command** 為 `pip install --upgrade pip && pip install -r requirements.txt`，**Start Command** 為 `uvicorn mcp_server:app --host 0.0.0.0 --port $PORT`。
4. 在 **Environment Variables** 新增 `ALPHA_VANTAGE_API_KEY`（填入你的金鑰）與 `PYTHON_VERSION`（`3.11.9`），點擊 **Deploy Web Service**。
5. 上線後取得純淨端點網址 `https://<你的服務網址>.onrender.com/mcp`，即可直接加入 Gemini 網頁版。
