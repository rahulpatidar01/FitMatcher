const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

// Clothes strip that keeps drifting sideways; pauses on hover.
function marquee(list) {
  const tile = (i) => h("figure", { class: "mtile" }, h("img", { src: Api.image(i.image_url), alt: itemName(i), loading: "lazy" }), h("figcaption", {}, itemName(i)));
  const loop = list.length < 6 ? [...list, ...list, ...list] : list;
  return h("div", { class: "marquee" + (calm ? " still" : "") },
    h("div", { class: "mtrack" }, loop.map(tile), loop.map(tile)));
}

// New | Old tabs: one choice drives both the clothes strip and the outfit slider.
function folderTabs(items, onTab) {
  let tab = "new";
  const holder = h("div");
  const bar = h("div", { class: "row tabs" });
  const count = (key) => items.filter((i) => !!i.is_archived === (key === "old")).length;
  const draw = () => {
    const list = items.filter((i) => !!i.is_archived === (tab === "old"));
    bar.replaceChildren(...[["new", "wardrobe.current"], ["old", "wardrobe.old"]].map(([key, label]) =>
      h("button", { type: "button", class: "btn sm " + (tab === key ? "gold" : "ghost"), "aria-pressed": String(tab === key),
        onclick: () => { if (tab === key) return; tab = key; draw(); onTab(tab); } }, `${t(label)} (${count(key)})`)));
    holder.replaceChildren(list.length ? marquee(list) : empty(tab === "old" ? "empty.old" : "empty.wardrobe"));
  };
  draw();
  return h("div", {}, bar, holder);
}

// Outfit slider: auto-advances, pauses on hover/touch, arrows, dots, swipe.
function slider(cards) {
  let at = 0, timer = null, x0 = null;
  const track = h("div", { class: "strack" }, cards.map((c, i) => h("div", { class: "slide", "aria-hidden": String(i !== 0) }, c)));
  const dots = cards.map((_, i) => h("button", { type: "button", class: "dotb", "aria-label": String(i + 1), onclick: () => go(i) }));
  const go = (n) => {
    at = (n + cards.length) % cards.length;
    track.style.transform = `translateX(${(document.dir === "rtl" ? 1 : -1) * at * 100}%)`;
    [...track.children].forEach((s, i) => s.setAttribute("aria-hidden", String(i !== at)));
    dots.forEach((d, i) => d.classList.toggle("on", i === at));
  };
  const play = () => { stop(); if (!calm && cards.length > 1) timer = setInterval(() => { if (!box.isConnected) return stop(); go(at + 1); }, 2000); };
  const stop = () => { if (timer) clearInterval(timer); timer = null; };
  const arrow = (dir, label) => h("button", { type: "button", class: "arrow " + (dir > 0 ? "next" : "prev"), "aria-label": label, onclick: () => go(at + dir) }, dir > 0 ? "›" : "‹");
  const box = h("div", { class: "slider", onmouseenter: stop, onmouseleave: play, onfocusin: stop, onfocusout: play,
    ontouchstart: (e) => { x0 = e.touches[0].clientX; stop(); },
    ontouchend: (e) => { if (x0 !== null) { const d = e.changedTouches[0].clientX - x0; if (Math.abs(d) > 40) go(at + (d < 0 ? 1 : -1)); } x0 = null; play(); } },
    h("div", { class: "sview" }, track),
    cards.length > 1 ? [arrow(-1, "Previous"), arrow(1, "Next"), h("div", { class: "dotsrow" }, dots)] : "");
  go(0); play();
  return box;
}

startPage(async (content) => {
  const [data, items, favourites, recs] = await Promise.all([
    Api.get("/api/dashboard"), Api.get("/api/clothes"), Api.get("/api/favourites"), Api.get("/api/ai/recommendations")]);
  // Matches per folder, best score first. New and Old are never mixed.
  const rank = (list) => list.slice().sort((a, b) => b.evaluation.total - a.evaluation.total);
  let newBest = recs.results.filter((r) => r.items.every((i) => !i.is_archived));
  if (!newBest.length && items.some((i) => !i.is_archived)) {
    try { newBest = (await Api.post("/api/ai/recommend-outfits", { occasion: "daily" })).results; } catch { newBest = []; }
  }
  const cache = { new: rank(newBest) };
  const sliderHolder = h("div");
  const showSlider = async (folder) => {
    if (!cache[folder]) {
      try { cache[folder] = rank((await Api.post("/api/ai/recommend-outfits", { occasion: "daily", folder })).results); } catch { cache[folder] = []; }
    }
    const list = cache[folder];
    sliderHolder.replaceChildren(list.length ? slider(list.slice(0, 5).map((r, i) =>
      outfitCard(r, { title: `#${i + 1} · ${t("occ." + r.evaluation.occasion_code)}`, details: false })))
      : empty(folder === "old" ? "empty.old" : "empty.recommendations", folder === "old" ? "" : "dash.quickMatch", "recommendations.html"));
  };
  await showSlider("new");
  const fresh = items.filter((i) => !i.is_archived);
  const occasion = select(opts("occ", OCCASIONS), "daily", t("outfit.occasion"));
  const first = (App.user.full_name || "").trim().split(" ")[0];

  const stat = (key, value, href, ic) => h("a", { class: "card stat", href },
    h("span", { class: "ico" }, icon(ic)), h("div", {}, h("strong", {}, String(value)), h("span", { class: "muted small" }, t(key))));
  const section = (titleKey, node, linkKey, href) => h("section", { class: "section" },
    h("div", { class: "row between sechead" }, h("h2", {}, t(titleKey)), linkKey ? h("a", { class: "more", href }, t(linkKey)) : ""), node);
  const cards = (list, map, emptyKey, action, href) => h("div", { class: "grid outfits" },
    list.length ? list.slice(0, 3).map(map) : empty(emptyKey, action, href));

  content.replaceChildren(
    h("div", { class: "hero" }, h("div", { class: "heroText" }, h("h1", {}, first ? t("dash.welcome", { name: first }) : t("dash.hello")), h("p", {}, t("dash.sub")),
      h("div", { class: "row" }, occasion,
        h("button", { class: "btn gold", onclick: () => { location.href = `recommendations.html?occasion=${occasion.value}`; } }, t("dash.quickMatch")))),
      h("div", { class: "heroArt", "aria-hidden": "true" }, icon("hanger"))),
    h("div", { class: "stats" }, stat("dash.clothes", data.counts.clothes, "wardrobe.html", "hanger"),
      stat("dash.old", data.counts.old, "wardrobe.html?tab=old", "wardrobe"),
      stat("dash.outfits", data.counts.outfits, "outfit-details.html", "star"), stat("dash.favourites", data.counts.favourites, "favourites.html", "heart")),
    h("p", { class: "row chips" }, Object.entries(data.categories).map(([c, n]) => h("span", { class: "badge" }, `${t("cat." + c)}: ${n}`))),
    items.length ? "" : section("nav.wardrobe", empty("empty.wardrobe")),
    items.length ? section("dash.clothes", folderTabs(items, showSlider), "nav.wardrobe", "wardrobe.html") : "",
    section("dash.recommended", sliderHolder, "nav.matching", "recommendations.html"),
    section("nav.favourites", cards(favourites, (o) => outfitCard(o, { details: false }), "empty.favourites", "nav.matching", "recommendations.html")),
    section("dash.activity", h("div", { class: "card" }, data.activity.length
      ? h("ul", { class: "list" }, data.activity.map((a) => h("li", {}, h("span", {}, t("act." + a.action)), h("span", { class: "muted small" }, I18n.date(a.at)))))
      : h("p", { class: "muted" }, t("common.none")))),
    h("p", { class: "row section" }, h("a", { class: "btn ghost sm", href: "profile.html" }, t("nav.profile")),
      h("a", { class: "btn ghost sm", href: "settings.html#language" }, t("settings.language"))));
});
