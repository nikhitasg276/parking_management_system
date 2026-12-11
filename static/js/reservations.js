/* Reservation Available Slot Discovery Helper */

document.addEventListener("DOMContentLoaded", () => {
    const checkBtn = document.getElementById("checkSlotAvailabilityBtn");
    const slotSelect = document.getElementById("reservationSlotSelect");
    const vehicleSelect = document.getElementById("reservationVehicleSelect");
    const categorySelect = document.getElementById("reservationCategorySelect");

    if (vehicleSelect && categorySelect) {
        vehicleSelect.addEventListener("change", () => {
            const opt = vehicleSelect.options[vehicleSelect.selectedIndex];
            if (opt && opt.dataset.category) {
                categorySelect.value = opt.dataset.category;
            }
        });
    }

    if (checkBtn && slotSelect) {
        checkBtn.addEventListener("click", async () => {
            const date = document.getElementById("resDateInput").value;
            const start = document.getElementById("resStartInput").value;
            const end = document.getElementById("resEndInput").value;
            const category = categorySelect.value;
            const zone = document.getElementById("resZoneSelect").value;
            const statusText = document.getElementById("slotAvailabilityStatus");

            const params = new URLSearchParams({
                date,
                start_time: start,
                end_time: end,
                category,
                zone,
            });
            try {
                const resp = await fetch(`/api/reservations/available-slots?${params.toString()}`);
                const data = await resp.json();
                slotSelect.innerHTML = '<option value="">Auto-assign best compatible slot</option>';
                if (!data.success) {
                    if (statusText) statusText.textContent = data.error || "Invalid time window.";
                    return;
                }
                data.slots.forEach((s) => {
                    const opt = document.createElement("option");
                    opt.value = s.id;
                    opt.textContent = `${s.slot_number} (${s.parking_floor} • ${s.parking_zone} • ₹${s.hourly_rate}/hr)`;
                    slotSelect.appendChild(opt);
                });
                if (statusText) {
                    statusText.textContent = `${data.slots.length} conflict-free slot(s) found for selected window.`;
                }
            } catch (err) {
                console.error("Slot check error:", err);
            }
        });
    }
});
