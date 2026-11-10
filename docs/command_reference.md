# Empirical Alpha Lab - Command Quick Reference
# 量化因子研究平台 - 命令速查手册

This document is the single-source command reference for all common operations
in `empirical-alpha-lab`. Copy-paste these commands directly into your terminal.

本文档是 `empirical-alpha-lab` 所有常用操作的统一命令参考。
可直接复制粘贴到终端执行。

---

## 0. Prerequisites / 环境前提

All commands assume you are in the project root with the virtual environment
activated:

所有命令均假设你已进入项目根目录并激活了虚拟环境：

```bash
cd /srv/projects/empirical-alpha-lab
source .venv/bin/activate
```

---

## 1. Run the Factor Study / 运行因子回测研究

### Core universe (compact, 40 stocks) / 核心股票池（紧凑版，40 只）

```bash
python scripts/run_study.py
```

### Expanded universe (100+ stocks) / 扩展股票池（100+ 只）

```bash
python scripts/run_study.py --universe expanded --output-dir outputs_expanded
```

### Custom symbols / 自定义股票列表

```bash
python scripts/run_study.py --symbols AAPL,MSFT,NVDA,SPY
```

### Custom universe file / 自定义股票文件

```bash
python scripts/run_study.py --universe-file data/universes/expanded_large_cap.txt
```

### Skip ClickHouse, use yfinance only / 跳过 ClickHouse，仅使用 yfinance

```bash
python scripts/run_study.py --no-clickhouse
```

### Fixed date range for reproducibility / 固定日期范围以保证可复现性

```bash
python scripts/run_study.py --start 2015-01-01 --end 2026-06-22 --output-dir outputs_fixed
```

Outputs will be written to `outputs/` (or the directory specified by `--output-dir`).

输出结果将写入 `outputs/` 目录（或 `--output-dir` 指定的目录）。

---

## 2. Run the Interactive Dashboard / 运行交互式看板

### Default port (8050) / 默认端口

```bash
python scripts/run_dashboard.py
```

### Custom port / 自定义端口

```bash
python scripts/run_dashboard.py --port 8089
```

The dashboard will automatically open in your default browser at
`http://localhost:<port>`.

看板会自动在默认浏览器中打开 `http://localhost:<端口号>`。

---

## 3. Run Tests / 运行测试

```bash
pytest
```

Or if `pytest` is not on your PATH:

如果 `pytest` 不在系统 PATH 中：

```bash
.venv/bin/pytest
```

Expected result: `14 passed`.

预期结果：`14 passed`。

---

## 4. Jupyter Notebooks / Jupyter 笔记本

### Start Jupyter / 启动 Jupyter

```bash
jupyter notebook --notebook-dir=notebooks
```

### Available Notebooks / 可用的笔记本

| # | File | Purpose / 用途 |
|---|------|----------------|
| 01 | `01_empirical_alpha_study.ipynb` | End-to-end research overview / 端到端研究概览 |
| 02 | `02_data_universe_pipeline.ipynb` | Data loading & universe design / 数据加载与股票池设计 |
| 03 | `03_signal_engineering_lab.ipynb` | Signal formulas & rank IC / 信号公式与秩 IC |
| 04 | `04_backtest_and_risk_lab.ipynb` | Weights, delay, costs, risk / 权重、延迟、成本、风险 |
| 05 | `05_alpha_research_extensions.ipynb` | Parameter sweeps & extensions / 参数扫描与拓展 |
| 06 | `06_database_connection_practice.ipynb` | **Practice**: ClickHouse connection / **练习**：数据库连接 |
| 07 | `07_data_analysis_practice.ipynb` | **Practice**: Returns & drawdowns / **练习**：收益率与回撤 |

Solutions for notebooks 06 and 07 are in `notebooks/solutions/`.

笔记本 06 和 07 的参考答案在 `notebooks/solutions/` 目录中。

---

## 5. ClickHouse Database Operations / ClickHouse 数据库操作

### Connection Credentials / 连接凭证

| Parameter / 参数 | Value / 值 |
|-------------------|------------|
| Host | `localhost` |
| Port | `8123` |
| User | `default` |
| Password | *(empty string)* / *（空字符串）* |
| Database | `market_data` |
| Table | `market_data.bars_1d` |

### Check service status / 检查服务状态

```bash
systemctl is-active clickhouse-server
```

### Check ClickHouse version / 查看 ClickHouse 版本

```bash
clickhouse-client --query "SELECT version()"
```

### View data summary / 查看数据概况

```bash
clickhouse-client --query "
SELECT source, min(date), max(date), count(), uniqExact(symbol)
FROM market_data.bars_1d
GROUP BY source
FORMAT PrettyCompact
"
```

### Query specific symbol / 查询特定股票

```bash
clickhouse-client --query "
SELECT date, symbol, adj_close, volume
FROM market_data.bars_1d
WHERE symbol = 'AAPL'
ORDER BY date DESC
LIMIT 10
FORMAT PrettyCompact
"
```

### Check latest date in cache / 查看缓存中最新日期

```bash
clickhouse-client --query "SELECT max(date), count() FROM market_data.bars_1d"
```

### Connect from Python / 从 Python 连接

```python
import clickhouse_connect

client = clickhouse_connect.get_client(
    host="localhost",
    port=8123,
    username="default",
    password="",
)
df = client.query_df("SELECT * FROM market_data.bars_1d WHERE symbol = 'AAPL' LIMIT 5")
print(df)
```

---

## 6. Environment & Dependency Management / 环境与依赖管理

### Create virtual environment from scratch / 从零创建虚拟环境

```bash
cd /srv/projects/empirical-alpha-lab
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e ".[dev,notebook]"
```

### Check installed packages / 查看已安装的包

```bash
pip list
```

### Key dependencies / 核心依赖

| Package | Purpose / 用途 |
|---------|----------------|
| `pandas` | Tabular data manipulation / 表格数据处理 |
| `numpy` | Numerical calculations / 数值计算 |
| `scipy` | Statistical functions / 统计函数 |
| `matplotlib` | Static charts / 静态图表 |
| `yfinance` | Public market data API / 公开市场数据 API |
| `clickhouse-connect` | Local database client / 本地数据库客户端 |
| `pytest` | Unit testing / 单元测试 |
| `jupyter` | Interactive notebooks / 交互式笔记本 |

---

## 7. Project Verification Checklist / 项目验证检查清单

Run these commands in order to verify the full project health:

按顺序运行以下命令以验证项目整体健康状态：

```bash
# 1. Activate environment / 激活环境
cd /srv/projects/empirical-alpha-lab
source .venv/bin/activate

# 2. Run tests / 运行测试
pytest -q
# Expected: 14 passed

# 3. Check ClickHouse / 检查 ClickHouse
systemctl is-active clickhouse-server
clickhouse-client --query "SELECT max(date), count() FROM market_data.bars_1d"

# 4. Run core study / 运行核心因子研究
python scripts/run_study.py --output-dir outputs_verify
# Check: outputs_verify/ should contain .csv and .png files

# 5. Run dashboard (manual check) / 运行看板（手动检查）
python scripts/run_dashboard.py --port 8050
# Open http://localhost:8050 in browser, click "Run Backtest Study"
```

---

## 8. Git Operations / Git 操作

```bash
# Check status / 查看状态
git status

# Stage and commit / 暂存并提交
git add -A
git commit -m "your commit message"

# View recent history / 查看最近的提交历史
git log --oneline -10
```
