/* Jesus Worldwide: shared helpers (no build step, no trackers). */
(function () {
  "use strict";
  var CFG = window.JW_CONFIG || {};
  var LOCAL = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function safeUrl(u) {
    return typeof u === "string" && /^https:\/\//i.test(u.trim()) ? u.trim() : "";
  }
  /* Arrays pass through; strings split on commas/semicolons (for references, only before a book name, so "John 3:16, 18" stays whole). */
  function list(v, refs) {
    if (Array.isArray(v)) return v.map(String).filter(Boolean);
    if (typeof v === "string" && v.trim()) return v.split(refs ? /\s*[;,]\s*(?=[1-3]?\s?[A-Z])/ : /\s*[;,]\s*/).filter(Boolean);
    return [];
  }

  /* ---------- Library catalogue ---------- */
  function itemsOf(data) {
    if (Array.isArray(data)) return data;
    if (data && typeof data === "object") {
      var keys = ["items", "titles", "products", "catalog", "books"];
      for (var i = 0; i < keys.length; i++) if (Array.isArray(data[keys[i]])) return data[keys[i]];
    }
    return [];
  }
  /* Downloads: a single https link, or { pdf: link, epub: link }. Returns [{format, url}]. */
  function downloads(item) {
    var d = item.download, out = [];
    if (typeof d === "string") { if (safeUrl(d)) out.push({ format: (list(item.formats)[0] || "PDF"), url: safeUrl(d) }); }
    else if (d && typeof d === "object") {
      Object.keys(d).forEach(function (k) { if (safeUrl(d[k])) out.push({ format: k.toUpperCase(), url: safeUrl(d[k]) }); });
      out.sort(function (a, b) { return (a.format === "PDF" ? 0 : 1) - (b.format === "PDF" ? 0 : 1); });
    }
    return out;
  }
  function isReady(item) {
    return String(item.status || "").toLowerCase() === "ready" && downloads(item).length > 0;
  }
  function normalise(item) {
    item.slug = String(item.slug || "").toLowerCase().replace(/[^a-z0-9-]/g, "");
    item.formats = list(item.formats);
    item.scripture = list(item.scripture_focus, true);
    item.tags = list(item.tags);
    item.written = String(item.status || "").toLowerCase() === "ready"; // finished, file may not be uploaded yet
    item.ready = isReady(item);
    item.links = downloads(item);
    return item;
  }
  var catalogPromise = null;
  function loadCatalog() {
    if (catalogPromise) return catalogPromise;
    function get(url) {
      return fetch(url, { cache: "no-cache" }).then(function (r) {
        if (!r.ok) throw new Error(url + " " + r.status);
        return r.json();
      });
    }
    catalogPromise = get("/library/catalog.json")
      .then(function (d) { return { items: itemsOf(d), sample: false }; })
      .catch(function (err) {
        if (!LOCAL) throw err;
        return get("/library/sample-catalog.json").then(function (d) { return { items: itemsOf(d), sample: true }; });
      })
      .then(function (res) {
        res.items = res.items.map(normalise).filter(function (i) { return i.slug && i.title; });
        return res;
      });
    return catalogPromise;
  }

  /* Covers: the catalogue may give a file name or a path; covers live in /library/covers/. */
  var PALETTES = [
    ["#E5322D", "#F7871F"], ["#22A84B", "#0E8F86"], ["#1E7FD6", "#1A4FC4"],
    ["#7E57C2", "#F06292"], ["#C2410C", "#F7871F"], ["#0E8F86", "#1E7FD6"]
  ];
  function hash(s) { var h = 0; for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0; return Math.abs(h); }
  function coverHtml(item, big) {
    var src = "";
    if (item.cover) {
      src = safeUrl(item.cover) || "/library/covers/" + encodeURIComponent(String(item.cover).split("/").pop());
    }
    var p = PALETTES[hash(item.category || item.slug) % PALETTES.length];
    var fallback = '<div class="cover-art" style="--c1:' + p[0] + ";--c2:" + p[1] + '" aria-hidden="true">' +
      '<span class="cover-cat">' + esc(item.category || "Free library") + "</span>" +
      '<span class="cover-title">' + esc(item.title) + "</span>" +
      '<img src="/assets/logo.svg" alt="" width="34" height="34"></div>';
    if (!src) return '<div class="cover">' + fallback + "</div>";
    return '<div class="cover">' + fallback +
      '<img class="cover-img" src="' + esc(src) + '" alt="Cover of ' + esc(item.title) + '" loading="' + (big ? "eager" : "lazy") +
      '" width="400" height="600" onerror="this.remove()"></div>';
  }

  /* ---------- Giving ---------- */
  function donateUrl(cause) { return safeUrl(cause && cause.donate_url) || safeUrl(CFG.donateUrl); }
  /* Any element with data-donate becomes a working Give button, or a gentle "opens soon" note. */
  function wireDonate(root) {
    (root || document).querySelectorAll("[data-donate]").forEach(function (el) {
      var url = el.getAttribute("data-donate-url") || safeUrl(CFG.donateUrl);
      if (url) {
        el.setAttribute("href", url);
        el.setAttribute("rel", "noopener");
        el.setAttribute("target", "_blank");
        el.classList.remove("pending");
      } else if (el.hasAttribute("data-donate-direct")) {
        el.setAttribute("href", "/donate");
      }
    });
  }

  /* ---------- Small page helpers ---------- */
  function copyLink(btn, url) {
    var done = function () { var t = btn.textContent; btn.textContent = "Link copied"; setTimeout(function () { btn.textContent = t; }, 1800); };
    if (navigator.share && /Mobi|Android/i.test(navigator.userAgent)) {
      navigator.share({ title: document.title, url: url }).catch(function () {});
    } else if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, function () { prompt("Copy this link:", url); });
    else prompt("Copy this link:", url);
  }

  document.addEventListener("DOMContentLoaded", function () {
    var y = document.querySelector("[data-year]");
    if (y) y.textContent = new Date().getFullYear();
    wireDonate();
  });

  window.JW = {
    cfg: CFG, local: LOCAL, esc: esc, safeUrl: safeUrl, list: list,
    loadCatalog: loadCatalog, coverHtml: coverHtml,
    donateUrl: donateUrl, wireDonate: wireDonate, copyLink: copyLink
  };
})();
