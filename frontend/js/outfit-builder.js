startPage(async (content) => {
  const params = new URLSearchParams(location.search);
  const editId = Number(params.get("edit")) || null;
  const editing = editId ? await Api.get(`/api/outfits/${editId}`) : null;
  const preset = editing ? editing.items.map((i) => i.id) : (params.get("items") || "").split(",").map(Number);
  // Pick a folder (New or Old); only that folder's clothes are shown, so a combination never mixes the two.
  const items = await Api.get("/api/clothes");
  let showOld = items.some((i) => i.is_archived && preset.includes(i.id)) && !items.some((i) => !i.is_archived && preset.includes(i.id));
  if (!items.length) return content.replaceChildren(pageHead("nav.builder"), empty("empty.wardrobe"));
  const WHOLE = ["dress", "gown", "salwar", "sherwani", "lehenga", "saree", "suit", "kurta_set", "anarkali", "jumpsuit", "coord_set"];  // one piece or set: no separate bottom
  const slots = [["top", ["shirt", "tshirt", "top", "kurti", "kurta", "polo", "hoodie", ...WHOLE]],
    ["blouse", ["blouse"]], ["bottom", ["jeans", "trousers", "pants", "shorts", "skirt", "palazzo", "leggings", "pyjama", "dhoti"]],
    ["dupatta", ["dupatta"]], ["outer", ["jacket", "coat", "blazer", "nehru_jacket"]], ["shoes", ["shoes"]], ["accessory", ["accessory"]]];
  const chosen = {};
  slots.forEach(([slot, cats]) => { const found = items.find((i) => preset.includes(i.id) && cats.includes(i.category)); if (found) chosen[slot] = found; });
  const occasion = select(opts("occ", OCCASIONS), editing?.occasion || params.get("occasion") || "daily", t("outfit.occasion"), "occasion");
  const stage = h("div", { class: "stage" });
  const pickers = h("div");
  const count = (old) => items.filter((i) => !!i.is_archived === old).length;
  const tabs = h("div", { class: "row tabs" });
  const folder = (old) => { if (showOld === old) return; showOld = old; Object.keys(chosen).forEach((k) => delete chosen[k]); drawPickers(); drawStage(); };
  const selected = () => slots.map(([s]) => chosen[s]).filter(Boolean);

  function drawPickers() {
    tabs.replaceChildren(...[[false, "wardrobe.current"], [true, "wardrobe.old"]].map(([old, label]) =>
      h("button", { type: "button", class: "btn sm " + (showOld === old ? "gold" : "ghost"), "aria-pressed": String(showOld === old),
        onclick: () => folder(old) }, `${t(label)} (${count(old)})`)));
    pickers.replaceChildren(tabs, ...slots.map(([slot, cats]) => {
      const list = items.filter((i) => cats.includes(i.category) && !!i.is_archived === showOld);
      return h("section", {}, h("h3", {}, t("slot." + slot)), list.length ? h("div", { class: "picker" }, list.map((i) =>
        h("button", { type: "button", class: "pick", "aria-pressed": String(chosen[slot]?.id === i.id), onclick: () => {
          if (chosen[slot]?.id === i.id) delete chosen[slot]; else chosen[slot] = i;
          const whole = (i) => i && WHOLE.includes(i.category);
          if (slot === "top" && whole(chosen.top)) delete chosen.bottom;
          if (slot === "bottom" && whole(chosen.top)) delete chosen.top;
          drawPickers(); drawStage();
        } }, h("img", { src: Api.image(i.image_url), alt: "" }), itemName(i)))) : h("p", { class: "muted small" }, t("builder.noneInSlot")));
    }));
  }
  function drawStage(result) {
    const list = selected();
    const ids = list.map((i) => i.id);
    stage.replaceChildren(h("div", { class: "card" }, h("h2", {}, t("builder.preview")),
      list.length ? collage(list) : h("p", { class: "muted" }, t("builder.pick")),
      list.length ? Mannequin.button(list) : "",
      field("outfit.occasion", occasion),
      h("div", { class: "row" },
        h("button", { class: "btn gold", disabled: !list.length, onclick: (e) => busy(e.currentTarget, async () => {
          drawStage(await Api.post("/api/ai/evaluate-outfit", { item_ids: ids, occasion: occasion.value }));
        }) }, t("builder.evaluate")),
        h("button", { class: "btn ghost", disabled: !list.length, onclick: (e) => busy(e.currentTarget, async () => {
          if (editId) { await Api.put(`/api/outfits/${editId}`, { item_ids: ids, occasion: occasion.value }); toast(t("msg.saved")); }
          else await saveOutfit(list, occasion.value, "manual", false);
        }) }, t("outfit.save")),
        h("button", { class: "btn ghost", disabled: !list.length, onclick: (e) => busy(e.currentTarget, async () => {
          if (editId) {
            await Api.put(`/api/outfits/${editId}`, { item_ids: ids, occasion: occasion.value });
            await Api.post("/api/favourites", { outfit_id: editId }); toast(t("msg.favourited"));
          } else await saveOutfit(list, occasion.value, "manual", true);
        }) }, t("outfit.favourite")))),
      result ? h("div", { class: "card section" }, h("div", { class: "row between" }, h("h2", {}, t("score.overall")),
        h("span", { class: "score" }, String(result.evaluation.total), h("small", {}, "/100"))),
        breakdown(result.evaluation), feedback(result.evaluation)) : "");
  }
  occasion.addEventListener("change", () => drawStage());
  content.replaceChildren(pageHead("nav.builder", "builder.sub"), h("div", { class: "builder" }, pickers, stage));
  drawPickers(); drawStage();
});