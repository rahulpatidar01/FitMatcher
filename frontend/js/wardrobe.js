startPage(async (content) => {
  let items = await Api.get("/api/clothes");
  const outfits = await Api.get("/api/outfits");
  const search = h("input", { type: "search", placeholder: t("wardrobe.search"), "aria-label": t("wardrobe.search") });
  const category = select([["", t("wardrobe.all")], ...opts("cat", CATEGORIES)], "", t("item.category"));
  const colour = select([["", t("item.colour")], ...opts("colour", Object.keys(COLOURS))], "", t("item.colour"));
  const style = select([["", t("item.style")], ...opts("style", STYLES)], "", t("item.style"));
  const sort = select([["new", t("wardrobe.newest")], ["old", t("wardrobe.oldest")]], "new", t("wardrobe.sort"));
  const onlyFav = h("input", { type: "checkbox" });
  const grid = h("div", { class: "grid" });
  const PAGE = 24;                       // cards shown at a time; "Load more" adds another page
  let shown = PAGE;
  const more = h("div", { class: "load-more" });
  const clear = button("wardrobe.clearFilters", () => {
    search.value = ""; category.value = ""; colour.value = ""; style.value = ""; onlyFav.checked = false; reset();
  }, "ghost sm");
  clear.style.display = "none";
  let tab = new URLSearchParams(location.search).get("tab") === "old" ? "old" : "new";
  const tabs = h("div", { class: "row tabs" });
  const drawTabs = () => tabs.replaceChildren(...[["new", "wardrobe.current"], ["old", "wardrobe.old"]].map(([key, label]) =>
    h("button", { type: "button", class: "btn sm " + (tab === key ? "gold" : "ghost"), "aria-pressed": String(tab === key),
      onclick: () => { tab = key; shown = PAGE; drawTabs(); draw(); } }, `${t(label)} (${items.filter((i) => !!i.is_archived === (key === "old")).length})`)));

  const attr = (item, key) => (item.attributes[key] || {}).value;
  function draw() {
    const q = search.value.trim().toLowerCase();
    let list = items.filter((i) => !!i.is_archived === (tab === "old") && (!category.value || i.category === category.value) && (!colour.value || attr(i, "primary_colour") === colour.value)
      && (!style.value || attr(i, "style") === style.value) && (!onlyFav.checked || i.is_favourite)
      && (!q || [itemName(i), t("cat." + i.category), t("colour." + attr(i, "primary_colour")), t("style." + attr(i, "style"))]
        .join(" ").toLowerCase().includes(q)));
    if (sort.value === "old") list = [...list].reverse();
    const page = list.slice(0, shown);
    grid.replaceChildren(...(list.length ? page.map(card) : [items.length ? empty(tab === "old" ? "empty.old" : "empty.search") : empty("empty.wardrobe")]));
    more.replaceChildren(...(list.length > PAGE ? [
      h("span", { class: "small muted" }, t("wardrobe.showing", { shown: page.length, total: list.length })),
      ...(list.length > shown ? [button("wardrobe.loadMore", () => { shown += PAGE; draw(); }, "ghost")] : [])] : []));
    clear.style.display = (q || category.value || colour.value || style.value || onlyFav.checked) ? "" : "none";
  }
  function reset() { shown = PAGE; draw(); }
  const replaceItem = (updated) => { items = items.map((i) => (i.id === updated.id ? updated : i)); drawTabs(); draw(); };

  function card(item) {
    const swatch = h("span", { class: "swatch" });
    swatch.style.background = COLOURS[attr(item, "primary_colour")] || "#ccc";
    return h("article", { class: "card item" },
      h("div", { class: "photo" }, h("img", { src: Api.image(item.image_url), alt: itemName(item), loading: "lazy" }),
        h("button", { class: "icon-btn star" + (item.is_favourite ? " on" : ""), "aria-label": t("nav.favourites"), "aria-pressed": String(item.is_favourite),
          onclick: async () => { try { replaceItem(await Api.put(`/api/clothes/${item.id}`, { is_favourite: !item.is_favourite })); } catch (e) { showError(e); } } }, icon("heart"))),
      h("div", { class: "body" }, h("strong", {}, itemName(item)),
        h("div", { class: "small muted" }, swatch, [t("colour." + attr(item, "primary_colour")), t("pattern." + attr(item, "pattern")), t("style." + attr(item, "style"))].join(" · ")),
        item.needs_review && h("span", { class: "badge uncertain" }, t("wardrobe.review")),
        h("span", { class: "small muted" }, I18n.date(item.created_at)),
        h("div", { class: "row" }, button("common.edit", () => edit(item), "ghost sm"),
          button(item.is_archived ? "wardrobe.bringBack" : "wardrobe.moveOld", (b) => busy(b, async () => {
            replaceItem(await Api.put(`/api/clothes/${item.id}`, { is_archived: !item.is_archived }));
          }), "ghost sm"), button("common.delete", () => remove(item), "danger sm"))));
  }

  async function remove(item) {
    if (!(await confirmDialog("confirm.deleteItem"))) return;
    try {
      await Api.del(`/api/clothes/${item.id}`);
      items = items.filter((i) => i.id !== item.id); drawTabs(); draw(); toast(t("msg.deleted"));
    } catch (e) { showError(e); }
  }

  function edit(item) {
    const name = h("input", { id: "name", value: item.name, maxlength: 120 });
    let cat = categorySelect(item.gender, item.category, "", "cat");
    const gender = select(opts("gender", GENDERS), item.gender, "", "gender");
    gender.addEventListener("change", () => {   // the type list follows the gender: women get saree / lehenga / blouse
      const fresh = categorySelect(gender.value, cat.value, "", "cat");
      cat.replaceWith(fresh); cat = fresh;
    });
    const defs = [["primary_colour", "item.colour", opts("colour", Object.keys(COLOURS))],
      ["secondary_colour", "item.secondary", [["none", t("common.none")], ...opts("colour", Object.keys(COLOURS))]],
      ["pattern", "item.pattern", opts("pattern", PATTERNS)], ["style", "item.style", opts("style", STYLES)],
      ["texture", "item.texture", opts("texture", ["smooth", "textured"])]];
    const controls = defs.map(([key, label, options]) => [key, label, select(options, attr(item, key), "", key)]);
    const badge = (key) => { const s = (item.attributes[key] || {}).status || "uncertain"; return h("span", { class: "badge " + s }, t("status." + s)); };
    const wrap = (labelKey, control, key) => h("div", { class: "field" }, h("label", { for: control.id }, t(labelKey), " ", key && badge(key)), control);
    const used = outfits.filter((o) => o.items.some((i) => i.id === item.id));
    openDialog(h("h2", {}, t("wardrobe.details")),
      wrap("item.name", name), h("div", { class: "form-grid" }, wrap("item.category", cat, "category"), wrap("item.gender", gender),
        controls.map(([key, label, control]) => wrap(label, control, key))),
      h("p", { class: "small muted" }, `${t("item.family")}: ${t("family." + attr(item, "colour_family"))} · ${t("item.formality")}: ${t("style." + attr(item, "formality"))}`),
      h("p", { class: "small muted" }, `${t("wardrobe.usedIn")}: `, used.length
        ? used.map((o) => h("a", { href: `outfit-details.html?id=${o.id}`, style: "margin-inline-end:8px" }, `#${o.id}`)) : t("common.none")),
      h("div", { class: "row" }, button("common.save", (btn) => busy(btn, async () => {
        // only send what the user actually changed, so untouched predictions stay marked as predictions
        const changed = Object.fromEntries(controls.filter(([k, , c]) => c.value !== attr(item, k)).map(([k, , c]) => [k, c.value]));
        const body = { name: name.value, gender: gender.value, attributes: changed };
        if (cat.value !== item.category) body.category = cat.value;
        replaceItem(await Api.put(`/api/clothes/${item.id}`, body)); closeDialog(); toast(t("msg.saved"));
      })), button("wardrobe.confirmAll", (btn) => busy(btn, async () => {
        const body = { name: name.value, gender: gender.value, category: cat.value,
          attributes: Object.fromEntries(controls.map(([k, , c]) => [k, c.value])) };
        replaceItem(await Api.put(`/api/clothes/${item.id}`, body)); closeDialog(); toast(t("msg.saved"));
      }), "gold"), button("common.close", closeDialog, "ghost")));
  }

  [search, category, colour, style, sort, onlyFav].forEach((el) => el.addEventListener("input", reset));
  content.replaceChildren(pageHead("nav.wardrobe", "wardrobe.sub"),
    tabs, h("div", { class: "filters" }, search, category, colour, style, sort, h("label", { class: "check" }, onlyFav, t("nav.favourites")), clear), grid, more);
  drawTabs(); draw();
  const wanted = items.find((i) => i.id === Number(new URLSearchParams(location.search).get("item")));
  if (wanted) edit(wanted);
});