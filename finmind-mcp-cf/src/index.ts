import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { WebStandardStreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/webStandardStreamableHttp.js";
import { z } from "zod";

export interface Env {
  FINMIND_TOKEN?: string;
}

const FINMIND_API_URL = "https://api.finmindtrade.com/api/v4/data";

/** 取得台灣時間 (UTC+8) 的 YYYY-MM-DD 日期字串 */
function getTaiwanDateStr(daysOffset = 0): string {
  const now = new Date();
  const twTime = new Date(now.getTime() + 8 * 60 * 60 * 1000 + daysOffset * 86400 * 1000);
  return twTime.toISOString().slice(0, 10);
}

/** 呼叫 FinMind v4 REST API */
async function callFinMindApi(
  params: Record<string, string | undefined>,
  token?: string
): Promise<Record<string, unknown>[]> {
  const url = new URL(FINMIND_API_URL);
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, value);
    }
  }
  if (token) {
    url.searchParams.set("token", token);
  }

  const res = await fetch(url.toString(), {
    headers: { "User-Agent": "FinMind-MCP-CF/1.0" },
  });

  if (!res.ok) {
    throw new Error(`FinMind API HTTP ${res.status}: ${await res.text()}`);
  }

  const json = (await res.json()) as {
    status?: number;
    msg?: string;
    data?: Record<string, unknown>[];
  };

  if (json.status !== 200) {
    throw new Error(`FinMind API Error (${json.status}): ${json.msg ?? "Unknown error"}`);
  }

  return Array.isArray(json.data) ? json.data : [];
}

/** 建立並註冊 5 個台股 MCP 工具 */
function createFinMindMcpServer(token?: string): McpServer {
  const server = new McpServer({
    name: "FinMind",
    version: "1.0.0",
  });

  // 1. 搜尋台股/ETF 基本資料
  server.tool(
    "search_taiwan_stock_info",
    'Search Taiwan stock/ETF basic info (stock_id, stock_name, industry_category, type) by code or Chinese name.',
    {
      keyword: z
        .string()
        .describe('Stock code (e.g., "2330", "0050", "2881") or name keyword (e.g., "台積電", "永豐金", "高股息").'),
    },
    async ({ keyword }) => {
      const kw = keyword.trim().toLowerCase();
      const rows = await callFinMindApi({ dataset: "TaiwanStockInfo" }, token);
      const seen = new Set<string>();
      const matched = rows.filter((r) => {
        const id = String(r.stock_id ?? "");
        const name = String(r.stock_name ?? "");
        const cat = String(r.industry_category ?? "");
        if (seen.has(id)) return false;
        const hit =
          id.toLowerCase().includes(kw) ||
          name.toLowerCase().includes(kw) ||
          cat.toLowerCase().includes(kw);
        if (hit) seen.add(id);
        return hit;
      });

      return {
        content: [
          {
            type: "text",
            text: JSON.stringify({ count: matched.length, results: matched.slice(0, 50) }, null, 2),
          },
        ],
      };
    }
  );

  // 2. 取得台股日K價量行情
  server.tool(
    "get_taiwan_stock_daily",
    "Fetch daily OHLCV price, trading volume, and spread for a Taiwan stock or ETF via FinMind.",
    {
      stock_id: z.string().describe('Taiwan stock/ETF symbol (e.g., "2330", "0050", "2881").'),
      start_date: z.string().nullable().optional().describe("Start date in YYYY-MM-DD format."),
      end_date: z.string().nullable().optional().describe("End date in YYYY-MM-DD format. Defaults to today (UTC+8)."),
      days_back: z.number().int().default(60).describe("Calendar days to look back when start_date is omitted."),
      max_rows: z.number().int().default(100).describe("Maximum rows returned (keeps latest rows)."),
    },
    async ({ stock_id, start_date, end_date, days_back, max_rows }) => {
      const finalEnd = end_date || getTaiwanDateStr(0);
      const finalStart = start_date || getTaiwanDateStr(-days_back);
      const rows = await callFinMindApi(
        {
          dataset: "TaiwanStockPrice",
          data_id: stock_id.trim(),
          start_date: finalStart,
          end_date: finalEnd,
        },
        token
      );
      const sliced = rows.slice(-max_rows);
      return {
        content: [
          {
            type: "text",
            text: JSON.stringify(
              { stock_id, start_date: finalStart, end_date: finalEnd, count: sliced.length, data: sliced },
              null,
              2
            ),
          },
        ],
      };
    }
  );

  // 3. 取得三大法人買賣超 / 融資融券餘額
  server.tool(
    "get_taiwan_stock_chips",
    "Fetch Taiwan stock chip/flow data: Three Major Institutional Investors or Margin Trading & Short Selling.",
    {
      stock_id: z.string().describe('Taiwan stock/ETF symbol (e.g., "2330", "2881", "0050").'),
      chip_type: z
        .enum(["institutional", "margin"])
        .default("institutional")
        .describe('"institutional" (三大法人買賣超) or "margin" (融資融券餘額).'),
      start_date: z.string().nullable().optional().describe("Start date in YYYY-MM-DD format."),
      end_date: z.string().nullable().optional().describe("End date in YYYY-MM-DD format."),
      days_back: z.number().int().default(45).describe("Lookback days if start_date is omitted."),
      max_rows: z.number().int().default(100).describe("Maximum rows returned."),
    },
    async ({ stock_id, chip_type, start_date, end_date, days_back, max_rows }) => {
      const dataset =
        chip_type === "margin"
          ? "TaiwanStockMarginPurchaseShortSale"
          : "TaiwanStockInstitutionalInvestorsBuySell";
      const finalEnd = end_date || getTaiwanDateStr(0);
      const finalStart = start_date || getTaiwanDateStr(-days_back);

      const rows = await callFinMindApi(
        {
          dataset,
          data_id: stock_id.trim(),
          start_date: finalStart,
          end_date: finalEnd,
        },
        token
      );
      const sliced = rows.slice(-max_rows);
      return {
        content: [
          {
            type: "text",
            text: JSON.stringify(
              { stock_id, chip_type, dataset, count: sliced.length, data: sliced },
              null,
              2
            ),
          },
        ],
      };
    }
  );

  // 4. 取得基本面財報 / 月營收 / 股利政策
  server.tool(
    "get_taiwan_stock_fundamentals",
    "Fetch Taiwan stock fundamental data: monthly revenue, dividend history, income statement, balance sheet, or cash flow.",
    {
      stock_id: z.string().describe('Taiwan stock symbol (e.g., "2330", "2881", "2891").'),
      report_type: z
        .enum(["month_revenue", "dividend", "financial_statement", "balance_sheet", "cash_flows"])
        .default("month_revenue")
        .describe("Fundamental report type."),
      start_date: z.string().nullable().optional().describe("Start date in YYYY-MM-DD format (defaults to ~2 years ago)."),
      end_date: z.string().nullable().optional().describe("End date in YYYY-MM-DD format."),
      max_rows: z.number().int().default(100).describe("Maximum rows returned."),
    },
    async ({ stock_id, report_type, start_date, end_date, max_rows }) => {
      const datasetMap: Record<string, string> = {
        month_revenue: "TaiwanStockMonthRevenue",
        dividend: "TaiwanStockDividend",
        financial_statement: "TaiwanStockFinancialStatements",
        balance_sheet: "TaiwanStockBalanceSheet",
        cash_flows: "TaiwanStockCashFlowsStatement",
      };
      const dataset = datasetMap[report_type] ?? "TaiwanStockMonthRevenue";
      const finalEnd = end_date || getTaiwanDateStr(0);
      const finalStart = start_date || getTaiwanDateStr(-730);

      const rows = await callFinMindApi(
        {
          dataset,
          data_id: stock_id.trim(),
          start_date: finalStart,
          end_date: finalEnd,
        },
        token
      );
      const sliced = rows.slice(-max_rows);
      return {
        content: [
          {
            type: "text",
            text: JSON.stringify(
              { stock_id, report_type, dataset, count: sliced.length, data: sliced },
              null,
              2
            ),
          },
        ],
      };
    }
  );

  // 5. 通用 FinMind 資料集查詢（支援期貨、選擇權、美股、黃金、原油、PER 等）
  server.tool(
    "query_finmind_dataset",
    'Generic query tool for any FinMind dataset (e.g., TaiwanFuturesDaily, TaiwanOptionDaily, USStockPrice, GoldPrice, CrudeOilPrices, TaiwanStockPER).',
    {
      dataset: z.string().describe('Exact FinMind dataset name (e.g., "TaiwanStockPER", "TaiwanFuturesDaily", "USStockPrice").'),
      data_id: z.string().nullable().optional().describe('Optional asset/contract ID (e.g., "2330", "TX", "AAPL").'),
      start_date: z.string().nullable().optional().describe("Start date in YYYY-MM-DD format."),
      end_date: z.string().nullable().optional().describe("End date in YYYY-MM-DD format."),
      days_back: z.number().int().default(60).describe("Lookback days when start_date is omitted."),
      max_rows: z.number().int().default(100).describe("Maximum rows returned."),
    },
    async ({ dataset, data_id, start_date, end_date, days_back, max_rows }) => {
      const finalEnd = end_date || getTaiwanDateStr(0);
      const finalStart = start_date || getTaiwanDateStr(-days_back);

      const rows = await callFinMindApi(
        {
          dataset: dataset.trim(),
          data_id: data_id?.trim(),
          start_date: finalStart,
          end_date: finalEnd,
        },
        token
      );
      const sliced = rows.slice(-max_rows);
      return {
        content: [
          {
            type: "text",
            text: JSON.stringify(
              { dataset, data_id: data_id ?? null, count: sliced.length, data: sliced },
              null,
              2
            ),
          },
        ],
      };
    }
  );

  return server;
}

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, mcp-session-id, mcp-protocol-version",
  "Access-Control-Expose-Headers": "mcp-session-id",
};

function withCors(response: Response): Response {
  const newHeaders = new Headers(response.headers);
  for (const [k, v] of Object.entries(CORS_HEADERS)) {
    newHeaders.set(k, v);
  }
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers: newHeaders,
  });
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    // 處理 CORS 預檢請求
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    // 健康檢查端點
    if (url.pathname === "/healthz" || url.pathname === "/") {
      return withCors(
        new Response(
          JSON.stringify({
            status: "ok",
            service: "finmind-mcp-cf",
            hasToken: Boolean(env.FINMIND_TOKEN),
            endpoint: "/mcp",
          }),
          { headers: { "Content-Type": "application/json" } }
        )
      );
    }

    // MCP Streamable HTTP 端點（無狀態模式，確保多節點不掉線）
    if (url.pathname === "/mcp") {
      const server = createFinMindMcpServer(env.FINMIND_TOKEN);
      const transport = new WebStandardStreamableHTTPServerTransport({
        sessionIdGenerator: undefined,
      });

      await server.connect(transport);
      const response = await transport.handleRequest(request);
      return withCors(response);
    }

    return withCors(new Response("Not Found", { status: 404 }));
  },
};
