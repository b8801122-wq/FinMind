# FinMind Streamable HTTP MCP Server

為 `b8801122-wq/FinMind` 打造的標準 **Streamable HTTP MCP Server**，專為 Gemini 自訂連接器與 Render 雲端部署設計。

## 內建 5 大台股與金融數據工具

1. **`search_taiwan_stock_info`**：依股票代號或中文關鍵字查詢台股／ETF 基本資料與產業別。
2. **`get_taiwan_stock_daily`**：查詢台股／ETF 每日開高低收價、成交量與漲跌價差。
3. **`get_taiwan_stock_chips`**：查詢三大法人買賣超（`institutional`）與融資融券餘額（`margin`）。
4. **`get_taiwan_stock_fundamentals`**：查詢月營收（`month_revenue`）、股利政策（`dividend`）、綜合損益表（`financial_statement`）、資產負債表（`balance_sheet`）與現金流量表（`cash_flows`）。
5. **`query_finmind_dataset`**：萬用資料集查詢介面，可存取 FinMind 支援的任意資料表（如 `TaiwanStockPER` 本益比／殖利率、`TaiwanFuturesDaily` 期貨、`USStockPrice` 美股、`GoldPrice` 黃金等）。
