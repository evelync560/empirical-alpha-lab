// --- Global variables for ApexCharts instances ---
let equityChart = null;
let drawdownChart = null;
let correlationChart = null;

// Color Palette mapping for ApexCharts (matching CSS variables)
const STRATEGY_COLORS = {
    "momentum_12_1": "#6366f1",            // indigo
    "vol_adjusted_momentum": "#3b82f6",     // blue
    "short_term_reversal": "#10b981",       // green
    "low_volatility": "#fbbf24",            // amber
    "dividend_yield_value": "#a855f7",      // purple
    "cta_trend_10": "#f43f5e",              // rose
    "momentum_cta_combo": "#06b6d4",        // cyan
    "diversified_alpha_combo": "#14b8a6"    // teal
};

// Default fallback colors if strategy name is unknown
const COLOR_PALETTE = [
    "#3b82f6", "#10b981", "#fbbf24", "#f43f5e", 
    "#a855f7", "#06b6d4", "#14b8a6", "#6366f1"
];

document.addEventListener("DOMContentLoaded", () => {
    // 1. Sync range value bubble
    const costRange = document.getElementById("cost-bps");
    const costVal = document.getElementById("cost-val");
    costRange.addEventListener("input", (e) => {
        costVal.textContent = parseFloat(e.target.value).toFixed(1);
    });

    // 2. Manage custom symbols input visibility
    const universeSelect = document.getElementById("universe-select");
    const customSymbolsGroup = document.getElementById("custom-symbols-group");
    universeSelect.addEventListener("change", (e) => {
        if (e.target.value === "custom") {
            customSymbolsGroup.classList.remove("hidden");
        } else {
            customSymbolsGroup.classList.add("hidden");
        }
    });

    // 3. Form Submission to run backtest
    const form = document.getElementById("backtest-form");
    form.addEventListener("submit", (e) => {
        e.preventDefault();
        runBacktest();
    });

    // Auto-run on load
    runBacktest();
});

// Run backtest by calling Python API
async function runBacktest() {
    const runBtn = document.getElementById("run-btn");
    const universe = document.getElementById("universe-select").value;
    const customSymbols = document.getElementById("custom-symbols").value;
    const startDate = document.getElementById("start-date").value;
    const endDate = document.getElementById("end-date").value;
    const costBps = document.getElementById("cost-bps").value;
    const quantile = document.getElementById("quantile-width").value;
    const minNames = document.getElementById("min-names").value;
    const noClickHouse = document.getElementById("no-clickhouse").checked;

    // Loading State
    runBtn.disabled = true;
    runBtn.querySelector(".btn-text").textContent = "Calculating...";
    runBtn.querySelector("i").className = "fa-solid fa-spinner fa-spin";
    
    // Construct Query String
    let queryVal = universe;
    if (universe === "custom") {
        queryVal = customSymbols;
    }
    
    let url = `/api/run_backtest?universe=${encodeURIComponent(queryVal)}` +
              `&start=${startDate}` +
              `&end=${endDate}` +
              `&cost_bps=${costBps}` +
              `&quantile=${quantile}` +
              `&min_names=${minNames}` +
              `&no_clickhouse=${noClickHouse}`;

    try {
        const response = await fetch(url);
        const data = await response.json();

        if (data.error) {
            alert(`Error: ${data.error}`);
            resetLoadingState();
            return;
        }

        // Render UI Components
        updateHeaderAndMetadata(data);
        renderHeadlineMetrics(data);
        renderEquityChart(data);
        renderDrawdownChart(data);
        renderCorrelationChart(data);
        renderMonthlyCalendar(data);
        renderMetricsTable(data);

    } catch (err) {
        console.error("Backtesting failed", err);
        alert("A server error occurred. Please check python console outputs.");
    } finally {
        resetLoadingState();
    }
}

function resetLoadingState() {
    const runBtn = document.getElementById("run-btn");
    runBtn.disabled = false;
    runBtn.querySelector(".btn-text").textContent = "Run Backtest Study";
    runBtn.querySelector("i").className = "fa-solid fa-play";
}

// Update database load details and header indicators
function updateHeaderAndMetadata(data) {
    document.getElementById("data-status-msg").textContent = data.loader_message;
    
    const sourceText = document.getElementById("source-text");
    const sourceBadge = document.getElementById("source-badge");
    
    sourceText.textContent = data.loader_source.toUpperCase();
    if (data.loader_source.includes("clickhouse")) {
        sourceBadge.style.background = "rgba(52, 211, 153, 0.1)";
        sourceBadge.style.color = "#34d399";
        sourceBadge.style.borderColor = "rgba(52, 211, 153, 0.3)";
    } else {
        sourceBadge.style.background = "rgba(251, 191, 36, 0.1)";
        sourceBadge.style.color = "#fbbf24";
        sourceBadge.style.borderColor = "rgba(251, 191, 36, 0.3)";
    }
}

// Populate the metrics cards on top
function renderHeadlineMetrics(data) {
    let bestStrat = "";
    let bestSharpe = -999;
    let totalVol = 0;
    let stratCount = 0;
    
    let worstDD = 0;
    let worstDDStrat = "";

    Object.keys(data.metrics).forEach(strat => {
        const m = data.metrics[strat];
        stratCount++;
        totalVol += m.annual_volatility;

        if (m.sharpe > bestSharpe) {
            bestSharpe = m.sharpe;
            bestStrat = strat;
        }
        
        if (m.max_drawdown < worstDD) {
            worstDD = m.max_drawdown;
            worstDDStrat = strat;
        }
    });

    document.getElementById("best-strategy").textContent = formatStrategyName(bestStrat);
    document.getElementById("best-sharpe-val").textContent = `Sharpe: ${bestSharpe.toFixed(2)}`;
    
    const avgVol = totalVol / stratCount;
    document.getElementById("avg-vol-val").textContent = `${(avgVol * 100).toFixed(1)}%`;
    
    document.getElementById("max-drawdown-val").textContent = `${(worstDD * 100).toFixed(1)}%`;
    document.getElementById("max-drawdown-strat").textContent = formatStrategyName(worstDDStrat);
    
    document.getElementById("universe-size-val").textContent = data.n_symbols;
    document.getElementById("universe-label-val").textContent = data.universe.toUpperCase();
}

// Plot Equity Curve
function renderEquityChart(data) {
    const dates = data.dates;
    const series = [];

    Object.keys(data.equity_curves).forEach(name => {
        series.push({
            name: formatStrategyName(name),
            data: data.equity_curves[name].map((val, idx) => ({ x: dates[idx], y: parseFloat(val.toFixed(4)) }))
        });
    });

    const colors = series.map(s => STRATEGY_COLORS[getOriginalName(s.name)] || COLOR_PALETTE[0]);

    const options = {
        series: series,
        chart: {
            id: "equity-chart",
            type: "line",
            height: 320,
            background: "transparent",
            foreColor: "#94a3b8",
            toolbar: {
                show: true,
                tools: {
                    download: false,
                    selection: true,
                    zoom: true,
                    zoomin: true,
                    zoomout: true,
                    pan: true,
                    reset: true
                }
            },
            animations: {
                enabled: true,
                easing: "easeinout",
                speed: 600
            }
        },
        colors: colors,
        stroke: {
            width: 2,
            curve: "straight"
        },
        grid: {
            borderColor: "rgba(255,255,255,0.06)",
            strokeDashArray: 3
        },
        xaxis: {
            type: "datetime",
            labels: {
                datetimeUTC: false
            }
        },
        yaxis: {
            title: { text: "Equity Value ($)" },
            labels: {
                formatter: (val) => `$${val.toFixed(2)}`
            }
        },
        tooltip: {
            theme: "dark",
            x: { format: "dd MMM yyyy" }
        },
        legend: {
            position: "top",
            horizontalAlign: "left",
            fontFamily: "Inter"
        }
    };

    const container = document.getElementById("equity-chart");
    container.innerHTML = ""; // clear loader placeholder
    
    if (equityChart) equityChart.destroy();
    equityChart = new ApexCharts(container, options);
    equityChart.render();
}

// Plot Drawdowns
function renderDrawdownChart(data) {
    const dates = data.dates;
    const series = [];

    Object.keys(data.drawdowns).forEach(name => {
        series.push({
            name: formatStrategyName(name),
            data: data.drawdowns[name].map((val, idx) => ({ x: dates[idx], y: parseFloat((val * 100).toFixed(2)) }))
        });
    });

    const colors = series.map(s => STRATEGY_COLORS[getOriginalName(s.name)] || COLOR_PALETTE[0]);

    const options = {
        series: series,
        chart: {
            id: "drawdown-chart",
            type: "line",
            height: 320,
            background: "transparent",
            foreColor: "#94a3b8",
            toolbar: { show: false }
        },
        colors: colors,
        stroke: {
            width: 1.5,
            curve: "straight"
        },
        grid: {
            borderColor: "rgba(255,255,255,0.06)",
            strokeDashArray: 3
        },
        xaxis: {
            type: "datetime",
            labels: { datetimeUTC: false }
        },
        yaxis: {
            title: { text: "Drawdown (%)" },
            labels: {
                formatter: (val) => `${val.toFixed(1)}%`
            }
        },
        tooltip: {
            theme: "dark",
            x: { format: "dd MMM yyyy" }
        },
        legend: { show: false }
    };

    const container = document.getElementById("drawdown-chart");
    container.innerHTML = "";
    
    if (drawdownChart) drawdownChart.destroy();
    drawdownChart = new ApexCharts(container, options);
    drawdownChart.render();
}

// Reset Zoom handler
function resetZoom(chartId) {
    if (chartId === "equity-chart" && equityChart) {
        equityChart.resetSeries();
    }
}

// Plot Correlation Heatmap
function renderCorrelationChart(data) {
    const correlationMatrix = data.correlations;
    const categories = Object.keys(correlationMatrix);
    const series = [];

    categories.forEach(rowKey => {
        const rowData = [];
        categories.forEach(colKey => {
            rowData.push({
                x: formatStrategyName(colKey),
                y: correlationMatrix[rowKey][colKey]
            });
        });
        series.push({
            name: formatStrategyName(rowKey),
            data: rowData
        });
    });

    const options = {
        series: series,
        chart: {
            type: "heatmap",
            height: 320,
            background: "transparent",
            foreColor: "#94a3b8",
            toolbar: { show: false }
        },
        plotOptions: {
            heatmap: {
                shadeIntensity: 0.5,
                colorScale: {
                    ranges: [
                        { from: -1.0, to: 0.0, name: "Negative Corr", color: "#f87171" },
                        { from: 0.0, to: 0.25, name: "Low Positive", color: "#64748b" },
                        { from: 0.25, to: 0.5, name: "Moderate Positive", color: "#818cf8" },
                        { from: 0.5, to: 1.0, name: "High Positive", color: "#38bdf8" }
                    ]
                }
            }
        },
        dataLabels: {
            enabled: true,
            style: { colors: ["#fff"] }
        },
        grid: {
            show: false
        },
        xaxis: {
            labels: { rotate: -45, rotateAlways: true }
        },
        tooltip: { theme: "dark" }
    };

    const container = document.getElementById("correlation-chart");
    container.innerHTML = "";
    
    if (correlationChart) correlationChart.destroy();
    correlationChart = new ApexCharts(container, options);
    correlationChart.render();
}

// Render Monthly Return Calendar Heatmap table
function renderMonthlyCalendar(data) {
    const monthlyList = data.monthly_returns;
    const placeholder = document.getElementById("calendar-placeholder");
    const table = document.getElementById("calendar-table");
    const tbody = table.querySelector("tbody");
    
    tbody.innerHTML = "";
    placeholder.classList.add("hidden");
    table.classList.remove("hidden");

    // Group items by year
    const yearlyMap = {};
    monthlyList.forEach(item => {
        if (!yearlyMap[item.year]) {
            yearlyMap[item.year] = Array(12).fill(null);
        }
        yearlyMap[item.year][item.month - 1] = item.return;
    });

    const sortedYears = Object.keys(yearlyMap).map(Number).sort((a,b) => b-a); // Descending

    sortedYears.forEach(year => {
        const row = document.createElement("tr");
        
        // Year Label cell
        const yearCell = document.createElement("td");
        yearCell.textContent = year;
        yearCell.style.fontWeight = "bold";
        row.appendChild(yearCell);

        let ytdWealth = 1.0;
        let activeMonths = 0;

        // Month cells
        const months = yearlyMap[year];
        for (let m = 0; m < 12; m++) {
            const cell = document.createElement("td");
            const ret = months[m];
            
            if (ret !== null) {
                cell.textContent = `${(ret * 100).toFixed(1)}%`;
                cell.className = getHeatmapClass(ret);
                ytdWealth *= (1.0 + ret);
                activeMonths++;
            } else {
                cell.textContent = "-";
                cell.className = "ret-neutral";
            }
            row.appendChild(cell);
        }

        // YTD Cell
        const ytdCell = document.createElement("td");
        ytdCell.className = "ytd-cell";
        if (activeMonths > 0) {
            const ytdRet = ytdWealth - 1.0;
            ytdCell.textContent = `${(ytdRet * 100).toFixed(1)}%`;
            ytdCell.className += " " + getHeatmapClass(ytdRet);
        } else {
            ytdCell.textContent = "-";
        }
        row.appendChild(ytdCell);
        tbody.appendChild(row);
    });
}

function getHeatmapClass(val) {
    if (val === 0.0) return "ret-neutral";
    if (val > 0.0) {
        if (val >= 0.04) return "ret-pos-4";
        if (val >= 0.02) return "ret-pos-3";
        if (val >= 0.005) return "ret-pos-2";
        return "ret-pos-1";
    } else {
        if (val <= -0.04) return "ret-neg-4";
        if (val <= -0.02) return "ret-neg-3";
        if (val <= -0.005) return "ret-neg-2";
        return "ret-neg-1";
    }
}

// Render Metrics table
function renderMetricsTable(data) {
    const tbody = document.getElementById("metrics-table-body");
    tbody.innerHTML = "";

    Object.keys(data.metrics).forEach(strat => {
        const m = data.metrics[strat];
        const row = document.createElement("tr");

        row.innerHTML = `
            <td class="strat-name">${formatStrategyName(strat)}</td>
            <td>${(m.total_return * 100).toFixed(1)}%</td>
            <td>${(m.annual_return * 100).toFixed(1)}%</td>
            <td>${(m.annual_volatility * 100).toFixed(1)}%</td>
            <td style="font-weight: 600; color: ${m.sharpe > 0 ? '#34d399' : '#f87171'}">${m.sharpe.toFixed(2)}</td>
            <td>${(m.max_drawdown * 100).toFixed(1)}%</td>
            <td>${(m.hit_rate * 100).toFixed(1)}%</td>
            <td>${(m.avg_turnover * 100).toFixed(1)}%</td>
        `;
        tbody.appendChild(row);
    });
}

// Helper: Make Strategy labels human-readable
function formatStrategyName(name) {
    if (!name) return "-";
    const mapping = {
        "momentum_12_1": "12-1 Cross-Sectional Momentum",
        "vol_adjusted_momentum": "Vol-Adjusted Momentum",
        "short_term_reversal": "Short-Term Reversal",
        "low_volatility": "Low Volatility (Defensive)",
        "dividend_yield_value": "Dividend Yield Value Proxy",
        "cta_trend_10": "10-Name Liquid CTA Trend",
        "momentum_cta_combo": "Momentum & CTA Trend Blend",
        "diversified_alpha_combo": "Diversified Multi-Alpha Combo"
    };
    return mapping[name] || name;
}

// Helper: Reverse Strategy labels back to original name keys
function getOriginalName(formattedName) {
    const mapping = {
        "12-1 Cross-Sectional Momentum": "momentum_12_1",
        "Vol-Adjusted Momentum": "vol_adjusted_momentum",
        "Short-Term Reversal": "short_term_reversal",
        "Low Volatility (Defensive)": "low_volatility",
        "Dividend Yield Value Proxy": "dividend_yield_value",
        "10-Name Liquid CTA Trend": "cta_trend_10",
        "Momentum & CTA Trend Blend": "momentum_cta_combo",
        "Diversified Multi-Alpha Combo": "diversified_alpha_combo"
    };
    return mapping[formattedName] || formattedName;
}

// Basic client-side table sorting
let sortDirection = false;
function sortTable(columnIndex) {
    const table = document.getElementById("metrics-table");
    const rows = Array.from(table.rows).slice(1);
    
    sortDirection = !sortDirection;
    
    rows.sort((a, b) => {
        let cellA = a.cells[columnIndex].innerText;
        let cellB = b.cells[columnIndex].innerText;
        
        // Remove % sign and convert to floats for sorting numeric cols
        if (cellA.includes("%")) {
            cellA = parseFloat(cellA.replace("%", ""));
            cellB = parseFloat(cellB.replace("%", ""));
        } else if (!isNaN(cellA) && !isNaN(cellB)) {
            cellA = parseFloat(cellA);
            cellB = parseFloat(cellB);
        }
        
        if (cellA < cellB) return sortDirection ? -1 : 1;
        if (cellA > cellB) return sortDirection ? 1 : -1;
        return 0;
    });
    
    const tbody = document.getElementById("metrics-table-body");
    tbody.innerHTML = "";
    rows.forEach(row => tbody.appendChild(row));
}
