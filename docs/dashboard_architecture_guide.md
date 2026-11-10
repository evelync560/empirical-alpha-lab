# Quant Dashboard Architecture & Guide / 量化看板架构与开发指南

This document provides a step-by-step architectural breakdown of the interactive Quant Dashboard. It serves as a comprehensive reference guide for junior quantitative researchers and web developers.

本文档对交互式量化看板进行了逐步的架构分解，为初级量化研究员与前端开发人员提供完整的参考指南。

---

## 1. System Overview & Architecture / 系统概览与架构

The dashboard uses a lightweight, client-server architecture with **zero external Python dependencies**. It relies entirely on Python's built-in libraries for the backend server and public CDNs for the frontend assets.

该看板采用轻量级客户端-服务器（C/S）架构，**不依赖任何外部 Python 第三方库**。后端完全基于 Python 内置库实现，前端依赖公共 CDN 资源。

```mermaid
graph TD
    subgraph Frontend [Client Browser / 前端浏览器]
        UI[HTML5 UI Layout / HTML5 布局]
        CSS[Vanilla CSS Styles / 原生 CSS 样式]
        JS[Javascript Controller / JS 控制器]
        Apex[ApexCharts Engine / 图表引擎]
    end

    subgraph Backend [Python Server / Python 后端服务器]
        SRV[HTTP Web Server / HTTP 网页服务器]
        API[API Router / 接口路由]
        PIPE[Backtest Pipeline / 回测流水线]
    end

    subgraph Data [Data Tier / 数据层]
        CH[(ClickHouse Server / 本地数据库)]
        YF[(yfinance API / 雅虎财经 API)]
    end

    JS -- "fetch(params)" --> API
    API -- "load_price_data()" --> PIPE
    PIPE -- "SQL / API Query" --> Data
    PIPE -- "Compute returns/metrics" --> API
    API -- "JSON response" --> JS
    JS -- "Update series" --> Apex
```

---

## 2. Backend Server Architecture / 后端服务器架构

File: [scripts/run_dashboard.py](file:///srv/projects/empirical-alpha-lab/scripts/run_dashboard.py)

The backend is built around Python's standard library `http.server.HTTPServer` and `BaseHTTPRequestHandler`. It performs three core tasks:
1. **Static Files Server**: Delivers the HTML, CSS, and JS files from the `src/empirical_alpha_lab/dashboard/` directory.
2. **API Endpoint Router**: Routes queries to relevant analytical pipelines.
3. **Backtest Orchestrator**: Collects front-end parameters, pulls data, calculates signals, executes vector backtests, and structures the response.

后端围绕 Python 标准库 `http.server.HTTPServer` 和 `BaseHTTPRequestHandler` 构建，执行三大核心任务：
1. **静态网页服务**：分发 `src/empirical_alpha_lab/dashboard/` 目录中的 HTML、CSS 和 JS 文件。
2. **API 接口路由**：将前端请求分发到相应的分析流水线。
3. **回测编排器**：收集前端参数，读取数据，计算信号，执行向量化回测，并构建响应。

### Key Backend Components / 后端关键组件：

- **`do_GET(self)`**: Parses the path and query parameters using `urllib.parse`.
  - **`/api/universes`**: Returns lists of tickers in JSON format.
  - **`/api/run_backtest`**: Executes factor backtests dynamically based on user parameters (`universe`, `start`, `end`, `cost_bps`, `quantile`, `min_names`, `no_clickhouse`).
  - **Static routing**: Maps the path (e.g. `/styles.css`) to the local project workspace and sets the correct MIME type (e.g., `text/css`).
  
- **`do_GET(self)`**：使用 `urllib.parse` 解析路径和查询参数。
  - **`/api/universes`**：以 JSON 格式返回预设的股票池列表。
  - **`/api/run_backtest`**：根据前端用户参数（股票池、起始时间、结束时间、交易摩擦、分位数、最小持仓、禁用 ClickHouse 等）动态运行因子回测。
  - **静态路由**：将请求路径（如 `/styles.css`）映射到本地项目目录，并设置正确的 MIME 类型（如 `text/css`）。

---

## 3. Frontend Client Architecture / 前端客户端架构

The client uses standard web technologies to render a premium, interactive user experience:
- **Structure**: [index.html](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/dashboard/index.html) - Semantic HTML5 layouts, sidebar forms, grid containers.
- **Styling**: [styles.css](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/dashboard/styles.css) - Vanilla CSS with custom design tokens, dark theme, responsive grids, hover animations, glassmorphism, and color-scaled cells.
- **Logic**: [app.js](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/dashboard/app.js) - Listens to form events, triggers backend fetch requests, processes JSON data, and controls the chart displays.

前端采用标准 Web 技术来渲染优质的交互式用户体验：
- **结构**：[index.html](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/dashboard/index.html) - 语义化 HTML5 布局、侧边栏表单、网格容器。
- **样式**：[styles.css](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/dashboard/styles.css) - 原生 CSS，包含自定义设计变量、暗黑主题、响应式网格、悬停动画、毛玻璃效果和渐变色单元格。
- **逻辑**：[app.js](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/dashboard/app.js) - 监听表单事件、触发后端 fetch 请求、处理 JSON 数据并控制图表绘制。

---

## 4. Step-by-Step Implementation Guide / 逐步开发指南

### Step 1: Setting up the HTTP Server / 第一步：构建 HTTP 服务
We subclass `BaseHTTPRequestHandler` to intercept GET requests and handle directory traversal protection to keep the workspace secure.
我们继承 `BaseHTTPRequestHandler` 来拦截 GET 请求，并处理目录遍历防护以保证工作区安全。
```python
class DashboardHTTPRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        # Route to API or Serve Files / 路由到 API 或分发静态文件
```

### Step 2: Parsing & Executing Backtests / 第二步：解析与执行回测
The server reads parameters from `urllib.parse.parse_qs`. Tickers are queried and resolved. If local ClickHouse cache is enabled, it pulls the polygon or yfinance database tables. If ClickHouse fails or is disabled via frontend checkboxes, it falls back to download them using `yfinance`.
服务器通过 `urllib.parse.parse_qs` 读取参数并解析股票池。如果启用了本地 ClickHouse 缓存，它将查询本地数据库；如果失败或在前端勾选了禁用 ClickHouse，则回退到通过 `yfinance` 下载。
```python
# Convert signals to returns and compute cumulative curves / 将信号转换为收益率并计算累计曲线
for r in all_results:
    ret_series = r.returns.reindex(data.prices.index).fillna(0.0)
    cum_ret = (1.0 + ret_series).cumprod()
    # Compute drawdowns / 计算回撤
    running_max = cum_ret.cummax()
    dd = cum_ret / running_max - 1.0
```

### Step 3: Frontend Layout and CDN imports / 第三步：前端布局与 CDN 导入
In [index.html](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/dashboard/index.html), we link Outfit/Inter font weights, FontAwesome icons, and the ApexCharts javascript library.
在 [index.html](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/dashboard/index.html) 中，我们导入了 Outfit/Inter 字体、FontAwesome 图标，以及 ApexCharts 绘图库。
```html
<script src="https://cdn.jsdelivr.net/npm/apexcharts"></script>
<link rel="stylesheet" href="styles.css">
```

### Step 4: Premium CSS Styling / 第四步：优质 CSS 样式设计
To achieve a state-of-the-art visual style, we define a dark-mode theme using CSS custom properties (variables), backdrop filters, and subtle border glows.
为了实现前沿的视觉风格，我们使用 CSS 自定义属性（变量）、背景滤镜（毛玻璃）和微弱的边框发光来定义暗黑主题。
```css
.glass {
    background-color: rgba(22, 30, 49, 0.65);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(255, 255, 255, 0.08);
}
```
We also define gradient heatmap cell classes for the calendar returns table:
我们还为日历收益表定义了渐变色单元格样式：
```css
.ret-pos-4 { background-color: rgba(52, 211, 153, 0.35); color: #fff; }
.ret-neg-4 { background-color: rgba(248, 113, 113, 0.35); color: #fff; }
```

### Step 5: JavaScript API Integration & Rendering / 第五步：JavaScript 接口联调与渲染
In [app.js](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/dashboard/app.js), we fetch from `/api/run_backtest`, update the top headline stats cards, and build or update ApexCharts instances.
在 [app.js](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/dashboard/app.js) 中，我们请求 `/api/run_backtest`，更新顶部核心指标卡片，并渲染或更新 ApexCharts 实例。
```javascript
const response = await fetch(url);
const data = await response.json();
// update charts / 更新图表
equityChart.updateOptions({ series: newSeries });
```

---

## 5. Architectural Discussion Prompts / 架构思考与讨论

For onboarding colleagues and research interns, these questions help bridge technical implementation and quantitative design:
对于新入职的同事和研究实习生，以下问题有助于将技术实现与量化设计相结合：

1. **Vectorized vs. Event-Driven Backtests / 向量化回测与事件驱动回测**: 
   The backtester in `backtest.py` is vectorized (runs simultaneously across Pandas matrices). What are its benefits (speed, simplicity) and limitations (no order queue modeling, assumptions on fill prices)?
   `backtest.py` 中的回测器是向量化的（在 Pandas 矩阵上同步运行）。它的优势（速度、简洁性）和局限性（无法模拟订单队列、对成交价有假设）是什么？

2. **Data Caching & Snapping / 数据缓存与快照**:
   How does the ClickHouse `ReplacingMergeTree` table engine handle updates compared to standard relational databases? Why is freezing dataset snapshots important in academic research?
   与标准关系型数据库相比，ClickHouse 的 `ReplacingMergeTree` 表引擎如何处理更新？为什么在学术研究中冻结数据快照非常重要？
