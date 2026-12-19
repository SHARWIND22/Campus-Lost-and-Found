/* MITE Lost & Found — admin dashboard charts (Chart.js, loaded locally) */
(function () {
    'use strict';
    const dataEl = document.getElementById('adminChartData');
    if (!dataEl || typeof Chart === 'undefined') return;

    let payload;
    try { payload = JSON.parse(dataEl.textContent); } catch (e) { return; }

    const fontFamily = "'DM Sans', 'Segoe UI', system-ui, sans-serif";
    Chart.defaults.font.family = fontFamily;
    Chart.defaults.font.size = 12;
    Chart.defaults.color = '#6b7a90';
    Chart.defaults.animation.duration = 900;

    function tooltipStyle() {
        return {
            backgroundColor: '#0b254d',
            titleFont: { family: "'Plus Jakarta Sans', sans-serif", weight: '700', size: 13 },
            bodyFont: { family: fontFamily, size: 12 },
            padding: 12,
            cornerRadius: 12,
            displayColors: true,
            boxPadding: 4
        };
    }

    const CATEGORY_COLORS = ['#f26a1b', '#1d4ed8', '#0e9f8e', '#7c5cfc', '#16a34a', '#e8930c', '#3b82f6', '#e0616f', '#64748b', '#0ea5e9', '#a855f7', '#14b8a6', '#f59e0b', '#94a3b8'];

    /* ---------- Reports over time (line) ---------- */
    const lineEl = document.getElementById('reportsChart');
    if (lineEl && payload.daily) {
        const labels = payload.daily.map(function (d) { return d.label; });
        new Chart(lineEl.getContext('2d'), {
            type: 'line',
            data: {
                labels: labels,
                datasets: [
                    {
                        label: 'Lost reports',
                        data: payload.daily.map(function (d) { return d.lost; }),
                        borderColor: '#f26a1b',
                        backgroundColor: function (context) {
                            const chart = context.chart;
                            const area = chart.chartArea;
                            if (!area) return 'rgba(242, 106, 27, .12)';
                            const gradient = chart.ctx.createLinearGradient(0, area.top, 0, area.bottom);
                            gradient.addColorStop(0, 'rgba(242, 106, 27, .28)');
                            gradient.addColorStop(1, 'rgba(242, 106, 27, 0)');
                            return gradient;
                        },
                        fill: true,
                        tension: 0.38,
                        borderWidth: 3,
                        pointRadius: 3,
                        pointHoverRadius: 6,
                        pointBackgroundColor: '#fff',
                        pointBorderColor: '#f26a1b',
                        pointBorderWidth: 2.5
                    },
                    {
                        label: 'Found reports',
                        data: payload.daily.map(function (d) { return d.found; }),
                        borderColor: '#3b82f6',
                        backgroundColor: function (context) {
                            const chart = context.chart;
                            const area = chart.chartArea;
                            if (!area) return 'rgba(59, 130, 246, .10)';
                            const gradient = chart.ctx.createLinearGradient(0, area.top, 0, area.bottom);
                            gradient.addColorStop(0, 'rgba(59, 130, 246, .22)');
                            gradient.addColorStop(1, 'rgba(59, 130, 246, 0)');
                            return gradient;
                        },
                        fill: true,
                        tension: 0.38,
                        borderWidth: 3,
                        pointRadius: 3,
                        pointHoverRadius: 6,
                        pointBackgroundColor: '#fff',
                        pointBorderColor: '#3b82f6',
                        pointBorderWidth: 2.5
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: 'index', intersect: false },
                plugins: {
                    legend: { display: false },
                    tooltip: Object.assign(tooltipStyle(), {
                        callbacks: {
                            label: function (ctx) { return ' ' + ctx.dataset.label + ': ' + ctx.parsed.y + ' report' + (ctx.parsed.y === 1 ? '' : 's'); }
                        }
                    })
                },
                scales: {
                    x: { grid: { display: false }, border: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 7, color: '#8593a8' } },
                    y: { beginAtZero: true, ticks: { precision: 0, stepSize: 1, color: '#8593a8' }, grid: { color: 'rgba(15, 27, 51, .07)' }, border: { display: false } }
                }
            }
        });
    }

    /* ---------- Items by category (doughnut) ---------- */
    const catEl = document.getElementById('categoriesChart');
    if (catEl && payload.categories && payload.categories.length) {
        const categories = payload.categories;
        const labels = categories.map(function (c) { return c.category; });
        const values = categories.map(function (c) { return c.total; });
        const colors = categories.map(function (_, i) { return CATEGORY_COLORS[i % CATEGORY_COLORS.length]; });
        new Chart(catEl.getContext('2d'), {
            type: 'doughnut',
            data: {
                labels: labels,
                datasets: [{
                    data: values,
                    backgroundColor: colors,
                    borderColor: '#ffffff',
                    borderWidth: 3,
                    hoverOffset: 8
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '64%',
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: { usePointStyle: true, pointStyle: 'circle', boxWidth: 8, boxHeight: 8, padding: 14, color: '#3d4a63', font: { size: 11.5 } }
                    },
                    tooltip: Object.assign(tooltipStyle(), {
                        callbacks: {
                            label: function (ctx) {
                                const total = values.reduce(function (a, b) { return a + b; }, 0);
                                const pct = total ? Math.round((ctx.parsed / total) * 100) : 0;
                                return ' ' + ctx.label + ': ' + ctx.parsed + ' (' + pct + '%)';
                            }
                        }
                    })
                }
            }
        });
    }

    /* ---------- Claims by status (doughnut) ---------- */
    const claimsEl = document.getElementById('claimsChart');
    if (claimsEl && payload.claims) {
        const c = payload.claims;
        const values = [c.pending, c.approved, c.rejected];
        if (values.some(function (v) { return v > 0; })) {
            new Chart(claimsEl.getContext('2d'), {
                type: 'doughnut',
                data: {
                    labels: ['Pending', 'Approved', 'Rejected'],
                    datasets: [{
                        data: values,
                        backgroundColor: ['#e8930c', '#16a34a', '#e0616f'],
                        borderColor: '#ffffff',
                        borderWidth: 3,
                        hoverOffset: 8
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: '66%',
                    plugins: {
                        legend: { position: 'bottom', labels: { usePointStyle: true, pointStyle: 'circle', boxWidth: 8, boxHeight: 8, padding: 16, color: '#3d4a63' } },
                        tooltip: tooltipStyle()
                    }
                }
            });
        }
    }
})();
