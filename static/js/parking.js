/* Live Parking Monitor Grid & Exit Fee Preview Helper */

document.addEventListener("DOMContentLoaded", () => {
    const gridEl = document.getElementById("liveParkingGrid");
    if (gridEl) {
        const floorSel = document.getElementById("filterFloor");
        const zoneSel = document.getElementById("filterZone");
        const catSel = document.getElementById("filterCategory");
        const statusSel = document.getElementById("filterStatus");
        const searchInp = document.getElementById("filterSearch");
        const refreshBtn = document.getElementById("refreshMonitorBtn");
        const lastSyncEl = document.getElementById("monitorLastSync");

        const statusClassMap = {
            AVAILABLE: { tile: "tile-available", badge: "status-available", dot: "dot-available" },
            OCCUPIED: { tile: "tile-occupied", badge: "status-occupied", dot: "dot-occupied" },
            RESERVED: { tile: "tile-reserved", badge: "status-reserved", dot: "dot-reserved" },
            MAINTENANCE: { tile: "tile-maintenance", badge: "status-maintenance", dot: "dot-maintenance" },
        };

        async function loadLiveGrid() {
            const params = new URLSearchParams({
                floor: floorSel ? floorSel.value : "",
                zone: zoneSel ? zoneSel.value : "",
                category: catSel ? catSel.value : "",
                status: statusSel ? statusSel.value : "",
                search: searchInp ? searchInp.value : "",
            });
            try {
                const resp = await fetch(`/api/live-monitor?${params.toString()}`);
                const data = await resp.json();
                if (!data.success) return;

                if (lastSyncEl) lastSyncEl.textContent = "Synced " + data.timestamp;
                const s = data.summary;
                const setTxt = (id, val) => {
                    const el = document.getElementById(id);
                    if (el) el.textContent = val;
                };
                setTxt("monAvailCount", s.available);
                setTxt("monOccCount", s.occupied);
                setTxt("monResCount", s.reserved);
                setTxt("monMaintCount", s.maintenance);

                gridEl.innerHTML = "";
                if (!data.slots.length) {
                    gridEl.innerHTML = `<div class="text-muted py-4">No parking slots match the active filters.</div>`;
                    return;
                }

                data.slots.forEach((slot) => {
                    const cls = statusClassMap[slot.slot_status] || statusClassMap.AVAILABLE;
                    const tile = document.createElement("div");
                    tile.className = `slot-tile ${cls.tile}`;
                    tile.innerHTML = `
                        <div class="d-flex justify-content-between align-items-center mb-2">
                            <span class="fw-bold fs-6 text-dark">${slot.slot_number}</span>
                            <span class="slot-dot ${cls.dot}"></span>
                        </div>
                        <div class="small text-muted mb-1">${slot.parking_floor} • ${slot.parking_zone}</div>
                        <div class="small fw-semibold text-primary mb-2">${slot.vehicle_category.replace(/_/g, " ")}</div>
                        <span class="status-badge ${cls.badge} mb-2">${slot.slot_status}</span>
                        <div class="small text-truncate mt-1">
                            ${slot.current_vehicle_reg ? `<i class="bi bi-car-front me-1"></i><strong>${slot.current_vehicle_reg}</strong>` : `<span class="text-muted">₹${slot.hourly_rate}/hr</span>`}
                        </div>
                        ${slot.entry_time ? `<div class="text-muted" style="font-size:0.72rem;">In: ${slot.entry_time}</div>` : ""}
                    `;
                    tile.addEventListener("click", () => openSlotDetailModal(slot));
                    gridEl.appendChild(tile);
                });
            } catch (err) {
                console.error("Monitor refresh error:", err);
            }
        }

        function openSlotDetailModal(slot) {
            const modalEl = document.getElementById("slotDetailModal");
            if (!modalEl) return;
            document.getElementById("modalSlotTitle").textContent = `Slot ${slot.slot_number} (${slot.slot_status})`;
            document.getElementById("modalSlotBody").innerHTML = `
                <table class="table table-sm mb-0">
                    <tr><th>Floor / Zone</th><td>${slot.parking_floor} / ${slot.parking_zone}</td></tr>
                    <tr><th>Category</th><td>${slot.vehicle_category.replace(/_/g, " ")}</td></tr>
                    <tr><th>Hourly Rate</th><td>₹${slot.hourly_rate}</td></tr>
                    <tr><th>Current Vehicle</th><td>${slot.current_vehicle_reg || "None"}</td></tr>
                    <tr><th>Ticket ID</th><td>${slot.ticket_id || "None"}</td></tr>
                    <tr><th>Entry Time</th><td>${slot.entry_time || "-"}</td></tr>
                    <tr><th>Notes</th><td>${slot.notes || "-"}</td></tr>
                </table>
            `;
            const adminForm = document.getElementById("modalSlotAdminControls");
            if (adminForm) {
                document.getElementById("modalSlotId").value = slot.id;
                adminForm.style.display = slot.slot_status === "OCCUPIED" ? "none" : "flex";
            }
            new bootstrap.Modal(modalEl).show();
        }

        const statusUpdateBtn = document.getElementById("modalUpdateStatusBtn");
        if (statusUpdateBtn) {
            statusUpdateBtn.addEventListener("click", async () => {
                const slotId = document.getElementById("modalSlotId").value;
                const status = document.getElementById("modalNewStatus").value;
                const resp = await fetch("/api/live-monitor/status", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ slot_id: slotId, status }),
                });
                const res = await resp.json();
                if (res.success) {
                    bootstrap.Modal.getInstance(document.getElementById("slotDetailModal")).hide();
                    loadLiveGrid();
                } else {
                    alert(res.error || "Unable to update slot status.");
                }
            });
        }

        [floorSel, zoneSel, catSel, statusSel].forEach((el) => {
            if (el) el.addEventListener("change", loadLiveGrid);
        });
        if (searchInp) searchInp.addEventListener("input", loadLiveGrid);
        if (refreshBtn) refreshBtn.addEventListener("click", loadLiveGrid);

        loadLiveGrid();
        setInterval(loadLiveGrid, 10000);
    }

    // Vehicle Exit Quick Fill buttons
    document.querySelectorAll(".quick-exit-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            const inp = document.getElementById("exitIdentifierInput");
            if (inp) {
                inp.value = btn.dataset.ticket;
                inp.focus();
            }
        });
    });
});
