# Signal Design & Portfolio Construction FAQ
# 信号设计与组合构建常见问题

This document answers common questions about how our factor signals work,
why they rank stocks in different directions, and how we combine them into
multi-strategy portfolios.

本文档回答了因子信号如何运作、为什么不同信号的排序方向不同、以及我们如何将它们组合为多策略投资组合等常见问题。

multi signal mid frequency systematic trading (multi strategy)
EW: equal weighted
worldquant

(volatility targeting/neutrolization)

strat1 = k1 * vol + idio1
start2 = k2 * vol + idio2
strat3 = k3 * vol + idio3

vol: long low vol, short high vol

strat1
long 0.6 AAPL
long 0.4 MSFT

vol
long 0.1 AAPL
long 0.2 MSFT

strat1
long 0.5 AAPL
long 0.2 MSFT


rank => alocation
normalization

rank
1
2
3

1. demean
2. divided by std


rank
-1
0
1
---

## Question 1: What is the reversal signal and what is its logic?
## 问题一：反转信号的逻辑是什么？

### The Economic Intuition / 经济直觉

Short-term reversal is based on an empirical observation: stocks that **lost the
most** over the past month tend to **bounce back** (mean-revert) over the
following month. Conversely, stocks that gained the most in the past month tend
to give back some of those gains. This pattern is well-documented in academic
finance (Jegadeesh 1990, Lehmann 1990).

短期反转基于一个经典的实证发现：过去一个月**跌幅最大**的股票，在接下来的一个月里往往会**反弹回升**（均值回归）。反过来，涨幅最大的股票则可能回调。这一现象在学术金融文献中已被充分验证（Jegadeesh 1990，Lehmann 1990）。

The idea is that short-term price moves sometimes overshoot due to liquidity
shocks, overreaction, or forced selling, and the market corrects within weeks.

其背后的逻辑是：短期价格波动有时会因流动性冲击、市场过度反应或被迫平仓而过度偏离，市场通常会在数周内进行修正。

### The Code / 代码实现

From [factors.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/factors.py#L50-L59):

```python
def compute_short_term_reversal_signal(prices, lookback_days=21):
    recent_return = prices / prices.shift(lookback_days) - 1.0
    return -recent_return
```

Step by step / 逐步分解：

1. **`prices / prices.shift(21) - 1.0`** — Calculate each stock's return over
   the past 21 trading days (~1 month). For example, if AAPL went from \$150 to
   \$165, the return is `165/150 - 1 = +10%`.

   **计算每只股票过去 21 个交易日（约 1 个月）的收益率。** 例如，如果 AAPL 从 \$150 涨到 \$165，收益率为 `165/150 - 1 = +10%`。

2. **`return -recent_return`** — We **negate** the return. That +10% winner
   becomes -10% in signal space, and a -8% loser becomes +8%. This flips the
   ranking so that **recent losers get the highest signal values**.

   **取反。** +10% 的赢家在信号空间中变成 -10%，而 -8% 的输家变成 +8%。这样翻转排序后，**近期亏损最多的股票获得最高的信号值**。

### Why negate? / 为什么要取反？

Because our backtester always **buys the top-ranked stocks and shorts the
bottom-ranked stocks** (see Question 2 below). By negating, we ensure the
backtester buys recent losers (betting on a bounce) and shorts recent winners
(betting on a pullback).

因为我们的回测引擎始终是**买入排名最高的股票、做空排名最低的股票**（见下文问题二）。通过取反操作，我们确保回测引擎买入近期的输家（押注反弹）、做空近期的赢家（押注回调）。

---

## Question 2: Signals rank stocks in different directions — how does that work?
## 问题二：不同信号的排序方向不同，这是如何处理的？

### The Design Principle: "Higher = Better" / 设计原则："数值越高 = 越应该买入"

Every signal function in this project is written so that **a higher output value
means the stock is more attractive to buy**. This is a critical convention that
makes our backtester simple and universal.

本项目中的每个信号函数都遵循一个统一约定：**输出值越高，代表该股票越值得买入。** 这一关键设计使得回测引擎可以简单且通用地处理所有信号。

Here is how each signal achieves this:

下表展示了每个信号如何实现这一约定：

| Signal / 信号 | Raw Metric / 原始指标 | Transformation / 变换 | Result / 结果 |
|---|---|---|---|
| **Momentum 动量** | 12-month return (skip 1 month) | None, return directly | Winners rank highest / 赢家排名最高 |
| **Vol-Adj Momentum 波动率调整动量** | Momentum ÷ realized vol | None, return directly | High risk-adjusted winners rank highest / 高风险调整收益排名最高 |
| **Short-Term Reversal 短期反转** | 1-month return | **Negate** (`-return`) | **Losers** rank highest / **输家**排名最高 |
| **Low Volatility 低波动** | Realized volatility | **Negate** (`-vol`) | **Calm** stocks rank highest / **低波动**股票排名最高 |
| **Value (Div Yield) 价值（分红收益率）** | Trailing dividend yield | None, return directly | High-yield stocks rank highest / 高分红股票排名最高 |

The **negation trick** is the key insight: for reversal, we want losers to rank
high, so we flip the sign. For low-volatility, we want calm stocks to rank high,
so we flip the sign of volatility.

**取反技巧**是核心要点：对于反转信号，我们希望输家排名靠前，所以翻转符号；对于低波动信号，我们希望波动小的股票排名靠前，所以翻转波动率的符号。

### How the Backtester Uses These Rankings / 回测引擎如何使用这些排名

From [backtest.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/backtest.py#L32-L52), the `long_short_weights` function:

```python
clean = signal.dropna().sort_values()    # Sort ascending / 升序排列
shorts = clean.iloc[:n_side].index       # Bottom 20% → SHORT / 最低20% → 做空
longs  = clean.iloc[-n_side:].index      # Top 20% → LONG / 最高20% → 做多
```

On every monthly rebalance date, the backtester:

在每个月度调仓日，回测引擎会：

1. Take the signal values for all stocks on that day.
   取当天所有股票的信号值。
2. Sort them from smallest to largest.
   从小到大排序。
3. **Short** the bottom 20% (lowest signal values).
   **做空**信号值最低的 20%。
4. **Long** the top 20% (highest signal values).
   **做多**信号值最高的 20%。
5. Equal-weight within each side.
   每一边都等权重分配。

Because all signals are pre-aligned to "higher = better," this single sorting
rule works correctly for every strategy — momentum, reversal, volatility, value,
all of them.

因为所有信号都预先对齐到"越高越好"的约定，这一排序规则对所有策略——动量、反转、波动率、价值——都适用。

### A Concrete Example / 一个具体例子

Imagine 5 stocks with these 1-month returns on a given day:

假设某天 5 只股票的近一个月收益率如下：

| Stock / 股票 | 1-Month Return | Momentum Signal | Reversal Signal (`-return`) |
|---|---|---|---|
| AAPL | +12% | +0.12 (high rank) | **-0.12** (low rank) |
| MSFT | +5% | +0.05 | -0.05 |
| GOOGL | -2% | -0.02 | +0.02 |
| NVDA | -8% | -0.08 | **+0.08** (high rank) |
| META | -15% | -0.15 (low rank) | **+0.15** (highest rank) |

- **Momentum strategy**: Longs AAPL (biggest winner), shorts META (biggest loser).
  **动量策略**：做多 AAPL（最大赢家），做空 META（最大输家）。
- **Reversal strategy**: Longs META (biggest loser → highest reversal signal), shorts AAPL.
  **反转策略**：做多 META（最大输家 → 反转信号最高），做空 AAPL。

They are **opposite bets**. This is exactly the academic design: momentum
believes winners keep winning; reversal believes losers bounce back.

两者是**相反的押注**。这正是学术设计的用意：动量因子相信赢家持续赢；反转因子相信输家会反弹。

---

## Question 3: How do we combine signals into portfolio strategies?
## 问题三：我们是如何将信号组合成投资组合策略的？

### Important: We Combine at the Return Level, Not the Signal Level
### 重要：我们在收益率层面组合，而非在信号层面组合

A common misconception is that we mix the signal scores together before ranking.
**We do not do that in this project.** Instead, we:

一个常见的误解是我们在排名之前混合信号分数。**本项目中我们并不这样做。** 我们的做法是：

1. **Run each signal independently through its own backtest** → each produces a
   daily return stream (a time series of daily PnL).
   **每个信号独立运行各自的回测** → 各自产生一条日收益率序列（每日损益的时间序列）。

2. **Combine the daily return streams by equal-weighting** → the combined
   portfolio return on each day is the simple average of the component strategy
   returns.
   **通过等权重合并日收益率序列** → 组合投资组合的每日收益率是各子策略收益率的简单平均。

From [backtest.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/backtest.py#L212-L237), the `combine_returns` function:

```python
def combine_returns(results, name="combo"):
    # Average the daily returns of all component strategies
    returns = pd.concat([r.returns for r in results], axis=1).mean(axis=1)
    # ...same for gross returns, costs, turnover, weights...
```

### The Two Combo Strategies in This Project / 本项目中的两个组合策略

```mermaid
graph LR
    subgraph momentum_cta_combo ["Momentum & CTA Blend<br/>动量与CTA混合"]
        M12["12-1 Momentum<br/>12-1 动量"] --> COMBO1["Equal-Weight Average<br/>等权平均"]
        CTA["CTA Trend (10 names)<br/>CTA 趋势"] --> COMBO1
    end

    subgraph diversified_alpha_combo ["Diversified Multi-Alpha<br/>多元化多阿尔法"]
        VAM["Vol-Adj Momentum<br/>波动率调整动量"] --> COMBO2["Equal-Weight Average<br/>等权平均"]
        STR["Short-Term Reversal<br/>短期反转"] --> COMBO2
        LV["Low Volatility<br/>低波动"] --> COMBO2
        CTA2["CTA Trend<br/>CTA 趋势"] --> COMBO2
    end
```

1. **`momentum_cta_combo`**: Averages the returns of standalone momentum and
   CTA trend. This is the strongest simple blend (Sharpe ~0.52 in core
   universe).
   **动量CTA组合**：将独立动量策略与CTA趋势策略的收益率进行平均。这是最强的简单组合（核心股票池中 Sharpe 约 0.52）。

2. **`diversified_alpha_combo`**: Averages vol-adjusted momentum, reversal,
   low-vol, and CTA. This tests whether mixing more signals improves
   diversification.
   **多元化阿尔法组合**：将波动率调整动量、反转、低波动和CTA的收益率进行平均。用以检验混合更多信号是否能改善分散化效果。

### Why Equal-Weight at the Return Level? / 为什么在收益率层面等权重合并？

| Advantage / 优势 | Explanation / 说明 |
|---|---|
| **Transparency** / 透明性 | Each signal's contribution is clear and separable. You can always decompose the combo PnL back to its parts. / 每个信号的贡献清晰可分离，你始终可以将组合损益分解回各组成部分。 |
| **No ranking conflicts** / 无排名冲突 | Momentum says "buy AAPL," reversal says "sell AAPL" — at the signal level this is confusing. At the return level, their contributions simply offset. / 动量说"买AAPL"，反转说"卖AAPL"——在信号层面这很矛盾。在收益率层面，它们的贡献自然抵消。 |
| **Simplicity** / 简洁性 | No need to normalize signal scales or choose aggregation weights. Each strategy is self-contained. / 无需标准化信号尺度或选择聚合权重。每个策略都是自包含的。 |
| **Extensibility** / 可扩展性 | Adding a new signal means adding one more backtest, not redesigning the whole ranking system. / 新增一个信号只需多跑一次回测，无需重新设计整个排名系统。 |

### Alternative: Signal-Level Combination (Not Used Here) / 替代方案：信号层面的组合（本项目未采用）

In more advanced research, you could combine signals **before** ranking by:

在更高级的研究中，你也可以在排名**之前**组合信号：

1. **Z-score normalization**: Convert each signal to z-scores
   (subtract mean, divide by standard deviation) so they are on the same scale.
   **Z 分数标准化**：将每个信号转化为 z 分数（减去均值，除以标准差），使它们处于同一尺度。

2. **Weighted average of z-scores**: `combined = 0.4 * z_momentum + 0.3 *
   z_reversal + 0.3 * z_value`.
   **z 分数的加权平均**：`combined = 0.4 * z_momentum + 0.3 * z_reversal + 0.3 * z_value`。

3. **Rank the combined score** and build one long-short portfolio.
   **对组合分数进行排名**，构建一个多空组合。

This approach can capture interaction effects but requires careful scale
calibration and makes attribution harder. Our return-level approach is
deliberately simpler for transparency and educational clarity.

这种方法可以捕捉交互效应，但需要精细的尺度校准，且归因分析更难。我们的收益率层面方法是为了透明性和教学清晰度而刻意简化的。

---

## Summary / 总结

```
┌─────────────────────────────────────────────────────────────────┐
│                    Signal Design Convention                      │
│                    信号设计约定                                    │
│                                                                  │
│  ALL signals output: higher value = more attractive to BUY       │
│  所有信号的输出: 值越高 = 越值得买入                                  │
│                                                                  │
│  • Momentum:  raw return (winners are positive) ✓                │
│  • Reversal:  NEGATE return (losers become positive) ✓           │
│  • Low-Vol:   NEGATE volatility (calm stocks become positive) ✓  │
│  • Value:     raw dividend yield (high yield is positive) ✓      │
│                                                                  │
│  Backtester: sort → top 20% LONG, bottom 20% SHORT              │
│  回测引擎: 排序 → 前20%做多，后20%做空                               │
│                                                                  │
│  Combination: equal-weight DAILY RETURNS (not signals)           │
│  组合方式: 等权重合并每日收益率（不是信号）                              │
└─────────────────────────────────────────────────────────────────┘
```
