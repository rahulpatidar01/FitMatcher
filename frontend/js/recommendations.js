startPage(async (content) => {
  const params = new URLSearchParams(location.search);
  const occasion = select(opts("occ", OCCASIONS), OCCASIONS.includes(params.get("occasion")) ? params.get("occasion") : "daily", t("outfit.occasion"), "occasion");
  const wanted = params.get("gender");
  const gender = select([["all", t("gender.all")], ...opts("gender", ["women", "men"])], ["men", "women"].includes(wanted) ? wanted : "all", t("item.gender"), "gender");
  const info = h("p", { class: "muted" });
  const grid = h("div", { class: "grid outfits" });

  function show(results) {
    const ranks = ["outfit.best", "outfit.second", "outfit.third"];
    const fav = (r) => button("outfit.favourite", (b) => busy(b, async () => {
      await Api.post("/api/favourites", { outfit_id: r.outfit_id }); toast(t("msg.favourited"));
    }), "gold sm");
    grid.replaceChildren(...(results.length ? results.map((r, i) => outfitCard(r, {
      title: i < 3 ? t(ranks[i]) : `#${i + 1}`, details: i < 3,
      actions: [fav(r), h("a", { class: "btn ghost sm", href: `outfit-builder.html?items=${r.items.map((x) => x.id)}&occasion=${occasion.value}` }, t("outfit.customise"))],
    })) : [empty("empty.noCombos")]));
  }
  async function generate() {
    const data = await Api.post("/api/ai/recommend-outfits", { occasion: occasion.value, gender: gender.value });
    info.textContent = data.total_combinations ? t("outfit.count", { n: data.total_combinations, shown: data.results.length }) : "";
    show(data.results);
  }
  const go = button("outfit.generate", (b) => busy(b, generate), "gold");
  content.replaceChildren(pageHead("nav.matching", "outfit.sub"),
    h("div", { class: "card" }, h("div", { class: "form-grid" }, field("outfit.occasion", occasion), field("item.gender", gender)), go),
    h("p", { class: "muted small" }, t("outfit.autoSaved")),
    h("div", { class: "section" }, info, grid));
  // No gender in the link: use the one the newest uploaded set belongs to.
  if (!wanted) {
    const fresh = (await Api.get("/api/clothes")).filter((i) => !i.is_archived && i.gender !== "unisex");
    const kinds = new Set(fresh.map((i) => i.gender));
    if (kinds.size === 1) gender.value = [...kinds][0];
  }
  await busy(go, generate);
});