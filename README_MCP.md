# FinMind Streamable HTTP MCP Server

為 `b8801122-wq/FinMind` 打造的標準 **Streamable HTTP MCP Server**，專為 Gemini 自訂連接器與 Render 雲端部署設計。

## 內建 5 大台股與金融數據工具

1. **`search_taiwan_stock_info`**：依股票代號或中文關鍵字查詢台股／ETF 基本資料與產業別。
2. **`get_taiwan_stock_daily`**：查詢台股／ETF 每日開高低收價、成交量與漲跌價差。
3. **`get_taiwan_stock_chips`**：查詢三大法人買賣超（`institutional`）與融資融券餘額（`margin`）。
4. **`get_taiwan_stock_fundamentals`**：查詢月營收（`month_revenue`）、股利政策（`dividend`）、綜合損益表（`financial_statement`）、資產負債表（`balance_sheet`）與現金流量表（`cash_flows`）。
5. **`query_finmind_dataset`**：萬用資料集查詢介面，可存取 FinMind 支援的任意資料表（如 `TaiwanStockPER` 本益比／殖利率、`TaiwanFuturesDaily` 期貨、`USStockPrice` 美股、`GoldPrice` 黃金等）。

## 部署至 Render 步驟

1. 將本壓縮檔內的 4 個檔案（`mcp_server.py`、`requirements.txt`、`render.yaml`、`README_MCP.md`）上傳至 `b8801122-wq/FinMind` 根目錄。
2. 前往 Render Dashboard 點擊 **New +** -> **Blueprint**，連結 `b8801122-wq/FinMind` 並點擊 **Deploy Blueprint**。
3. 部署完成後，直接取得公開 MCP Server 端點位址（預設已關閉強制 Token 驗證，可直接連線）：
   `https://finmind-mcp.onrender.com/mcp`
4. （選配）若你有註冊 FinMind 帳號並取得 API Token，可在 Render 的 **Environment** 分頁新增 `FINMIND_API_TOKEN` 提高每小時查詢額度。
5. （選配）在 [cron-job.org](https://cron-job.org/) 設定每 10 分鐘呼叫 `https://finmind-mcp.onrender.com/health` 防止免費版休眠。
