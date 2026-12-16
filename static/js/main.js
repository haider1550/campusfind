// CampusFind - small UI helpers (no framework needed)
document.addEventListener("DOMContentLoaded", function () {
  // Mobile sidebar toggle
  var toggle = document.getElementById("sidebarToggle");
  var sidebar = document.getElementById("sidebar");
  if (toggle && sidebar) {
    toggle.addEventListener("click", function () { sidebar.classList.toggle("open"); });
  }

  // Auto-dismiss success / info alerts after 6 seconds
  document.querySelectorAll(".alert.auto-dismiss").forEach(function (el) {
    setTimeout(function () {
      if (window.bootstrap) { bootstrap.Alert.getOrCreateInstance(el).close(); }
    }, 6000);
  });

  // Confirm dialogs: <form data-confirm="Are you sure?">
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (!window.confirm(form.dataset.confirm)) { e.preventDefault(); e.stopImmediatePropagation(); }
    });
  });

  // Loading state on submit buttons (prevents double submits)
  document.querySelectorAll("form").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (e.defaultPrevented) { return; }
      var btn = form.querySelector("button[type=submit].js-loading");
      if (btn) {
        btn.classList.add("is-loading");
        btn.dataset.original = btn.innerHTML;
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Please wait...';
      }
    });
  });

  // Image preview for file inputs: <input type="file" data-preview="#previewId">
  document.querySelectorAll("input[type=file][data-preview]").forEach(function (input) {
    input.addEventListener("change", function () {
      var img = document.querySelector(input.dataset.preview);
      if (!img) { return; }
      var file = input.files && input.files[0];
      if (file && file.type.indexOf("image/") === 0) {
        img.src = URL.createObjectURL(file);
        img.style.display = "block";
      } else { img.style.display = "none"; }
    });
  });
});
