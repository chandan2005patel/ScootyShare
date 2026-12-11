// ScootyShare - Monthly Ride Analytics

document.addEventListener("DOMContentLoaded", function () {

    const chartElement = document.getElementById("monthlyChart");

    if (!chartElement) {
        return;
    }

    if (typeof Chart === "undefined") {
        console.error("Chart.js library is not loaded.");
        return;
    }

    // Get chart data from HTML
    const labels = JSON.parse(
        chartElement.dataset.labels || "[]"
    );

    const rideData = JSON.parse(
        chartElement.dataset.counts || "[]"
    );

    // Create Monthly Ride Chart
    new Chart(chartElement, {

        type: "bar",

        data: {
            labels: labels,

            datasets: [{
                label: "Total Rides",
                data: rideData,
                backgroundColor: "#2563eb",
                borderRadius: 8,
                barThickness: 35
            }]
        },

        options: {

            responsive: true,
            maintainAspectRatio: false,

            plugins: {
                legend: {
                    display: true
                }
            },

            scales: {
                y: {
                    beginAtZero: true,

                    ticks: {
                        precision: 0
                    }
                }
            }

        }

    });

});