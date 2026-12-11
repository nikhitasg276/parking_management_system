/* Global UI Helpers: Sidebar Collapse, Live Clock, and Toast Helpers */

document.addEventListener("DOMContentLoaded", () => {
    const sidebar = document.getElementById("appSidebar");
    const mainContent = document.getElementById("mainContent");
    const toggleBtn = document.getElementById("sidebarToggleBtn");

    if (toggleBtn && sidebar && mainContent) {
        const savedState = localStorage.getItem("smartpark_sidebar_collapsed");
        if (savedState === "true" && window.innerWidth >= 992) {
            sidebar.classList.add("collapsed");
            mainContent.classList.add("expanded");
        }

        toggleBtn.addEventListener("click", () => {
            if (window.innerWidth < 992) {
                sidebar.classList.toggle("mobile-open");
            } else {
                sidebar.classList.toggle("collapsed");
                mainContent.classList.toggle("expanded");
                localStorage.setItem(
                    "smartpark_sidebar_collapsed",
                    sidebar.classList.contains("collapsed") ? "true" : "false"
                );
            }
        });
    }

    const clockEl = document.getElementById("liveClock");
    if (clockEl) {
        const updateClock = () => {
            const now = new Date();
            clockEl.textContent = now.toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
            });
        };
        updateClock();
        setInterval(updateClock, 1000);
    }
});
