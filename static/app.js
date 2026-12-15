/* inferground.org interactive behaviors (zero dependencies) */

(function () {
  // 1. Theme toggle
  var themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var cur = document.documentElement.getAttribute("data-theme") || "light";
      var next = cur === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      try {
        localStorage.setItem("ig-theme", next);
      } catch (e) {}
    });
  }

  // 2. Mobile navigation
  var navBtn = document.getElementById("nav-toggle");
  var mobileNav = document.getElementById("mobile-nav");
  if (navBtn && mobileNav) {
    navBtn.addEventListener("click", function () {
      var open = mobileNav.hasAttribute("hidden");
      if (open) {
        mobileNav.removeAttribute("hidden");
        navBtn.setAttribute("aria-expanded", "true");
      } else {
        mobileNav.setAttribute("hidden", "");
        navBtn.setAttribute("aria-expanded", "false");
      }
    });
    mobileNav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        mobileNav.setAttribute("hidden", "");
        navBtn.setAttribute("aria-expanded", "false");
      });
    });
  }

  // 2b. Header dropdown menus (click + Escape + outside click)
  var dropdowns = Array.prototype.slice.call(document.querySelectorAll("[data-dropdown]"));
  if (dropdowns.length > 0) {
    dropdowns.forEach(function (dd) {
      var trigger = dd.querySelector(".nav-drop-trigger");
      if (!trigger) return;
      trigger.addEventListener("click", function (e) {
        e.stopPropagation();
        var next = !dd.classList.contains("is-open");
        dropdowns.forEach(function (other) {
          other.classList.remove("is-open");
          var t = other.querySelector(".nav-drop-trigger");
          if (t) t.setAttribute("aria-expanded", "false");
        });
        if (next) {
          dd.classList.add("is-open");
          trigger.setAttribute("aria-expanded", "true");
        }
      });
    });
    document.addEventListener("click", function () {
      dropdowns.forEach(function (dd) {
        dd.classList.remove("is-open");
        var t = dd.querySelector(".nav-drop-trigger");
        if (t) t.setAttribute("aria-expanded", "false");
      });
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        dropdowns.forEach(function (dd) {
          dd.classList.remove("is-open");
          var t = dd.querySelector(".nav-drop-trigger");
          if (t) t.setAttribute("aria-expanded", "false");
        });
      }
    });
  }

  // 3. Benchmark tabs
  document.querySelectorAll("[data-tabs]").forEach(function (tabsRoot) {
    var buttons = tabsRoot.querySelectorAll("[data-tab]");
    var panels = tabsRoot.querySelectorAll("[data-panel]");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = btn.getAttribute("data-tab");
        buttons.forEach(function (b) {
          var active = b === btn;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-selected", active ? "true" : "false");
        });
        panels.forEach(function (p) {
          var match = p.getAttribute("data-panel") === target;
          p.classList.toggle("is-active", match);
          if (match) {
            p.removeAttribute("hidden");
          } else {
            p.setAttribute("hidden", "");
          }
        });
      });
    });
  });

  // 4. Copy code buttons
  document.querySelectorAll("[data-copy-code]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var block = btn.closest(".code-block");
      if (!block) return;
      var codeEl = block.querySelector("pre code");
      if (!codeEl) return;
      var text = codeEl.innerText;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () {
          var prev = btn.textContent;
          btn.textContent = "Copied";
          setTimeout(function () {
            btn.textContent = prev;
          }, 1500);
        });
      }
    });
  });

  // 5. Blog index tag filter & search
  var blogList = document.getElementById("blog-list");
  if (blogList) {
    var items = Array.prototype.slice.call(blogList.querySelectorAll(".blog-list-item"));
    var chips = Array.prototype.slice.call(document.querySelectorAll(".filter-chip[data-tag]"));
    var searchInput = document.getElementById("blog-search");
    var emptyMsg = document.getElementById("blog-empty");
    var activeTag = "all";

    function applyFilter() {
      var query = searchInput ? searchInput.value.trim().toLowerCase() : "";
      var visible = 0;
      items.forEach(function (el) {
        var tags = (el.getAttribute("data-tags") || "").split(",");
        var hay = el.getAttribute("data-search") || "";
        var matchTag = activeTag === "all" || tags.indexOf(activeTag) !== -1;
        var matchQuery = !query || hay.indexOf(query) !== -1;
        var show = matchTag && matchQuery;
        if (show) {
          el.removeAttribute("hidden");
          visible++;
        } else {
          el.setAttribute("hidden", "");
        }
      });
      if (emptyMsg) {
        if (visible === 0) emptyMsg.removeAttribute("hidden");
        else emptyMsg.setAttribute("hidden", "");
      }
    }

    chips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        activeTag = chip.getAttribute("data-tag") || "all";
        chips.forEach(function (c) {
          c.classList.toggle("is-active", c === chip);
        });
        applyFilter();
      });
    });

    if (searchInput) {
      searchInput.addEventListener("input", applyFilter);
    }
  }

  // 6. Sticky TOC active heading highlight
  var tocLinks = document.querySelectorAll(".toc-link");
  if (tocLinks.length > 0 && "IntersectionObserver" in window) {
    var headings = [];
    tocLinks.forEach(function (a) {
      var id = (a.getAttribute("href") || "").replace(/^#/, "");
      var target = id ? document.getElementById(id) : null;
      if (target) headings.push({ id: id, el: target, link: a });
    });

    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            tocLinks.forEach(function (l) { l.classList.remove("is-active"); });
            var match = headings.find(function (h) { return h.el === entry.target; });
            if (match) match.link.classList.add("is-active");
          }
        });
      },
      { rootMargin: "-80px 0px -70% 0px", threshold: 0 }
    );
    headings.forEach(function (h) { observer.observe(h.el); });
  }
})();
