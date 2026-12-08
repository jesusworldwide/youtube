/* The Free Library: list, filters, search and a detail view per title.
   Routes: /library  ·  /library?category=Books&q=prayer  ·  /library/<slug>  */
(function () {
  "use strict";
  var J, items = [], state = { cat: "All", q: "" };
  var $ = function (id) { return document.getElementById(id); };
  var BASE_TITLE = document.title;
  var BASE_DESC = (document.querySelector('meta[name="description"]') || {}).content || "";

  function slugFromPath() {
    var m = location.pathname.match(/^\/library\/([a-z0-9-]+)\/?$/i);
    if (m && !/\.(json|html)$/.test(m[1])) return m[1].toLowerCase();
    return new URLSearchParams(location.search).get("item") || "";
  }

  function card(item) {
    var e = J.esc, href = "/library/" + item.slug;
    var meta = [item.formats.join(" · "), item.pages ? item.pages + " pages" : ""].filter(Boolean).join(" · ");
    var action = item.ready
      ? '<a class="btn small" href="/download/' + item.slug + '">Download free<span class="sr-only">: ' + e(item.title) + "</span></a>"
      : item.written ? '<span class="btn small pending" aria-disabled="true">Download coming soon</span>'
      : '<span class="pill soon">Coming soon</span>';
    return '<article class="book">' +
      '<a class="book-link" href="' + href + '" data-slug="' + item.slug + '">' + J.coverHtml(item) +
      "<h3>" + e(item.title) + "</h3>" + (item.subtitle ? '<p class="sub">' + e(item.subtitle) + "</p>" : "") + "</a>" +
      '<div class="meta-row">' + (item.ready ? '<span class="pill free">Free</span>' : "") + "<span>" + e(meta) + "</span></div>" +
      action + "</article>";
  }

  function matches(item) {
    if (state.cat !== "All" && item.category !== state.cat) return false;
    if (!state.q) return true;
    var hay = [item.title, item.subtitle, item.category, item.description, item.scripture.join(" "), item.tags.join(" ")].join(" ").toLowerCase();
    return state.q.toLowerCase().split(/\s+/).every(function (w) { return hay.indexOf(w) !== -1; });
  }

  function renderList() {
    var shown = items.filter(matches);
    // Ready titles first, then newest.
    shown.sort(function (a, b) { return (b.ready - a.ready) || (b.written - a.written) || String(b.added || "").localeCompare(String(a.added || "")); });
    $("books").innerHTML = shown.map(card).join("") ||
      '<p class="empty">Nothing matches that yet. Try another word, or <a href="/library" data-reset>see every title</a>.</p>';
    var ready = shown.filter(function (i) { return i.ready; }).length;
    $("count").textContent = shown.length + (shown.length === 1 ? " title" : " titles") +
      (ready ? " · " + ready + " ready to download" : "") + (state.cat !== "All" ? " in " + state.cat : "");
    document.querySelectorAll("#chips .chip").forEach(function (c) { c.setAttribute("aria-pressed", String(c.dataset.cat === state.cat)); });
  }

  function renderChips() {
    var cats = [];
    items.forEach(function (i) { if (i.category && cats.indexOf(i.category) === -1) cats.push(i.category); });
    $("chips").innerHTML = ["All"].concat(cats).map(function (c) {
      return '<button type="button" class="chip" data-cat="' + J.esc(c) + '" aria-pressed="false">' + J.esc(c) + "</button>";
    }).join("");
  }

  function syncQuery() {
    var p = new URLSearchParams();
    if (state.cat !== "All") p.set("category", state.cat);
    if (state.q) p.set("q", state.q);
    var qs = p.toString();
    history.replaceState(null, "", "/library" + (qs ? "?" + qs : ""));
  }

  function setMeta(title, desc) {
    document.title = title;
    var m = document.querySelector('meta[name="description"]');
    if (m) m.content = desc;
  }

  function renderDetail(slug) {
    var item = items.filter(function (i) { return i.slug === slug; })[0];
    var e = J.esc, view = $("detail-view");
    $("list-view").hidden = true;
    view.hidden = false;
    if (!item) {
      setMeta("Not found · Jesus Worldwide Library", BASE_DESC);
      view.innerHTML = '<a class="back" href="/library" data-back>← All titles</a><div class="empty"><h1>We couldn’t find that title</h1>' +
        '<p>It may have moved. <a href="/library" data-back>Browse the whole library</a>.</p></div>';
      return;
    }
    setMeta(item.title + " · Free download · Jesus Worldwide", (item.subtitle ? item.subtitle + ". " : "") + (item.description || BASE_DESC));
    var facts = [
      ["Category", item.category],
      ["Format", item.formats.join(", ")],
      ["Length", item.pages ? item.pages + " pages" : ""],
      ["Price", "Free"]
    ].filter(function (f) { return f[1]; });
    var buttons = item.ready
      ? '<a class="btn" href="/download/' + item.slug + '">Download free' + (item.links.length > 1 ? " (" + e(item.links[0].format) + ")" : "") + "</a>" +
        item.links.slice(1).map(function (l) {
          return '<a class="btn ghost" href="/download/' + item.slug + "/" + e(l.format.toLowerCase()) + '">' + e(l.format) + "</a>";
        }).join("")
      : '<span class="btn pending" aria-disabled="true">' + (item.written ? "Download coming soon" : "Coming soon") + "</span>";
    view.innerHTML =
      '<a class="back" href="/library" data-back>← All titles</a>' +
      '<article class="detail">' +
        '<div class="big-cover">' + J.coverHtml(item, true) + "</div>" +
        "<div>" +
          '<p class="eyebrow">' + e(item.category || "Free library") + "</p>" +
          "<h1>" + e(item.title) + "</h1>" +
          (item.subtitle ? '<p class="subtitle">' + e(item.subtitle) + "</p>" : "") +
          '<div class="btn-row">' + buttons + '<button type="button" class="btn ghost" id="share">Share</button></div>' +
          (item.ready ? "" : '<p class="count" style="margin-top:12px">' + (item.written ? "This title is finished; the free download will be here very soon." : "This title is being written and checked. Watch for it on our channel.") + "</p>") +
          '<ul class="facts">' + facts.map(function (f) { return "<li><b>" + e(f[0]) + "</b>" + e(f[1]) + "</li>"; }).join("") + "</ul>" +
          (item.description ? "<p>" + e(item.description) + "</p>" : "") +
          (item.scripture.length ? '<div class="scripture"><b>Scripture focus (KJV)</b><p>' + item.scripture.map(e).join(" · ") + "</p></div>" : "") +
          (item.tags.length ? '<div class="tags">' + item.tags.map(function (t) { return '<a class="pill" href="/library?q=' + encodeURIComponent(t) + '">' + e(t) + "</a>"; }).join("") + "</div>" : "") +
        "</div>" +
      "</article>";
    $("share").addEventListener("click", function () { J.copyLink(this, J.cfg.siteUrl + "/library/" + item.slug); });
    window.scrollTo(0, 0);
  }

  function route() {
    var slug = slugFromPath();
    if (slug) return renderDetail(slug);
    $("detail-view").hidden = true;
    $("list-view").hidden = false;
    setMeta(BASE_TITLE, BASE_DESC);
    var p = new URLSearchParams(location.search);
    state.cat = p.get("category") || "All";
    state.q = p.get("q") || "";
    $("q").value = state.q;
    renderList();
  }

  function go(url) { history.pushState(null, "", url); route(); }

  document.addEventListener("DOMContentLoaded", function () {
    J = window.JW;
    J.loadCatalog().then(function (res) {
      items = res.items;
      if (res.sample) $("sample-note").innerHTML = '<p class="notice"><strong>Local preview:</strong> showing sample titles from <code>website/library/sample-catalog.json</code> because <code>content/library/catalog.json</code> isn’t there yet. The live site never shows these.</p>';
      renderChips();
      route();
    }).catch(function () {
      $("count").textContent = "";
      $("books").innerHTML = '<p class="empty">The library is being prepared. Please check back soon, or watch for new titles on <a href="https://www.youtube.com/@JesusIsWorldwide">our channel</a>.</p>';
      if (slugFromPath()) { $("list-view").hidden = false; }
    });

    $("chips").addEventListener("click", function (ev) {
      var b = ev.target.closest(".chip"); if (!b) return;
      state.cat = b.dataset.cat; syncQuery(); renderList();
    });
    var t;
    $("q").addEventListener("input", function () {
      clearTimeout(t); var v = this.value.trim();
      t = setTimeout(function () { state.q = v; syncQuery(); renderList(); }, 120);
    });
    document.addEventListener("click", function (ev) {
      if (ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey) return;
      var a = ev.target.closest("a[data-slug], a[data-back], a[data-reset]"); if (!a) return;
      ev.preventDefault();
      if (a.dataset.slug) go("/library/" + a.dataset.slug);
      else { state.cat = "All"; state.q = ""; go("/library"); }
    });
    window.addEventListener("popstate", route);
  });
})();
