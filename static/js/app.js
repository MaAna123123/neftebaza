/* Небольшой набор UI-скриптов: меню, сообщения, подсказки по цене.
   AI-EDIT: DeepSeek V4.1 Flash Free | 2026-12-01 */
(function () {
  "use strict";

  // Мобильное меню
  function setNav(open) {
    document.body.classList.toggle("nav-open", open);
    document.querySelectorAll("[data-nav-toggle]").forEach(function (btn) {
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  document.addEventListener("click", function (event) {
    var toggle = event.target.closest("[data-nav-toggle]");
    if (toggle) {
      setNav(!document.body.classList.contains("nav-open"));
      return;
    }
    if (document.body.classList.contains("nav-open") &&
        !event.target.closest(".sidebar")) {
      setNav(false);
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && document.body.classList.contains("nav-open")) {
      setNav(false);
      var toggle = document.querySelector("[data-nav-toggle]");
      if (toggle) toggle.focus();
    }
  });

  document.querySelectorAll(".sidebar .nav-link").forEach(function (link) {
    link.addEventListener("click", function () {
      if (window.matchMedia("(max-width: 1024px)").matches) setNav(false);
    });
  });

  // Закрытие уведомлений
  document.addEventListener("click", function (event) {
    var close = event.target.closest(".alert .close");
    if (close) {
      close.closest(".alert").remove();
    }
  });

  // Автоскрытие сообщений через 6 секунд
  window.setTimeout(function () {
    document.querySelectorAll(".messages .alert").forEach(function (node) {
      node.style.transition = "opacity .4s ease";
      node.style.opacity = "0";
      window.setTimeout(function () { node.remove(); }, 420);
    });
  }, 6000);

  // Форма операции: подсказка остатка по резервуару + сумма
  var tankSelect = document.getElementById("id_tank");
  var qtyInput = document.getElementById("id_quantity");
  var priceInput = document.getElementById("id_price");
  var hint = document.getElementById("tank-hint");

  function updateHint() {
    if (!tankSelect || !hint) return;
    var option = tankSelect.options[tankSelect.selectedIndex];
    if (!option || !option.value) {
      hint.textContent = "";
      return;
    }
    var stock = option.dataset.stock || "0";
    var capacity = option.dataset.capacity || "0";
    var product = option.dataset.product || "";
    hint.textContent = product + ": в наличии " + stock + " л из " + capacity + " л";
  }

  if (tankSelect) {
    tankSelect.addEventListener("change", function () {
      updateHint();
      var option = tankSelect.options[tankSelect.selectedIndex];
      if (priceInput && option && option.dataset.price &&
          (!priceInput.value || priceInput.value === "0" || priceInput.value === "0.00")) {
        priceInput.value = option.dataset.price;
      }
    });
    updateHint();
  }

  // Блокировка кнопки отправки (защита от двойного клика)
  document.querySelectorAll("form[data-guard]").forEach(function (form) {
    form.addEventListener("submit", function () {
      var button = form.querySelector("button[type=submit]");
      if (button) {
        button.disabled = true;
        button.textContent = "Сохранение…";
      }
    });
  });
})();
