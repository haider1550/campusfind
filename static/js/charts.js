// Draws every chart whose data is supplied through <script id="chart-data" type="application/json">
document.addEventListener("DOMContentLoaded", function () {
  var dataEl = document.getElementById("chart-data");
  if (!dataEl || !window.Chart) { return; }
  var data = JSON.parse(dataEl.textContent);
  var navy = "#13315c", blue = "#2f6fed", amber = "#f59e0b", green = "#16a34a", red = "#dc2626", gray = "#9aa4b2";
  Chart.defaults.font.family = "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif";
  Chart.defaults.font.size = 12;
  Chart.defaults.color = "#6b7280";
  Chart.defaults.borderColor = "#e9eef7";
  Chart.defaults.plugins.legend.labels.usePointStyle = true;
  Chart.defaults.plugins.legend.labels.boxWidth = 8;
  Chart.defaults.plugins.legend.labels.boxHeight = 8;
  Chart.defaults.plugins.legend.labels.padding = 14;
  Chart.defaults.plugins.tooltip.padding = 10;
  Chart.defaults.plugins.tooltip.cornerRadius = 8;
  var common = { responsive: true, maintainAspectRatio: false };

  function mount(id, config) {
    var el = document.getElementById(id);
    if (el) { new Chart(el, config); }
  }

  if (data.monthly) {
    mount("chartMonthly", {
      type: "bar",
      data: { labels: data.monthly.labels, datasets: [
        { label: "Lost", data: data.monthly.lost, backgroundColor: navy, hoverBackgroundColor: "#1a4078", borderRadius: 6, maxBarThickness: 28 },
        { label: "Found", data: data.monthly.found, backgroundColor: amber, hoverBackgroundColor: "#d97706", borderRadius: 6, maxBarThickness: 28 }] },
      options: Object.assign({}, common, {
        plugins: { legend: { position: "bottom" } },
        scales: {
          x: { grid: { display: false }, border: { display: false } },
          y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#eef2f7" }, border: { display: false } }
        }
      })
    });
  }
  if (data.categories) {
    mount("chartCategories", {
      type: "bar",
      data: { labels: data.categories.labels, datasets: [{ label: "Lost reports", data: data.categories.values, backgroundColor: blue, hoverBackgroundColor: "#1f57c8", borderRadius: 6, maxBarThickness: 26 }] },
      options: Object.assign({}, common, {
        indexAxis: "y",
        plugins: { legend: { display: false } },
        scales: {
          x: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#eef2f7" }, border: { display: false } },
          y: { grid: { display: false }, border: { display: false } }
        }
      })
    });
  }
  if (data.claims) {
    mount("chartClaims", {
      type: "doughnut",
      data: { labels: data.claims.labels, datasets: [{ data: data.claims.values, backgroundColor: [gray, blue, green, red], borderWidth: 0, hoverOffset: 6 }] },
      options: Object.assign({}, common, { cutout: "64%", plugins: { legend: { position: "bottom" } } })
    });
  }
  if (data.status) {
    mount("chartStatus", {
      type: "doughnut",
      data: { labels: data.status.labels, datasets: [{ data: data.status.values, backgroundColor: [blue, green, amber], borderWidth: 0, hoverOffset: 6 }] },
      options: Object.assign({}, common, { cutout: "64%", plugins: { legend: { position: "bottom" } } })
    });
  }
});
