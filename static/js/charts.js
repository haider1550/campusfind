// Draws every chart whose data is supplied through <script id="chart-data" type="application/json">
document.addEventListener("DOMContentLoaded", function () {
  var dataEl = document.getElementById("chart-data");
  if (!dataEl || !window.Chart) { return; }
  var data = JSON.parse(dataEl.textContent);
  var navy = "#13315c", blue = "#2d6cdf", amber = "#f4a62a", green = "#27ae60", red = "#e74c3c", gray = "#9db0cc";
  Chart.defaults.font.family = "Inter, 'Segoe UI', system-ui, sans-serif";
  Chart.defaults.plugins.legend.labels.usePointStyle = true;
  var common = { responsive: true, maintainAspectRatio: false };

  function mount(id, config) {
    var el = document.getElementById(id);
    if (el) { new Chart(el, config); }
  }

  if (data.monthly) {
    mount("chartMonthly", {
      type: "bar",
      data: { labels: data.monthly.labels, datasets: [
        { label: "Lost", data: data.monthly.lost, backgroundColor: navy, borderRadius: 6 },
        { label: "Found", data: data.monthly.found, backgroundColor: amber, borderRadius: 6 }] },
      options: Object.assign({}, common, { scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } })
    });
  }
  if (data.categories) {
    mount("chartCategories", {
      type: "bar",
      data: { labels: data.categories.labels, datasets: [{ label: "Lost reports", data: data.categories.values, backgroundColor: blue, borderRadius: 6 }] },
      options: Object.assign({}, common, { indexAxis: "y", plugins: { legend: { display: false } }, scales: { x: { beginAtZero: true, ticks: { precision: 0 } } } })
    });
  }
  if (data.claims) {
    mount("chartClaims", {
      type: "doughnut",
      data: { labels: data.claims.labels, datasets: [{ data: data.claims.values, backgroundColor: [gray, blue, green, red], borderWidth: 0 }] },
      options: Object.assign({}, common, { cutout: "62%", plugins: { legend: { position: "bottom" } } })
    });
  }
  if (data.status) {
    mount("chartStatus", {
      type: "doughnut",
      data: { labels: data.status.labels, datasets: [{ data: data.status.values, backgroundColor: [blue, green, amber], borderWidth: 0 }] },
      options: Object.assign({}, common, { cutout: "62%", plugins: { legend: { position: "bottom" } } })
    });
  }
});
