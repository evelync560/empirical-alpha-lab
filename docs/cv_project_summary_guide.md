# CV Project Summary Guide: Empirical Alpha Lab
# 简历项目总结与求职指南：量化因子研究平台

This document provides guidelines on how a Junior Quantitative Researcher or Quantitative Research Intern can present their work on `empirical-alpha-lab` on their CV. It is tailored for two distinct career paths: **Academic Research/Research Assistant (RA) roles** and **Hedge Fund/Quantitative Trading Internships**.

本文档为初级量化研究员或量化研究实习生提供如何将 `empirical-alpha-lab` 写入简历的指南，分别针对两条不同的职业路线进行定制：**学术研究/助研（RA）岗位** 以及 **对冲基金/量化交易实习**。

---

## 1. Professional Title & Overview / 项目概览与专业定位

Instead of describing this as an "undergraduate class homework," frame this as an **Empirical Asset Pricing Research Project** or a **Quantitative Factor Backtesting Platform**.

不要将该项目描述为“本科生课程作业”，而应将其定位为**资产定价实证研究项目**或**量化因子回测平台**。

---

## 2. Path A: Academic Research & RA Roles / 路线 A：学术研究与助研岗位

Academic recruiters and professors value **hypothesis-driven research, methodological rigor, familiarity with classic literature, and honest interpretations of statistical significance (including null results)**.

学术招聘人员与教授看重的是**以假设为驱动的研究方法、严谨的实证设计、对经典文献的熟悉度，以及对统计显著性的客观解读（包括对“无显著性结果/负结果”的诚实对待）**。

### Suggested CV Bullets / 简历推荐内容：

- **Hypothesis-Driven Factor Design**: Implemented and evaluated a suite of systematic equity strategies (cross-sectional momentum, vol-adjusted momentum, short-term reversal, low-volatility, and trailing dividend value proxies) across a liquid US large-cap universe.
  - **因子假说设计**：在美股流动性大盘股池中实现并评估了一套系统性权益策略（横截面动量、波动率调整动量、短期反转、低波动及分红价值代理因子）。
- **Classic Literature Replication**: Grounded factor construction in academic frameworks, replicate Jegadeesh & Titman return-continuation momentum alongside defensive low-volatility pricing anomalies.
  - **经典文献复制**：基于学术框架构建因子，复现了 Jegadeesh & Titman 收益率持续性动量效应，以及防御型低波动资产定价异常现象。
- **Information Coefficient Diagnostics**: Implemented cross-sectional Spearman Rank Information Coefficient (Rank IC) and rolling t-statistics to diagnose predictive decay over a 21-day horizon.
  - **信息系数（IC）诊断**：实现了横截面 Spearman 秩信息系数（Rank IC）与滚动 t 统计量计算，用以诊断因子在 21 天持有期内的预测衰减特征。
- **Academic Rigor & Limitations**: Handled vector matrix alignment to eliminate look-ahead bias (implemented a 1-day trade execution lag); discussed selection and survivorship bias limitations inherent in large-cap stock universes.
  - **学术严谨性与局限性**：处理向量矩阵对齐以消除前瞻偏差（实现 1 天的交易执行滞后）；客观论证了在大盘股样本池中固有的选择偏差与存活偏差等学术局限性。

---

## 3. Path B: Hedge Fund & Quant Trading Internships / 路线 B：对冲基金与量化交易实习

Industry practitioners value **practical programming skills, realistic backtesting constraints (costs, delay), database engineering, portfolio blending, and interactive visualization**.

业界量化研究员与交易员看重的是**实际编程能力、符合现实的回测约束条件（摩擦成本、执行滞后）、数据库工程、组合构建与融合，以及交互式可视化能力**。

### Suggested CV Bullets / 简历推荐内容：

- **Quantitative Backtest Engine**: Co-developed a vectorized multi-factor backtesting library in Python (Pandas/NumPy) supporting monthly rebalancing of long-short quantile portfolios and daily time-series managed futures trend-following strategies.
  - **量化回测引擎**：联合开发了基于 Python (Pandas/NumPy) 的向量化多因子回测库，支持横截面长短多空分位数组合的月度调仓，以及每日时间序列的管理期货（CTA）趋势跟踪策略。
- **Database & Data Pipeline Engineering**: Designed a dual-source market data loading pipeline linking a local **ClickHouse** DBMS (`ReplacingMergeTree` engine) with `yfinance` API failovers, incorporating automated data cleaning and missing-data coverage checks.
  - **数据库与数据流水线工程**：设计了双源市场数据加载流水线，将本地 **ClickHouse** 数据库（`ReplacingMergeTree` 引擎）与 `yfinance` 备用 API 相结合，包含自动数据清洗与缺失值覆盖率检查。
- **Portfolio Blending & Optimization**: Implemented diversified multi-alpha portfolio overlays blending directional managed futures and market-neutral factors, optimizing risk-adjusted performance from Sharpe 0.17 (standalone momentum) to Sharpe 1.17 (trend-following combo).
  - **组合融合与优化**：实现了混合方向型管理期货趋势与市场中性因子的多元化多阿尔法组合，使风险调整后表现从 Sharpe 0.17（单一动量）优化至 Sharpe 1.17（动量与趋势混合策略）。
- **Interactive Visualization App**: Designed and built a zero-dependency interactive research dashboard using Python (`http.server` REST API) and Javascript (ApexCharts) enabling portfolio parameters analysis (transaction costs, quantiles, dates) in real-time.
  - **交互式可视化应用**：使用 Python（`http.server` REST 接口）与 Javascript（ApexCharts）设计并构建了零依赖的交互式研究看版，可实现回测参数（交易摩擦、分位数、日期）的实时分析。

---

## 4. Technical Stack CV Format / 简历技术栈书写格式

```text
Languages & Databases: Python (Pandas, NumPy, SciPy), SQL, HTML5/CSS3, JavaScript (ES6)
Quantitative Software: ClickHouse Connect, yfinance, Pytest, Jupyter, ApexCharts, Matplotlib
Systems: Linux, Git, REST APIs
```

---

## 5. Typical Interview Discussion Topics / 面试核心提问与应对指南

### 1. "Why did your low-volatility and value factors perform poorly?" / “为什么你的低波动和价值因子表现不佳？”
* **Answer**: "The value proxy was simplified to trailing dividend yield rather than a full Fama-French book-to-market ratio. The low-volatility portfolio suffered because in our backtest period (2015-2026), mega-cap growth stocks (which often exhibit high realized volatility) dominated the market. This highlights the importance of discussing empirical results honestly without overfitting factor models."
* **回答**：“该价值因子被简化为了红利收益率，而非完整的 Fama-French 账面市值比。低波动因子表现受限是因为在回测区间内（2015-2026年），高波动的科技巨头成长股主导了市场。这也体现了客观面对实证结果、避免因子模型过度拟合的重要性。”

### 2. "How did you prevent look-ahead bias in the backtester?" / “你是如何在回测中防止前瞻偏差的？”
* **Answer**: "Signals are calculated using prices at day $t$, which are mapped to target portfolio weights. These weights are then shifted forward by one day (`.shift(1)`) so that PnL is measured using the daily returns of day $t+1$. This simulates observing the market close on day $t$ and entering the trade at the next open."
* **回答**：“信号是根据第 $t$ 天的收盘价计算的，并在当天映射为目标投资组合权重。随后，我们将这些权重向前移动一天（`.shift(1)`），从而使用第 $t+1$ 天的日收益率来计算损益。这模拟了在第 $t$ 天收盘时观察市场并在下一个交易日开盘进场交易的真实情况。”

### 3. "Why choose ClickHouse for local caching?" / “为什么选择 ClickHouse 存储本地缓存？”
* **Answer**: "For time-series price bars, ClickHouse's columnar storage and vector query execution are significantly faster than standard row-oriented databases. The use of `ReplacingMergeTree` ordered by `(symbol, date)` matches our vector loading alignment patterns perfectly, reducing disk I/O when retrieving wide price matrices."
* **回答**：“对于时间序列的 K 线数据，ClickHouse 的列式存储和向量化查询执行速度明显快于传统的行式数据库。采用按 `(symbol, date)` 排序的 `ReplacingMergeTree` 引擎完全契合我们的向量化数据加载对齐模式，在提取宽表价格矩阵时大幅减少了磁盘 I/O。”
