// CampusFind - lightweight UI helpers (no framework needed)
(function () {
  "use strict";

  function ready(callback) {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", callback);
    } else {
      callback();
    }
  }

  ready(function () {
    initSidebar();
    initToasts();
    initConfirmModal();
    initFormLoading();
    initImagePreview();
    initFieldErrors();
    initImageFallbacks();
    initListLoading();
  });

  // ------------------------------------------------------------------ sidebar
  function initSidebar() {
    var shell = document.getElementById("appShell");
    var sidebar = document.getElementById("sidebar");
    if (!sidebar) {
      return;
    }

    var toggle = document.getElementById("sidebarToggle");
    var closeButton = document.getElementById("sidebarClose");
    var backdrop = document.getElementById("sidebarBackdrop");
    var collapseButton = document.getElementById("sidebarCollapse");
    var desktopQuery = window.matchMedia("(min-width: 992px)");

    function setOpen(open) {
      sidebar.classList.toggle("open", open);
      document.body.classList.toggle("sidebar-open", open);
      if (backdrop) {
        backdrop.hidden = !open;
      }
      if (toggle) {
        toggle.setAttribute("aria-expanded", open ? "true" : "false");
      }
      if (open && closeButton) {
        closeButton.focus();
      }
    }

    if (toggle) {
      toggle.addEventListener("click", function () {
        setOpen(!sidebar.classList.contains("open"));
      });
    }
    if (closeButton) {
      closeButton.addEventListener("click", function () {
        setOpen(false);
        if (toggle) {
          toggle.focus();
        }
      });
    }
    if (backdrop) {
      backdrop.addEventListener("click", function () {
        setOpen(false);
      });
    }
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && sidebar.classList.contains("open")) {
        setOpen(false);
        if (toggle) {
          toggle.focus();
        }
      }
    });
    sidebar.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        if (!desktopQuery.matches && sidebar.classList.contains("open")) {
          setOpen(false);
        }
      });
    });
    desktopQuery.addEventListener("change", function (event) {
      if (event.matches) {
        setOpen(false);
      }
    });

    // Collapsible desktop sidebar (icon-only rail), remembered in localStorage
    if (shell && collapseButton) {
      var storageKey = "cf.sidebarCollapsed";

      function readCollapsed() {
        try {
          return window.localStorage.getItem(storageKey) === "1";
        } catch (error) {
          return false;
        }
      }

      function writeCollapsed(collapsed) {
        try {
          window.localStorage.setItem(storageKey, collapsed ? "1" : "0");
        } catch (error) {
          // Storage can be unavailable in private browsing; ignore.
        }
      }

      function applyCollapsed(collapsed) {
        shell.classList.toggle("sidebar-collapsed", collapsed);
        collapseButton.setAttribute("aria-expanded", collapsed ? "false" : "true");
        collapseButton.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
        collapseButton.setAttribute("title", collapsed ? "Expand sidebar" : "Collapse sidebar");
        var icon = collapseButton.querySelector("i");
        if (icon) {
          icon.className = collapsed ? "bi bi-layout-sidebar" : "bi bi-layout-sidebar-inset";
        }
      }

      applyCollapsed(desktopQuery.matches && readCollapsed());
      collapseButton.addEventListener("click", function () {
        var nextState = !shell.classList.contains("sidebar-collapsed");
        applyCollapsed(nextState);
        writeCollapsed(nextState);
      });
      desktopQuery.addEventListener("change", function (event) {
        if (event.matches) {
          applyCollapsed(readCollapsed());
        } else {
          shell.classList.remove("sidebar-collapsed");
          collapseButton.setAttribute("aria-expanded", "true");
        }
      });
    }
  }

  // ------------------------------------------------------------------ toasts
  function initToasts() {
    if (window.bootstrap && window.bootstrap.Toast) {
      document.querySelectorAll(".toast").forEach(function (toastElement) {
        var toast = window.bootstrap.Toast.getOrCreateInstance(toastElement);
        toast.show();
        toastElement.addEventListener("hidden.bs.toast", function () {
          toastElement.remove();
        });
      });
    }

    // Legacy support: any plain alert marked .auto-dismiss still closes itself
    document.querySelectorAll(".alert.auto-dismiss").forEach(function (alertElement) {
      window.setTimeout(function () {
        if (window.bootstrap && window.bootstrap.Alert) {
          window.bootstrap.Alert.getOrCreateInstance(alertElement).close();
        }
      }, 6000);
    });
  }

  // ------------------------------------------------------------------ confirm modal
  function initConfirmModal() {
    var modalElement = document.getElementById("confirmModal");
    var confirmButton = document.getElementById("confirmModalConfirm");
    var confirmIcon = document.getElementById("confirmModalIcon");
    var titleElement = document.getElementById("confirmModalTitle");
    var messageElement = document.getElementById("confirmModalMessage");
    var modal = (modalElement && window.bootstrap && window.bootstrap.Modal)
      ? window.bootstrap.Modal.getOrCreateInstance(modalElement)
      : null;
    var pendingForm = null;
    var pendingSubmitter = null;

    function submitPending() {
      var form = pendingForm;
      var submitter = pendingSubmitter;
      pendingForm = null;
      pendingSubmitter = null;
      if (!form) {
        return;
      }
      form.dataset.confirmed = "1";
      if (typeof form.requestSubmit === "function") {
        if (submitter) {
          form.requestSubmit(submitter);
        } else {
          form.requestSubmit();
        }
      } else {
        form.submit();
      }
    }

    document.addEventListener("submit", function (event) {
      var form = event.target;
      if (!(form instanceof HTMLFormElement)) {
        return;
      }
      if (form.dataset.confirmed === "1") {
        delete form.dataset.confirmed;
        return;
      }
      var submitter = event.submitter || null;
      var message = (submitter && submitter.dataset.confirm) || form.dataset.confirm;
      if (!message) {
        return;
      }
      event.preventDefault();

      if (!modal) {
        if (window.confirm(message)) {
          pendingForm = form;
          pendingSubmitter = submitter;
          submitPending();
        }
        return;
      }

      pendingForm = form;
      pendingSubmitter = submitter;
      var title = (submitter && submitter.dataset.confirmTitle) || form.dataset.confirmTitle || "Please confirm";
      var okText = (submitter && submitter.dataset.confirmOk) || form.dataset.confirmOk || "Confirm";
      var variant = (submitter && submitter.dataset.confirmVariant) || form.dataset.confirmVariant || "danger";
      if (titleElement) {
        titleElement.textContent = title;
      }
      if (messageElement) {
        messageElement.textContent = message;
      }
      if (confirmIcon) {
        confirmIcon.className = "bi " + (variant === "success" ? "bi-check-circle" : variant === "primary" ? "bi-question-circle" : "bi-exclamation-triangle");
        if (confirmIcon.parentElement) {
          confirmIcon.parentElement.className = "confirm-icon confirm-icon-" + variant;
        }
      }
      if (confirmButton) {
        confirmButton.textContent = okText;
        confirmButton.className = "btn btn-" + variant;
      }
      modal.show();
    });

    if (confirmButton) {
      confirmButton.addEventListener("click", function () {
        if (modal) {
          modal.hide();
        }
        submitPending();
      });
    }
    if (modalElement) {
      modalElement.addEventListener("hidden.bs.modal", function () {
        pendingForm = null;
        pendingSubmitter = null;
      });
    }
  }

  // ------------------------------------------------------------------ submit loading state
  function initFormLoading() {
    document.addEventListener("submit", function (event) {
      if (event.defaultPrevented) {
        return;
      }
      var form = event.target;
      if (!(form instanceof HTMLFormElement)) {
        return;
      }
      var button = event.submitter || form.querySelector('button[type="submit"].js-loading, button[type="submit"]');
      if (!button || button.disabled) {
        return;
      }
      // Named submit buttons (for example action=approve) must keep their value.
      if (button.name) {
        return;
      }
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      button.classList.add("is-loading");
      button.innerHTML = '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>Please wait...';
    });
  }

  // ------------------------------------------------------------------ image preview
  function initImagePreview() {
    function findPreview(input) {
      if (input.dataset.preview) {
        return document.querySelector(input.dataset.preview);
      }
      var field = input.closest(".cf-field");
      if (field && field.parentElement) {
        var sibling = field.parentElement.querySelector("img.img-preview");
        if (sibling) {
          return sibling;
        }
      }
      var form = input.closest("form");
      return form ? form.querySelector("img.img-preview") : null;
    }

    document.querySelectorAll('input[type="file"]').forEach(function (input) {
      var preview = findPreview(input);
      if (!preview) {
        return;
      }
      input.addEventListener("change", function () {
        var file = input.files && input.files[0];
        if (file && file.type.indexOf("image/") === 0) {
          if (preview.dataset.objectUrl) {
            URL.revokeObjectURL(preview.dataset.objectUrl);
          }
          var objectUrl = URL.createObjectURL(file);
          preview.dataset.objectUrl = objectUrl;
          preview.src = objectUrl;
          preview.style.display = "block";
          preview.classList.add("is-visible");
        } else {
          if (preview.dataset.objectUrl) {
            URL.revokeObjectURL(preview.dataset.objectUrl);
            delete preview.dataset.objectUrl;
          }
          preview.removeAttribute("src");
          preview.style.display = "none";
          preview.classList.remove("is-visible");
        }
      });
    });
  }

  // ------------------------------------------------------------------ inline field errors
  function initFieldErrors() {
    document.querySelectorAll(".cf-field.has-error").forEach(function (wrapper) {
      var control = wrapper.querySelector(".form-control, .form-select, .form-check-input");
      if (control) {
        control.classList.add("is-invalid");
        control.setAttribute("aria-invalid", "true");
      }
    });
  }

  // ------------------------------------------------------------------ image fallbacks
  function initImageFallbacks() {
    document.querySelectorAll(".item-thumb img, .detail-image-frame img, .report-thumb img").forEach(function (image) {
      image.addEventListener("error", function () {
        image.hidden = true;
      });
    });
  }

  // ------------------------------------------------------------------ list loading skeleton
  function initListLoading() {
    function showSkeleton(gridSelector, skeletonSelector, button) {
      var grid = document.querySelector(gridSelector);
      var skeleton = document.querySelector(skeletonSelector);
      if (!grid || !skeleton) {
        return;
      }
      grid.hidden = true;
      skeleton.hidden = false;
      if (button) {
        button.disabled = true;
        button.classList.add("is-loading");
      }
    }

    document.querySelectorAll("form[data-list-loading]").forEach(function (form) {
      form.addEventListener("submit", function (event) {
        if (event.defaultPrevented) {
          return;
        }
        showSkeleton(form.dataset.listLoading, form.dataset.listSkeleton, form.querySelector('button[type="submit"]'));
      });
    });

    document.querySelectorAll("[data-list-nav]").forEach(function (container) {
      container.addEventListener("click", function (event) {
        if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
          return;
        }
        var link = event.target.closest("a");
        if (!link || link.getAttribute("aria-disabled") === "true") {
          return;
        }
        showSkeleton(container.dataset.listNav, container.dataset.listSkeleton);
      });
    });

    // Restore lists if the browser serves this page from the back/forward cache.
    window.addEventListener("pageshow", function (event) {
      if (!event.persisted) {
        return;
      }
      document.querySelectorAll("[data-list-loading], [data-list-nav]").forEach(function (element) {
        var grid = document.querySelector(element.dataset.listLoading || element.dataset.listNav);
        var skeleton = document.querySelector(element.dataset.listSkeleton);
        if (grid) {
          grid.hidden = false;
        }
        if (skeleton) {
          skeleton.hidden = true;
        }
        var button = element.querySelector('button[type="submit"]');
        if (button) {
          button.disabled = false;
          button.classList.remove("is-loading");
        }
      });
    });
  }
})();
