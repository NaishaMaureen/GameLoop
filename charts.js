(function () {
    if (typeof Chart === "undefined") {
        return;
    }

    const palette = ["#7c6bff", "#3ec6ff", "#ff6b8a", "#ffc857", "#3dd68c", "#f092ff", "#5b8cff", "#ff9f43"];

    Chart.defaults.color = "#9aa3b8";
    Chart.defaults.borderColor = "rgba(255,255,255,0.08)";
    Chart.defaults.font.family = "Segoe UI, sans-serif";

    function readJson(id) {
        const node = document.getElementById(id);
        if (!node || !node.textContent.trim()) {
            return null;
        }
        return JSON.parse(node.textContent);
    }

    function baseOptions(money) {
        return {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: function (context) {
                            const value = context.parsed.y ?? context.parsed;
                            if (money) {
                                return "₹" + Number(value).toLocaleString(undefined, {
                                    minimumFractionDigits: 2,
                                    maximumFractionDigits: 2
                                });
                            }
                            return Number(value).toLocaleString();
                        }
                    }
                }
            },
            scales: {
                x: { grid: { display: false } },
                y: { beginAtZero: true }
            }
        };
    }

    function barChart(id, labels, values, money) {
        const canvas = document.getElementById(id);
        if (!canvas || !labels || !labels.length) {
            return;
        }
        new Chart(canvas, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [{
                    data: values,
                    backgroundColor: "#7c6bff",
                    borderRadius: 8,
                    maxBarThickness: 42
                }]
            },
            options: baseOptions(money)
        });
    }

    function lineChart(id, labels, values) {
        const canvas = document.getElementById(id);
        if (!canvas || !labels || !labels.length) {
            return;
        }
        new Chart(canvas, {
            type: "line",
            data: {
                labels: labels,
                datasets: [{
                    data: values,
                    borderColor: "#3ec6ff",
                    backgroundColor: "rgba(62, 198, 255, 0.15)",
                    fill: true,
                    tension: 0.35,
                    pointRadius: 3
                }]
            },
            options: baseOptions(true)
        });
    }

    function doughnutChart(id, labels, values) {
        const canvas = document.getElementById(id);
        if (!canvas || !labels || !labels.length) {
            return;
        }
        new Chart(canvas, {
            type: "doughnut",
            data: {
                labels: labels,
                datasets: [{
                    data: values,
                    backgroundColor: palette,
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "62%",
                plugins: { legend: { position: "bottom" } }
            }
        });
    }

    const dashboard = readJson("dashboard-data");
    if (dashboard) {
        lineChart("chartDashboardMonthly", dashboard.labels, dashboard.fees);
    }

    const analytics = readJson("analytics-data");
    if (!analytics) {
        return;
    }
    barChart("chartMostRented", analytics.mostRented.labels, analytics.mostRented.values, false);
    doughnutChart("chartGenres", analytics.genres.labels, analytics.genres.values);
    barChart("chartRevenue", analytics.revenue.labels, analytics.revenue.values, true);
    lineChart("chartMonthly", analytics.monthly.labels, analytics.monthly.fees);
    barChart("chartSpenders", analytics.spenders.labels, analytics.spenders.values, true);
    barChart("chartReuse", analytics.reuse.labels, analytics.reuse.values, false);
    barChart("chartPlatforms", analytics.platforms.labels, analytics.platforms.values, true);
    const utilisationTotal = (analytics.utilisation.values || []).reduce(function (sum, value) {
        return sum + Number(value || 0);
    }, 0);
    if (utilisationTotal > 0) {
        doughnutChart("chartUtilisation", analytics.utilisation.labels, analytics.utilisation.values);
    }
})();
