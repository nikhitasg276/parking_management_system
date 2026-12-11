/* Parking Analytics Chart.js Visualizations */

document.addEventListener("DOMContentLoaded", () => {
    const node = document.getElementById("analyticsDataJson");
    if (!node || typeof Chart === "undefined") return;

    const data = JSON.parse(node.textContent);

    const hourlyCtx = document.getElementById("analyticsHourlyChart");
    if (hourlyCtx) {
        new Chart(hourlyCtx, {
            type: "bar",
            data: {
                labels: Object.keys(data.hourly_distribution),
                datasets: [{
                    label: "Vehicle Arrivals",
                    data: Object.values(data.hourly_distribution),
                    backgroundColor: "#2563eb",
                    borderRadius: 4,
                }],
            },
            options: { responsive: true, maintainAspectRatio: false },
        });
    }

    const revCtx = document.getElementById("analyticsRevenueChart");
    if (revCtx) {
        new Chart(revCtx, {
            type: "line",
            data: {
                labels: data.daily_revenue.labels,
                datasets: [{
                    label: "Daily Revenue (INR)",
                    data: data.daily_revenue.values,
                    borderColor: "#14b8a6",
                    backgroundColor: "rgba(20,184,166,0.14)",
                    fill: true,
                    tension: 0.35,
                }],
            },
            options: { responsive: true, maintainAspectRatio: false },
        });
    }

    const catCtx = document.getElementById("analyticsCategoryChart");
    if (catCtx) {
        new Chart(catCtx, {
            type: "doughnut",
            data: {
                labels: Object.keys(data.category_distribution).map((k) => k.replace(/_/g, " ")),
                datasets: [{
                    data: Object.values(data.category_distribution),
                    backgroundColor: ["#14b8a6", "#2563eb", "#0ea5e9", "#0b1c39", "#f59e0b"],
                }],
            },
            options: { responsive: true, maintainAspectRatio: false },
        });
    }

    const floorCtx = document.getElementById("analyticsFloorChart");
    if (floorCtx) {
        new Chart(floorCtx, {
            type: "bar",
            data: {
                labels: data.floor_comparison.map((f) => f.floor),
                datasets: [
                    {
                        label: "Total Slots",
                        data: data.floor_comparison.map((f) => f.total_slots),
                        backgroundColor: "#0b1c39",
                    },
                    {
                        label: "Historical Sessions",
                        data: data.floor_comparison.map((f) => f.historical_sessions),
                        backgroundColor: "#14b8a6",
                    },
                ],
            },
            options: { responsive: true, maintainAspectRatio: false },
        });
    }
});
