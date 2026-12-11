/* Dashboard Chart.js Visualizations & Real-Time Polling */

document.addEventListener("DOMContentLoaded", () => {
    const dataNode = document.getElementById("dashboardChartData");
    if (!dataNode || typeof Chart === "undefined") return;

    const initialCharts = JSON.parse(dataNode.textContent);
    const chartInstances = {};

    const colors = {
        navy: "#0b1c39",
        blue: "#2563eb",
        teal: "#14b8a6",
        green: "#16a34a",
        red: "#dc2626",
        orange: "#f59e0b",
        slate: "#64748b",
    };

    const doughnutCtx = document.getElementById("slotStatusChart");
    if (doughnutCtx) {
        chartInstances.slotStatus = new Chart(doughnutCtx, {
            type: "doughnut",
            data: {
                labels: initialCharts.slot_status.labels,
                datasets: [{
                    data: initialCharts.slot_status.values,
                    backgroundColor: [colors.green, colors.red, colors.orange, colors.slate],
                    borderWidth: 2,
                    borderColor: "#ffffff",
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "66%",
                plugins: { legend: { position: "bottom" } },
            },
        });
    }

    const catCtx = document.getElementById("categoryChart");
    if (catCtx) {
        chartInstances.category = new Chart(catCtx, {
            type: "bar",
            data: {
                labels: initialCharts.category_distribution.labels,
                datasets: [{
                    label: "Total Slots",
                    data: initialCharts.category_distribution.values,
                    backgroundColor: [colors.teal, colors.blue, "#0ea5e9", colors.navy, "#6366f1"],
                    borderRadius: 8,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } },
            },
        });
    }

    const trafficCtx = document.getElementById("trafficChart");
    if (trafficCtx) {
        chartInstances.traffic = new Chart(trafficCtx, {
            type: "line",
            data: {
                labels: initialCharts.daily_traffic.labels,
                datasets: [
                    {
                        label: "Entries",
                        data: initialCharts.daily_traffic.entries,
                        borderColor: colors.blue,
                        backgroundColor: "rgba(37,99,235,0.12)",
                        fill: true,
                        tension: 0.35,
                    },
                    {
                        label: "Exits",
                        data: initialCharts.daily_traffic.exits,
                        borderColor: colors.teal,
                        backgroundColor: "rgba(20,184,166,0.1)",
                        fill: true,
                        tension: 0.35,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } },
            },
        });
    }

    const revCtx = document.getElementById("revenueTrendChart");
    if (revCtx) {
        chartInstances.revenue = new Chart(revCtx, {
            type: "bar",
            data: {
                labels: initialCharts.daily_revenue.labels,
                datasets: [{
                    label: "Daily Revenue (INR)",
                    data: initialCharts.daily_revenue.values,
                    backgroundColor: colors.teal,
                    borderRadius: 6,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { beginAtZero: true } },
            },
        });
    }

    const occCtx = document.getElementById("hourlyOccupancyChart");
    if (occCtx) {
        chartInstances.hourly = new Chart(occCtx, {
            type: "line",
            data: {
                labels: initialCharts.hourly_occupancy.labels,
                datasets: [{
                    label: "Entries by Hour",
                    data: initialCharts.hourly_occupancy.values,
                    borderColor: colors.navy,
                    backgroundColor: "rgba(11,28,57,0.1)",
                    fill: true,
                    tension: 0.3,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } },
            },
        });
    }

    const monthlyCtx = document.getElementById("monthlyRevenueChart");
    if (monthlyCtx) {
        chartInstances.monthly = new Chart(monthlyCtx, {
            type: "bar",
            data: {
                labels: initialCharts.monthly_revenue.labels,
                datasets: [{
                    label: "Monthly Revenue (INR)",
                    data: initialCharts.monthly_revenue.values,
                    backgroundColor: colors.blue,
                    borderRadius: 6,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { beginAtZero: true } },
            },
        });
    }

    // Periodic live refresh every 15 seconds from SQLite backend
    async function refreshDashboard() {
        try {
            const resp = await fetch("/api/dashboard/metrics");
            if (!resp.ok) return;
            const data = await resp.json();
            if (!data.success) return;

            const k = data.kpis;
            const mapIds = {
                kpiTotalSlots: k.total_slots,
                kpiAvailableSlots: k.available_slots,
                kpiOccupiedSlots: k.occupied_slots,
                kpiReservedSlots: k.reserved_slots,
                kpiMaintenanceSlots: k.maintenance_slots,
                kpiCurrentlyParked: k.currently_parked,
                kpiEnteredToday: k.entered_today,
                kpiExitedToday: k.exited_today,
                kpiRevenueToday: "₹" + Number(k.revenue_today).toFixed(2),
                kpiRevenueMonth: "₹" + Number(k.revenue_month).toFixed(2),
                kpiPendingPayments: "₹" + Number(k.pending_payments_amount).toFixed(2),
                kpiOccupancyPct: k.occupancy_percentage + "%",
            };
            Object.entries(mapIds).forEach(([id, val]) => {
                const el = document.getElementById(id);
                if (el) el.textContent = val;
            });

            if (chartInstances.slotStatus) {
                chartInstances.slotStatus.data.datasets[0].data = data.charts.slot_status.values;
                chartInstances.slotStatus.update("none");
            }
            if (chartInstances.traffic) {
                chartInstances.traffic.data.datasets[0].data = data.charts.daily_traffic.entries;
                chartInstances.traffic.data.datasets[1].data = data.charts.daily_traffic.exits;
                chartInstances.traffic.update("none");
            }
        } catch (err) {
            console.debug("Dashboard auto-refresh skipped:", err);
        }
    }

    setInterval(refreshDashboard, 15000);
});
