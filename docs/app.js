(function () {
  "use strict";
  var D = window.MAP_DATA, S = D.scenarios, now = 0, chosen = null;
  var BLACK = "#000000", GREY = "#b0b0b0";
  function el(id) { return document.getElementById(id); }
  function pct(a, b) { return (100 * a / b).toFixed(1) + "%"; }
  function make(tag, text, cls) {
    var e = document.createElement(tag);
    if (text !== undefined) e.textContent = text;
    if (cls) e.className = cls;
    return e;
  }

  // ---- text that comes from the data
  var words = {
    speed: D.speed, hexWidth: D.hexWidth, minBuildings: D.minBuildings, unconnected: D.unconnected,
    total: D.total.toLocaleString("en-GB"),
    limits: S.slice(1).map(function (s) { return s.limit; }).join(", ").replace(/, (\d+)$/, " or $1")
  };
  document.querySelectorAll("[data-v]").forEach(function (e) { e.textContent = words[e.dataset.v]; });

  function color(hex) {
    var t = hex.s[now][3];
    if (t === null) return hex.n > hex.u ? BLACK : GREY;
    for (var i = 0; i < D.breaks.length; i++) if (t <= D.breaks[i]) return D.colors[i];
    return D.colors[D.breaks.length];
  }

  // ---- legend
  function legendRow(c, text, wide) {
    var li = make("li", undefined, wide ? "wide" : ""), i = make("i", undefined, "box");
    i.style.background = c;
    i.style.opacity = 0.85;
    li.append(i, text);
    el("legend").append(li);
  }
  D.colors.forEach(function (c, i) {
    legendRow(c, i < D.breaks.length ? (i ? D.breaks[i - 1] : 0) + "–" + D.breaks[i] + " min" : "Over " + D.breaks[i - 1] + " min");
  });
  legendRow(BLACK, "More than half cannot reach a point", true);
  legendRow(GREY, "No result (not connected to a street)", true);

  // ---- map
  var area = L.latLngBounds(D.area), whole = L.latLngBounds(D.base[0].bounds);
  var map = L.map("map", { zoomSnap: 0.25, maxZoom: 18, maxBounds: whole, maxBoundsViscosity: 1, scrollWheelZoom: false, zoomControl: false });
  L.control.zoom({ position: "topleft" }).addTo(map);
  map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
  map.attributionControl.addAttribution('© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> (ODbL) | Câmara Municipal de Lisboa (CC0)');
  map.on("click focus", function () { map.scrollWheelZoom.enable(); });   // the page scrolls normally until the map is used
  map.getContainer().addEventListener("mouseleave", function () { map.scrollWheelZoom.disable(); });
  ["base", "hex", "street", "area"].forEach(function (n, i) {
    map.createPane(n).style.zIndex = 250 + i * 50;
    if (n !== "hex") map.getPane(n).style.pointerEvents = "none";
  });
  var bases = D.base.map(function (b) { return L.imageOverlay(b.src, b.bounds, { pane: "base", alt: "" }); });
  function pickBase() {
    var big = map.getZoom() > 15.25;
    bases[big ? 1 : 0].addTo(map);
    bases[big ? 0 : 1].remove();
  }
  L.polygon(D.area, { pane: "area", interactive: false, fill: false, color: "#dc0000", weight: 3, dashArray: "9 6" }).addTo(map);

  // ---- hexagons
  var popup = L.popup({ minWidth: 236, maxWidth: 270, autoPanPadding: [12, 12] });
  function minutes(h, k) {
    if (h.s[k][3] !== null) return h.s[k][3].toFixed(1) + " min";
    return h.n > h.u ? "Most cannot reach" : "No result";
  }
  function details(h) {
    var box = make("div"), t = make("table"), s = h.s[now];
    function row(a, b) { var r = make("tr"); r.append(make("th", a), make("td", b)); t.append(r); }
    box.append(make("h3", h.n + " buildings"));
    row("Median time, normal day", minutes(h, 0));
    if (now) row("Median time, " + S[now].name.toLowerCase(), minutes(h, now));
    row("Can reach a point", pct(s[0], h.n));
    row("Own street closed", s[1] + " (" + pct(s[1], h.n) + ")");
    row("Street open, route cut", s[2] + " (" + pct(s[2], h.n) + ")");
    if (h.u) row("Not connected to a street", h.u + " (" + pct(h.u, h.n) + ")");
    box.append(t);
    return box;
  }
  function style(h) {
    var on = h === chosen;
    return { fillColor: color(h), fillOpacity: 0.85, color: on ? "#0072b2" : "#787878", weight: on ? 4 : 0.6 };
  }
  D.hexes.forEach(function (h) {
    h.layer = L.polygon(h.g, Object.assign({ pane: "hex" }, style(h))).addTo(map);
    h.layer.on("click", function (e) {
      L.DomEvent.stopPropagation(e);
      map.scrollWheelZoom.enable();
      popup.setLatLng(h.layer.getBounds().getCenter()).setContent(details(h)).openOn(map);
      var old = chosen;
      chosen = h;
      if (old) old.layer.setStyle(style(old));
      h.layer.setStyle(style(h)).bringToFront();
    });
  });
  map.on("popupclose", function (e) {
    if (e.popup !== popup || !chosen) return;
    var old = chosen;
    chosen = null;
    old.layer.setStyle(style(old));
  });

  // ---- closed streets
  var streets = L.layerGroup();
  function drawStreets() {
    streets.clearLayers();
    var on = el("streets").checked;
    document.body.classList.toggle("show-streets", on);
    el("streetnote").textContent = !on ? "" : now ? S[now].streets.toLocaleString("en-GB") + " street sections closed" : "No streets are closed on a normal day.";
    if (!on || !now) return streets.remove();
    var thin = map.getZoom() < 14.5;
    [0, 1].forEach(function (p) {
      var g = D.streets.filter(function (s) { return s.from <= now && s.p === p; }).map(function (s) { return s.g; });
      L.polyline(g, { pane: "street", interactive: false, color: "#ffffff", weight: thin ? 3.5 : 6 }).addTo(streets);
      L.polyline(g, { pane: "street", interactive: false, color: p ? "#0072b2" : "#d55e00", weight: thin ? 2 : 3 }).addTo(streets);
    });
    streets.addTo(map);
  }
  el("streets").addEventListener("change", drawStreets);

  // ---- meeting points
  var labels = D.points.map(function (p) {
    var m = L.marker(p.g, { icon: L.divIcon({ className: "point", iconSize: [30, 30] }), title: p.name, alt: "Meeting point: " + p.name }).addTo(map);
    var b = make("div");
    b.append(make("h3", p.name), make("p", "Emergency meeting point"));
    m.bindPopup(b);
    m.bindTooltip(make("span", p.short), { permanent: true, direction: "top", offset: [0, -7], className: "label" });
    return { tip: m.getTooltip(), marker: m, first: p.in };
  }).sort(function (a, b) { return b.first - a.first; });
  var SIDES = [["top", [0, -7]], ["bottom", [0, 7]], ["right", [9, 0]], ["left", [-9, 0]]];
  function tidyLabels() {   // try four sides; hide a name only if it fits nowhere (zoom in or tap the point to see it)
    var frame = map.getContainer().getBoundingClientRect();
    var used = [map.getContainer().querySelector(".leaflet-control-zoom").getBoundingClientRect()];
    labels.forEach(function (l) {
      var r = l.marker.getElement().getBoundingClientRect();
      used.push({ owner: l, left: r.left + 5, right: r.right - 5, top: r.top - 3, bottom: r.bottom + 3 });   // keep names away from other points
    });
    labels.forEach(function (l) {
      var e = l.tip.getElement();
      var fits = SIDES.some(function (side) {
        l.tip.options.direction = side[0];
        l.tip.options.offset = side[1];
        l.tip.update();
        var r = e.getBoundingClientRect();
        if (r.left < frame.left || r.right > frame.right || r.top < frame.top || r.bottom > frame.bottom) return false;
        if (used.some(function (u) { return u.owner !== l && r.left < u.right + 1 && r.right > u.left - 1 && r.top < u.bottom && r.bottom > u.top; })) return false;
        used.push(r);
        return true;
      });
      e.style.visibility = fits ? "visible" : "hidden";
    });
  }

  // ---- scenario buttons
  S.forEach(function (s, i) {
    var b = make("button", s.name + (s.limit ? " (<" + s.limit + " m)" : ""));
    b.type = "button";
    b.addEventListener("click", function () { choose(i); });
    el("buttons").append(b);
  });
  function choose(i) {
    now = i;
    Array.from(el("buttons").children).forEach(function (b, k) { b.setAttribute("aria-pressed", String(k === i)); });
    el("reach").textContent = pct(S[i].reach, D.total);
    el("ten").textContent = pct(S[i].ten, D.total);
    D.hexes.forEach(function (h) { h.layer.setStyle(style(h)); });
    if (chosen) popup.setContent(details(chosen));
    drawStreets();
  }

  function fit() {
    map.setMinZoom(0);
    map.fitBounds(area, { padding: [6, 6], animate: false });
    map.setMinZoom(Math.min(map.getZoom(), map.getBoundsZoom(whole)));
  }
  fit();
  pickBase();
  map.on("zoomend", pickBase);   // only after the first view: layers do not exist before it
  map.on("zoomend", drawStreets);
  map.on("zoomend moveend", tidyLabels);
  var width = map.getSize().x;
  window.addEventListener("resize", function () {
    map.invalidateSize();
    if (Math.abs(map.getSize().x - width) > 40) { width = map.getSize().x; fit(); }
  });
  choose(0);
  tidyLabels();
})();