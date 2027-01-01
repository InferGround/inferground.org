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

  // 7. Adaptive Vector Diagram Lightbox (true layout-width scaling for crisp mobile zoom)
  var diagramFigures = document.querySelectorAll("[data-diagram]");
  if (diagramFigures.length > 0) {
    var isZh = (document.documentElement.lang || "").toLowerCase().indexOf("zh") === 0;
    var labels = isZh
      ? {
          fit: "适配",
          close: "关闭 ✕",
          hint: "单指拖动浏览 · 双指捏合或点击 + / − 无损矢量缩放（重绘清晰文字）· 双击快速缩放",
        }
      : {
          fit: "Fit",
          close: "Close ✕",
          hint: "Drag to pan · Pinch or tap + / − for lossless vector zoom (crisp text re-render) · Double-tap to toggle",
        };

    var lb = document.createElement("div");
    lb.className = "diagram-lightbox";
    lb.setAttribute("hidden", "");
    lb.setAttribute("role", "dialog");
    lb.setAttribute("aria-modal", "true");
    lb.innerHTML =
      '<div class="diagram-lb-toolbar">' +
      '  <div class="diagram-lb-top">' +
      '    <div class="diagram-lb-title" data-lb-title></div>' +
      '    <button type="button" class="diagram-lb-btn diagram-lb-btn-close" data-lb-close>' + labels.close + "</button>" +
      "  </div>" +
      '  <div class="diagram-lb-controls">' +
      '    <button type="button" class="diagram-lb-btn" data-lb-zoom-out aria-label="Zoom out">−</button>' +
      '    <span class="diagram-lb-pct" data-lb-pct>100%</span>' +
      '    <button type="button" class="diagram-lb-btn" data-lb-zoom-in aria-label="Zoom in">+</button>' +
      '    <button type="button" class="diagram-lb-btn" data-lb-fit>' + labels.fit + "</button>" +
      '    <button type="button" class="diagram-lb-btn" data-lb-preset="1">100%</button>' +
      '    <button type="button" class="diagram-lb-btn" data-lb-preset="2">200%</button>' +
      "  </div>" +
      "</div>" +
      '<div class="diagram-lb-viewport" data-lb-viewport>' +
      '  <div class="diagram-lb-canvas" data-lb-canvas></div>' +
      "</div>" +
      '<div class="diagram-lb-footer">' + labels.hint + "</div>";
    document.body.appendChild(lb);

    var lbTitle = lb.querySelector("[data-lb-title]");
    var lbPct = lb.querySelector("[data-lb-pct]");
    var lbViewport = lb.querySelector("[data-lb-viewport]");
    var lbCanvas = lb.querySelector("[data-lb-canvas]");

    var curVbW = 920;
    var curVbH = 600;
    var curScale = 1.0;
    var minScale = 0.35;
    var maxScale = 4.0;
    var activeSvg = null;

    function clamp(v, lo, hi) {
      return Math.max(lo, Math.min(hi, v));
    }

    function computeFitScale() {
      var pad = window.innerWidth <= 760 ? 20 : 40;
      var availW = Math.max(240, lbViewport.clientWidth - pad);
      var availH = Math.max(200, lbViewport.clientHeight - pad);
      return clamp(Math.min(availW / curVbW, availH / curVbH), minScale, 1.5);
    }

    function applyVectorScale(nextScale, anchorClientX, anchorClientY) {
      if (!activeSvg) return;
      var prevScale = curScale;
      var clamped = clamp(nextScale, minScale, maxScale);
      var rect = lbViewport.getBoundingClientRect();
      var cx = typeof anchorClientX === "number" ? anchorClientX - rect.left : lbViewport.clientWidth / 2;
      var cy = typeof anchorClientY === "number" ? anchorClientY - rect.top : lbViewport.clientHeight / 2;

      var relX = (lbViewport.scrollLeft + cx) / Math.max(1, curVbW * prevScale);
      var relY = (lbViewport.scrollTop + cy) / Math.max(1, curVbH * prevScale);

      curScale = clamped;
      var targetW = Math.round(curVbW * curScale);
      var targetH = Math.round(curVbH * curScale);

      // Update BOTH layout width/height attributes and CSS dimensions (no transform: scale)
      // so mobile Safari/WeChat/Chrome re-rasterize vector paths & text sharply at full DPR.
      activeSvg.setAttribute("width", String(targetW));
      activeSvg.setAttribute("height", String(targetH));
      activeSvg.style.width = targetW + "px";
      activeSvg.style.height = targetH + "px";
      lbCanvas.style.width = targetW + "px";
      lbCanvas.style.height = targetH + "px";
      lbPct.textContent = Math.round(curScale * 100) + "%";

      lbViewport.scrollLeft = Math.max(0, Math.round(relX * targetW - cx));
      lbViewport.scrollTop = Math.max(0, Math.round(relY * targetH - cy));
    }

    function openLightbox(fig) {
      var origSvg = fig.querySelector("svg");
      if (!origSvg) return;
      curVbW = parseFloat(fig.getAttribute("data-vb-w")) || 920;
      curVbH = parseFloat(fig.getAttribute("data-vb-h")) || 600;
      lbTitle.textContent = fig.getAttribute("data-diagram-title") || "";

      // Rewrite scoped IDs so lightbox SVG never collides with inline page SVG IDs in WebKit
      var clonedHtml = origSvg.outerHTML
        .replace(/igd(\d+)-/g, "iglb-$1-")
        .replace(/\bigd(\d+)\b/g, "iglb-$1");
      lbCanvas.innerHTML = clonedHtml;
      activeSvg = lbCanvas.querySelector("svg");

      lb.removeAttribute("hidden");
      document.body.classList.add("diagram-lb-open");

      // On mobile screens, open directly at crisp 100% native vector width (920px) so text is immediately readable;
      // on desktop, fit comfortably up to 125%.
      var fit = computeFitScale();
      var initial = window.innerWidth <= 760 ? Math.max(1.0, fit) : clamp(fit, 0.85, 1.25);
      curScale = initial;
      applyVectorScale(initial);
      lbViewport.scrollLeft = 0;
      lbViewport.scrollTop = 0;
    }

    function closeLightbox() {
      lb.setAttribute("hidden", "");
      document.body.classList.remove("diagram-lb-open");
      lbCanvas.innerHTML = "";
      activeSvg = null;
    }

    diagramFigures.forEach(function (fig) {
      fig.querySelectorAll("[data-diagram-open]").forEach(function (trigger) {
        trigger.addEventListener("click", function () {
          openLightbox(fig);
        });
        if (trigger.tagName !== "BUTTON") {
          trigger.addEventListener("keydown", function (e) {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              openLightbox(fig);
            }
          });
        }
      });
    });

    lb.querySelector("[data-lb-close]").addEventListener("click", closeLightbox);
    lb.querySelector("[data-lb-zoom-in]").addEventListener("click", function () {
      applyVectorScale(curScale * 1.3);
    });
    lb.querySelector("[data-lb-zoom-out]").addEventListener("click", function () {
      applyVectorScale(curScale / 1.3);
    });
    lb.querySelector("[data-lb-fit]").addEventListener("click", function () {
      applyVectorScale(computeFitScale());
      lbViewport.scrollLeft = 0;
      lbViewport.scrollTop = 0;
    });
    lb.querySelectorAll("[data-lb-preset]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        applyVectorScale(parseFloat(btn.getAttribute("data-lb-preset")) || 1.0);
      });
    });

    document.addEventListener("keydown", function (e) {
      if (lb.hasAttribute("hidden")) return;
      if (e.key === "Escape") closeLightbox();
      else if (e.key === "+" || e.key === "=") applyVectorScale(curScale * 1.25);
      else if (e.key === "-") applyVectorScale(curScale / 1.25);
      else if (e.key === "0") applyVectorScale(computeFitScale());
    });

    // Desktop Ctrl/Meta+wheel zoom + drag-to-pan
    lbViewport.addEventListener(
      "wheel",
      function (e) {
        if (e.ctrlKey || e.metaKey) {
          e.preventDefault();
          var factor = e.deltaY < 0 ? 1.15 : 1 / 1.15;
          applyVectorScale(curScale * factor, e.clientX, e.clientY);
        }
      },
      { passive: false }
    );

    var dragState = null;
    lbViewport.addEventListener("mousedown", function (e) {
      if (e.button !== 0) return;
      dragState = {
        x: e.clientX,
        y: e.clientY,
        sl: lbViewport.scrollLeft,
        st: lbViewport.scrollTop,
      };
      lbViewport.classList.add("is-dragging");
    });
    window.addEventListener("mousemove", function (e) {
      if (!dragState) return;
      lbViewport.scrollLeft = dragState.sl - (e.clientX - dragState.x);
      lbViewport.scrollTop = dragState.st - (e.clientY - dragState.y);
    });
    window.addEventListener("mouseup", function () {
      if (!dragState) return;
      dragState = null;
      lbViewport.classList.remove("is-dragging");
    });

    // Mobile two-finger pinch-to-zoom (true vector layout re-render) + double-tap toggle
    var pinchState = null;
    var pinchRaf = 0;
    var pendingPinch = null;
    var lastTapTs = 0;

    lbViewport.addEventListener(
      "touchstart",
      function (e) {
        if (e.touches.length === 2) {
          var t0 = e.touches[0];
          var t1 = e.touches[1];
          pinchState = {
            dist: Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY) || 1,
            startScale: curScale,
          };
        } else if (e.touches.length === 1) {
          var now = Date.now();
          if (now - lastTapTs < 300) {
            var fit = computeFitScale();
            var next = curScale > fit * 1.35 ? fit : Math.max(1.6, fit * 2.2);
            applyVectorScale(next, e.touches[0].clientX, e.touches[0].clientY);
            lastTapTs = 0;
          } else {
            lastTapTs = now;
          }
        }
      },
      { passive: true }
    );

    lbViewport.addEventListener(
      "touchmove",
      function (e) {
        if (e.touches.length === 2 && pinchState) {
          e.preventDefault();
          var t0 = e.touches[0];
          var t1 = e.touches[1];
          var dist = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY) || 1;
          var mx = (t0.clientX + t1.clientX) / 2;
          var my = (t0.clientY + t1.clientY) / 2;
          pendingPinch = {
            scale: pinchState.startScale * (dist / pinchState.dist),
            mx: mx,
            my: my,
          };
          if (!pinchRaf) {
            pinchRaf = window.requestAnimationFrame(function () {
              pinchRaf = 0;
              if (pendingPinch) {
                applyVectorScale(pendingPinch.scale, pendingPinch.mx, pendingPinch.my);
                pendingPinch = null;
              }
            });
          }
        }
      },
      { passive: false }
    );

    lbViewport.addEventListener(
      "touchend",
      function (e) {
        if (e.touches.length < 2) {
          pinchState = null;
        }
      },
      { passive: true }
    );
  }
})();
