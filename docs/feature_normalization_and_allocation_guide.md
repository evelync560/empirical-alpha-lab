# From Rank IC to Allocation: Normalization & Feature Engineering
# 从 Rank IC 到 Allocation：标准化与特征工程

This guide documents the exact chain that turns a raw cross-sectional feature into
a tradeable, dollar-neutral allocation, and explains **why** the rank information
coefficient (rank IC) is the quantity that licenses the whole procedure. It is the
written companion to the runnable notebook
[notebooks/08_normalization_and_allocation.ipynb](file:///srv/projects/empirical-alpha-lab/notebooks/08_normalization_and_allocation.ipynb),
and it extends the conventions established in
[signal_design_and_combination_faq.md](file:///srv/projects/empirical-alpha-lab/docs/signal_design_and_combination_faq.md).

本文档记录了把原始横截面特征转化为**可交易、美元中性（dollar-neutral）**仓位配置
（allocation）的完整链条，并解释**为什么**排序信息系数（rank IC）正是让整个流程成立的
核心量。它是可运行 notebook
[notebooks/08_normalization_and_allocation.ipynb](file:///srv/projects/empirical-alpha-lab/notebooks/08_normalization_and_allocation.ipynb)
的文字版配套材料，并延续了
[signal_design_and_combination_faq.md](file:///srv/projects/empirical-alpha-lab/docs/signal_design_and_combination_faq.md)
中确立的约定。

---

## The Pipeline in One Picture / 一图看懂全流程

```
raw feature  ──▶  cross-sectional  ──▶   rank IC    ──▶  allocation  ──▶   PnL
原始特征          normalization           (diagnostic)     仓位配置          损益
                 横截面标准化              rank IC 诊断量

  a score          rank → demean         Spearman corr     monotone map     weights × returns
  per name         → divide by std       signal vs fwd     rank → weight    − costs, 1-day lag
  每名标的           排序→去均值            信号 vs 未来收益    排序→权重的       权重×收益
  一个分数           →除以标准差            的排序相关          单调映射          −成本，滞后一日
```

### The Central Claim / 核心论点

> Rank IC is measured in **rank space**, so it is invariant to any strictly
> monotone transform of the signal. Therefore **only the cross-sectional ordering
> carries information**, and any monotone map from *rank* to *weight* harvests
> exactly the edge that rank IC measured. Normalization is that map.

> rank IC 是在**排序空间**中度量的，因此它对信号的任意严格单调变换保持不变。这意味着
> **只有横截面的排序携带信息**，而任何从*排序*到*权重*的单调映射，都恰好捕获了 rank IC
> 所度量的那份 edge。标准化就是这个映射。

Everything below is an expansion of this one sentence.

以下全部内容，都是对这一句话的展开。

---

## 1. Feature Engineering: The Raw Signal / 特征工程：原始信号

A cross-sectional signal is a function that assigns each name a real number on each
date, written so that **higher = more attractive to buy** (the project-wide
convention documented in the Signal Design FAQ). For example, 12-1 momentum in
[factors.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/factors.py#L9-L23):

横截面信号是一个函数，它在每个日期给每只标的赋一个实数，并遵循**"数值越高 = 越值得买入"**
的约定（见 Signal Design FAQ 的项目级约定）。例如
[factors.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/factors.py#L9-L23)
中的 12-1 动量：

```python
def compute_momentum_signal(prices, lookback_days=252, skip_days=21):
    # trailing 12-month return, skipping the most recent month
    return prices.shift(skip_days) / prices.shift(lookback_days) - 1.0
```

The decisive point for everything that follows: **the units and scale of this raw
number are arbitrary.** A momentum value of `0.42` is not "42% of a position" — it
is a score whose only meaningful content is *where it sits relative to the other
names on the same day*. Two signals that rank the universe identically but live on
different numeric scales are, for trading purposes, the same signal.

对后续所有内容起决定作用的一点：**这个原始数值的单位与量纲是任意的。** 动量值 `0.42` 并不
代表"42% 的仓位"——它只是一个分数，其唯一有意义的内容是*它在同一天相对其他标的所处的位置*。
两个对全体标的排序完全相同、但数值量纲不同的信号，对交易而言就是同一个信号。

---

## 2. Why Normalize / 为什么要标准化

Raw signals are unusable as weights for three concrete reasons:

原始信号不能直接当作权重，有三个具体原因：

| Problem / 问题 | Consequence / 后果 |
|---|---|
| **Arbitrary scale / 量纲任意** | Momentum lives on `[-1, +∞)`, dividend yield on `[0, 0.1]`, volatility on `[0, 1]`. They cannot be compared or summed directly. / 动量位于 `[-1, +∞)`，分红收益率位于 `[0, 0.1]`，波动率位于 `[0, 1]`，无法直接比较或相加。 |
| **Outliers / 离群值** | A single blow-up name with a huge raw value would dominate a raw-value-weighted book. / 单只暴涨/暴跌、原始值极大的标的会主导按原始值加权的组合。 |
| **Time drift / 时间漂移** | The raw cross-sectional mean and dispersion wander over time, so a fixed rule sizes differently in different regimes. / 原始横截面的均值与离散度随时间游走，同一固定规则在不同市场状态下的下注规模不一致。 |

Normalization removes all three: it strips the arbitrary scale, bounds the
influence of any single name, and puts every date on a common footing.

标准化同时消除这三点：剥离任意量纲、限制任一标的的影响、把每个日期放到同一基准上。

A note on **cross-sectional** vs **time-series** normalization. This project's
stock-selection signals are normalized **cross-sectionally** — each date is
processed independently, across names — because the bet is *relative* (this name
versus its peers today). Time-series trend signals such as
`compute_cta_trend_positions` normalize **per symbol over time** instead, because
their bet is *directional* (this name versus its own history). The two are not
interchangeable; pick the axis that matches the bet.

关于**横截面**与**时间序列**标准化的说明。本项目的选股信号采用**横截面**标准化——每个日期
独立处理、跨标的进行——因为押注是*相对的*（今天这只标的相对其同类）。而像
`compute_cta_trend_positions` 这样的时序趋势信号，则采用**按标的、沿时间**标准化，因为
其押注是*方向性的*（这只标的相对其自身历史）。两者不可互换；应选择与押注相匹配的维度。

---

## 3. The Normalization Recipe / 标准化配方

The recipe used across systematic desks — and the two lines sketched in the Signal
Design FAQ — is:

系统化交易台通用的配方，也是 Signal Design FAQ 中勾勒的那两步：

1. **Rank** the names cross-sectionally: `1, 2, 3, ..., N`.
   横截面**排序**：`1, 2, 3, ..., N`。
2. **Demean** (subtract the cross-sectional mean) and **divide by the standard
   deviation**.
   **去均值**（减去横截面均值）并**除以标准差**。

```python
def cross_sectional_zscore(signal_row):
    s = signal_row.dropna()
    r = s.rank()                          # 1..N cross-sectional ranks
    z = (r - r.mean()) / r.std(ddof=0)    # demean, divide by std → mean 0, std 1
    return z.reindex(signal_row.index)
```

The minimal worked example — five names, ranks `1..5`:

最小示例——五只标的，排序 `1..5`：

```
rank:   1     2     3     4     5
z   :  -1.41  -0.71  0.00  0.71  1.41      (mean 0, std 1)
```

Two properties matter for what comes next / 有两条性质对后续至关重要：

- **Ranking first** (rather than z-scoring the raw values directly) makes the
  result robust to outliers and to the arbitrary shape of the raw distribution.
  A single extreme name moves by one rank, not by its raw magnitude.
  **先排序**（而非直接对原始值做 z-score）使结果对离群值和原始分布的任意形态都稳健。单只
  极端标的只移动一个名次，而非按其原始幅度施加影响。
- The **demean** step forces the weights to sum to zero — the portfolio is
  **dollar-neutral** by construction. The **divide-by-std** step puts every day on
  the same risk scale, so position sizes are comparable through time.
  **去均值**这一步强制权重之和为零——组合在构造上即**美元中性**。**除以标准差**这一步把
  每一天放到同一风险尺度上，使不同时间的仓位大小可比。

---

## 4. Rank IC: The Diagnostic / rank IC：诊断量

Before allocating a single dollar, we ask: **does the signal's ordering actually
predict forward returns?** Rank IC answers this. For each date it is the Spearman
(rank) correlation between the signal cross-section and the *forward* return
cross-section, implemented in
[factors.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/factors.py#L142-L157):

在配置任何一美元之前，我们先问：**信号的排序是否真的能预测未来收益？** rank IC 回答这个
问题。对每一天，它是信号横截面与*未来*收益横截面之间的 Spearman（排序）相关系数，实现见
[factors.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/factors.py#L142-L157)：

```python
x[valid].corr(y[valid], method="spearman")   # per-date signal-vs-forward-return rank corr
```

Two summary statistics turn the daily IC series into a verdict:

两个汇总统计量把日度 IC 序列变成结论：

- **Mean rank IC** — the average per-period edge. In liquid equities, mean rank IC
  of roughly **0.02–0.05** is already a useful signal.
  **平均 rank IC** —— 每期的平均 edge。在流动性好的股票中，平均 rank IC 约 **0.02–0.05**
  就已是可用信号。
- **IC t-stat** = `mean / std × √n_periods` — is the edge statistically stable, or
  is it noise? This is computed in
  [run_study.py](file:///srv/projects/empirical-alpha-lab/scripts/run_study.py#L234-L239).
  **IC t 统计量** = `均值 / 标准差 × √期数` —— edge 是统计上稳定，还是噪声？该值在
  [run_study.py](file:///srv/projects/empirical-alpha-lab/scripts/run_study.py#L234-L239)
  中计算。

Rank IC deliberately ignores transaction costs and position sizing. It is a **clean
read on predictive content** — the first gate a signal must pass before it earns
any capital.

rank IC 刻意忽略交易成本与仓位大小。它是对**预测性内容的干净读数**——信号在获得任何资本
之前必须通过的第一道关卡。

---

## 5. The Hinge: Monotone Invariance / 关键转折：单调不变性

This is the conceptual pivot of the entire document. Because rank IC is a **rank**
correlation, applying any strictly increasing function to the signal — the raw
values, their cross-sectional ranks, a z-score, `arctan`, anything monotone —
leaves the rank IC **exactly** unchanged. The notebook demonstrates this to machine
precision:

这是整个文档的概念枢纽。因为 rank IC 是**排序**相关，对信号施加任何严格递增函数——原始值、
横截面排序、z-score、`arctan`，任何单调函数——rank IC **完全**不变。notebook 将其演示到
机器精度：

```
Mean rank IC under four monotone encodings of the SAME signal:
  raw momentum        : 0.064120
  cross-sectional rank: 0.064120
  normalized z-score  : 0.064120
  arctan(3 × raw)     : 0.064120
  → identical. Only the ordering matters.
```

The consequence is the whole reason allocation works:

其推论正是 allocation 得以成立的全部理由：

> The **magnitude** of the raw signal carries no information that rank IC can see —
> **only the ordering does.** So we are free to replace the raw signal with *any*
> convenient monotone encoding (the normalized weights) without discarding one bit
> of the measured edge.

> 原始信号的**数值大小**不含任何 rank IC 能看到的信息——**只有排序含有信息。** 因此我们
> 可以用*任意*方便的单调编码（标准化后的权重）替换原始信号，而不丢失所度量 edge 的分毫。

This is precisely why we are entitled to throw away the raw scale in Step 3 and keep
only the ranking: rank IC has certified that nothing of value was in the scale to
begin with.

这正是为什么我们有资格在第 3 步丢弃原始量纲、只保留排序：rank IC 已经证明，量纲中从一开始
就不含有价值的东西。

---

## 6. Allocation: Mapping the Ordering to Weights / 仓位配置：把排序映射为权重

Since only the ordering carries information, an allocation is nothing more than a
**monotone map from rank to weight**. Two standard choices sit at opposite ends of
a resolution spectrum. Both are dollar-neutral (weights sum to zero) under the
project's `long = +1 / short = −1` gross convention.

既然只有排序携带信息，那么一次 allocation 无非是一个**从排序到权重的单调映射**。两种标准
选择位于"分辨率"谱的两端。两者在项目的 `多头 = +1 / 空头 = −1` gross 约定下都是美元中性
（权重之和为零）。

### (a) Quantile Long-Short — the coarse map / 分位数多空——粗映射

Buy the top quantile, short the bottom quantile, equal-weight each side, ignore the
middle. This is the project's `long_short_weights` in
[backtest.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/backtest.py#L32-L52),
and it is what `backtest_long_short` actually trades:

买入头部分位、做空尾部分位，两边各自等权，忽略中间。这就是项目在
[backtest.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/backtest.py#L32-L52)
中的 `long_short_weights`，也是 `backtest_long_short` 实际交易的方式：

```python
clean  = signal.dropna().sort_values()
shorts = clean.iloc[:n_side].index    # bottom quantile → −1/n_side each
longs  = clean.iloc[-n_side:].index   # top quantile    → +1/n_longs each
```

### (b) Continuous Rank Weights — the fine map / 连续排序权重——细映射

Use the normalized z-score itself, rescaled so the long side sums to `+1`. Every
name gets a position monotone in its rank; conviction scales smoothly with the
ordering:

直接使用标准化 z-score，重新缩放使多头之和为 `+1`。每只标的都获得一个与其排序单调对应的
仓位；信心随排序平滑变化：

```python
def continuous_rank_weights(signal_row):
    z = cross_sectional_zscore(signal_row).dropna()
    w = z / z[z > 0].sum()   # long side → +1, short side → −1
    return w.reindex(signal_row.index).fillna(0.0)
```

### Same Bet, Different Resolution / 同一押注，不同分辨率

| Property / 性质 | Quantile / 分位数 | Continuous / 连续 |
|---|---|---|
| Shape / 形态 | step function / 阶梯函数 | smooth line / 平滑直线 |
| Names held / 持仓数量 | top+bottom quantile only / 仅头尾分位 | entire universe / 全体标的 |
| Monotone in rank? / 随排序单调？ | yes / 是 | yes / 是 |
| Turnover / 换手率 | lower (fewer names) / 较低（标的少） | higher (every name moves) / 较高（每只都变动） |
| Sensitivity to mid-rank noise / 对中段排序噪声的敏感度 | low / 低 | higher / 较高 |

Because both maps are increasing in rank, they express **the same bet that rank IC
validated** — they differ only in resolution, turnover, and capacity, never in
direction. Choose based on universe size, turnover budget, and capacity, not on
which one is "correct."

因为两个映射都随排序递增，它们表达的是**rank IC 所验证的同一笔押注**——差别仅在分辨率、
换手率与容量，绝非方向。应根据标的池规模、换手率预算与容量来选择，而不是纠结哪个"正确"。

---

## 7. Calibrating Gross Size / 校准 Gross 敞口

Rank IC decides **direction and structure**; its *magnitude* helps calibrate **how
much** to bet. The Fundamental Law of Active Management (Grinold–Kahn) gives an
order-of-magnitude link:

rank IC 决定**方向与结构**；其*量级*则帮助校准**下多大注**。主动管理基本定律
（Grinold–Kahn）给出一个数量级上的联系：

```
IR  ≈  IC  ×  √breadth
信息比率 ≈ IC × √广度
```

where **breadth** is the number of independent bets per year (roughly names ×
rebalances per year). This is a heuristic, not a promise — it assumes independent
bets and ignores costs and crowding — but it explains why a small per-period IC can
still compound into a respectable information ratio when applied across many names,
and it sets a sane ceiling on gross exposure.

其中**广度（breadth）**是每年独立押注的数量（约等于标的数 × 每年调仓次数）。这是启发式
而非承诺——它假设押注相互独立、且忽略成本与拥挤——但它解释了为什么很小的单期 IC 在跨众多
标的应用时仍能复利成为可观的信息比率，并为 gross 敞口设定一个合理上限。

In the notebook, mean rank IC `0.064` over 40 names rebalanced monthly implies
`IR ≈ 0.064 × √480 ≈ 1.4`. The **realized** backtest Sharpe is a more modest
`0.67`, precisely because costs, turnover, and the non-independence of bets erode
the idealized figure. Use the law to sanity-check gross sizing, never as a
performance guarantee.

在 notebook 中，40 只标的、月度调仓、平均 rank IC `0.064`，推出 `IR ≈ 0.064 × √480 ≈ 1.4`。
而**实现的**回测 Sharpe 仅为较温和的 `0.67`，恰恰是因为成本、换手率与押注的非独立性侵蚀了
这一理想值。请用该定律为 gross 敞口做合理性检查，切勿当作业绩承诺。

---

## 8. Closing the Loop: Weights Become PnL / 闭环：权重变为损益

`backtest_long_short` in
[backtest.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/backtest.py#L79-L121)
runs the full path on the raw signal:

[backtest.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/backtest.py#L79-L121)
中的 `backtest_long_short` 在原始信号上执行完整路径：

1. Normalize to quantile weights on each **month-end rebalance date**.
   在每个**月末调仓日**标准化为分位数权重。
2. **Shift positions by one day** — signals seen at `t` are traded at `t+1`, which
   removes look-ahead bias.
   **将仓位滞后一天**——`t` 时观测的信号在 `t+1` 交易，从而消除前视偏差。
3. Apply **transaction costs** proportional to turnover.
   施加与换手率成正比的**交易成本**。
4. Return a daily PnL stream and performance metrics.
   返回日度损益序列与绩效指标。

```python
target_weights = rebalance_weights.reindex(daily_returns.index).ffill()
held_weights   = target_weights.shift(1)          # trade signals with a one-day delay
gross_returns  = (held_weights * daily_returns).sum(axis=1)
costs          = held_weights.diff().abs().sum(axis=1) * (cost_bps / 10_000)
net_returns    = gross_returns - costs
```

By construction, the realized Sharpe must share the **sign** of the mean rank IC:
the diagnostic and the tradeable result are two views of the same edge. In the
notebook, mean rank IC `+0.064` and realized Sharpe `+0.67` agree, as they must.

在构造上，实现的 Sharpe 必然与平均 rank IC 的**符号**一致：诊断量与可交易结果，是同一份
edge 的两个视角。在 notebook 中，平均 rank IC `+0.064` 与实现 Sharpe `+0.67` 相符，这是
必然的。

---

## 9. Summary / 总结

```
┌────────────────────────────────────────────────────────────────────────┐
│  raw feature        an arbitrary real number per name per day            │
│  原始特征            每只标的每天一个任意实数                                │
│       │                                                                  │
│       ▼   normalization:  rank → demean → ÷ std                          │
│           标准化：         排序 → 去均值 → 除以标准差                        │
│       │                                                                  │
│       ▼   rank IC (Spearman): measures the ordering's edge; invariant    │
│           to any monotone transform → ONLY the ordering carries info     │
│           rank IC：度量排序的 edge；对任意单调变换不变 → 只有排序携带信息    │
│       │                                                                  │
│       ▼   allocation = a monotone map from rank to weight (dollar-neutral)│
│           allocation = 从排序到权重的单调映射（美元中性）                    │
│             • quantile long-short (coarse)   / 分位数多空（粗）            │
│             • continuous rank weights (fine) / 连续排序权重（细）          │
│       │                                                                  │
│       ▼   gross size ~ calibrated by IC magnitude  (IR ≈ IC × √breadth)  │
│           gross 敞口 ~ 由 IC 量级校准             (IR ≈ IC × √广度)        │
│       │                                                                  │
│       ▼   one-day-delayed weights × returns − costs = tradeable PnL      │
│           滞后一日的权重 × 收益 − 成本 = 可交易损益                          │
└────────────────────────────────────────────────────────────────────────┘
```

**Four takeaways / 四条要点**

1. The raw signal's **scale is meaningless; its ordering is everything.** Rank IC
   proves this by being invariant to monotone transforms.
   原始信号的**量纲无意义，其排序即一切。** rank IC 通过对单调变换的不变性证明了这一点。
2. **Normalization (rank → demean → ÷ std) is the bridge**: it turns an ordering
   into dollar-neutral, risk-comparable weights without discarding the edge.
   **标准化（排序 → 去均值 → 除以标准差）就是那座桥**：它把排序转化为美元中性、风险可比的
   权重，且不丢弃 edge。
3. **Quantile and continuous allocations are the same bet at different
   resolutions** — choose on turnover and capacity, not on direction.
   **分位数与连续 allocation 是同一笔押注的不同分辨率**——按换手率与容量选择，而非方向。
4. **Rank IC sizes and signs the trade; the backtest realizes it.** They agree in
   sign by construction.
   **rank IC 决定交易的方向与规模，回测将其实现。** 二者的符号在构造上必然一致。

---

## References / 参考

- Runnable walkthrough / 可运行讲解:
  [notebooks/08_normalization_and_allocation.ipynb](file:///srv/projects/empirical-alpha-lab/notebooks/08_normalization_and_allocation.ipynb)
- Signal conventions & combination / 信号约定与组合:
  [docs/signal_design_and_combination_faq.md](file:///srv/projects/empirical-alpha-lab/docs/signal_design_and_combination_faq.md)
- Signal definitions / 信号定义:
  [src/empirical_alpha_lab/factors.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/factors.py)
- Portfolio construction & backtest / 组合构建与回测:
  [src/empirical_alpha_lab/backtest.py](file:///srv/projects/empirical-alpha-lab/src/empirical_alpha_lab/backtest.py)
- Grinold, R. & Kahn, R., *Active Portfolio Management* (Fundamental Law of Active
  Management). / 主动管理基本定律。
