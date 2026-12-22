// The only place to add clothes. Every upload starts a new set; earlier clothes move to the Old folder.
startPage(async (content) => {
  const MAX_BYTES = 8 * 1024 * 1024, MAX_FILES = 12, TYPES = ["image/jpeg", "image/png", "image/webp"];
  let queue = [], keep = false, gender = null;   // gender is asked first: "men" or "women"
  const firstType = () => categoriesFor(gender)[0];
  const input = h("input", { type: "file", accept: TYPES.join(","), multiple: true, hidden: true, id: "files" });
  const previews = h("div", { class: "previews" });
  const problems = h("div");
  const progress = h("progress", { max: 1, value: 0, hidden: true });
  const submit = button("upload.start", (btn) => busy(btn, send), "gold lg");
  const counter = h("span", { class: "count" });

  async function guess(entry) {
    try {
      const form = new FormData(); form.append("image", entry.file);
      const found = await Api.post("/api/ai/detect-clothing", form);
      if (categoriesFor(gender).includes(found.category.value)) entry.category = found.category.value;
      entry.hints = (found.hints && found.hints.value) || {};   // {picked type: what the photo looks like}
    } catch { /* the person can still choose */ }
    entry.select.value = entry.category;
    refreshHint(entry);
  }
  // A soft warning when the photo clearly looks like another kind of clothing than the one picked.
  function refreshHint(entry) {
    const suggested = (entry.hints || {})[entry.select.value];
    const show = suggested && categoriesFor(gender).includes(suggested);
    if (!show) { entry.hintBox.hidden = true; return entry.hintBox.replaceChildren(); }
    entry.hintBox.hidden = false;
    entry.hintBox.replaceChildren(h("span", {}, t("upload.looksLike", { type: t("cat." + suggested) })),
      h("button", { type: "button", class: "btn ghost sm", onclick: () => {
        entry.select.value = suggested; entry.category = suggested; refreshHint(entry);
      } }, t("upload.useType", { type: t("cat." + suggested) })));
  }
  // The clothing-type list depends on the chosen gender (women also get saree, lehenga, blouse ...).
  function makeSelect(entry) {
    entry.select = categorySelect(gender, entry.category, t("upload.type"), "");
    entry.hintBox = entry.hintBox || h("div", { class: "type-hint", hidden: true });
    entry.select.addEventListener("change", () => { entry.category = entry.select.value; refreshHint(entry); });
  }
  function chooseGender(value) {
    if (gender !== value) {
      if (gender) keep = false;                 // a different person's clothes start a new set
      gender = value;
      queue.forEach((q) => { if (!categoriesFor(gender).includes(q.category)) q.category = firstType(); makeSelect(q); refreshHint(q); });
    }
    page();
  }
  function add(files) {
    for (const file of files) {
      if (queue.length >= MAX_FILES) { toast(t("err.too_many_files"), true); break; }
      if (!TYPES.includes(file.type)) toast(`${file.name}: ${t("err.invalid_image")}`, true);
      else if (file.size > MAX_BYTES) toast(`${file.name}: ${t("err.file_too_large")}`, true);
      else {
        const entry = { file, url: URL.createObjectURL(file), category: categoriesFor(gender).includes("tshirt") ? "tshirt" : firstType() };
        makeSelect(entry);
        queue.push(entry); guess(entry);
      }
    }
    draw();
  }
  function draw() {
    submit.disabled = !queue.length;
    counter.textContent = `${queue.length} / ${MAX_FILES}`;
    bar.hidden = !queue.length;
    previews.replaceChildren(...queue.map((q, n) => h("div", { class: "preview" },
      h("div", { class: "shot" }, h("img", { src: q.url, alt: q.file.name }),
        h("button", { type: "button", class: "remove", "aria-label": t("common.delete"), title: t("common.delete"),
          onclick: () => { URL.revokeObjectURL(q.url); queue.splice(n, 1); draw(); } }, "×")),
      h("label", { class: "small muted" }, t("upload.type")), q.select, q.hintBox)));
  }
  async function send() {
    const form = new FormData();
    queue.forEach((q) => { form.append("images", q.file); form.append("categories", q.select.value); });
    form.append("gender", gender);
    form.append("keep", keep ? "1" : "");
    progress.hidden = false; progress.value = 0;
    try {
      const data = await Api.upload("/api/clothes/upload", form, (p) => { progress.value = p; });
      keep = true; // anything added after this on the same page joins the same set
      queue.forEach((q) => URL.revokeObjectURL(q.url));
      queue = []; draw();
      toast(t("msg.uploaded", { n: data.items.length }));
      const go = `recommendations.html?occasion=daily&gender=${gender}`;
      if (!data.errors.length) return void (location.href = go);
      problems.replaceChildren(...data.errors.map((e) => h("div", { class: "alert" }, `${e.file}: ${t("err." + e.code)}`)),
        h("p", {}, h("a", { class: "btn gold", href: go }, t("upload.seeMatches"))));
    } finally { progress.hidden = true; }
  }

  const bar = h("div", { class: "actionbar", hidden: true }, counter, progress, submit);
  const drop = h("label", { class: "drop", for: "files", tabindex: 0,
    onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } },
    ondragover: (e) => { e.preventDefault(); drop.classList.add("over"); },
    ondragleave: () => drop.classList.remove("over"),
    ondrop: (e) => { e.preventDefault(); drop.classList.remove("over"); add(e.dataTransfer.files); } },
    h("span", { class: "disc" }, icon("upload")), h("h3", {}, t("upload.drop")), h("p", { class: "small" }, t("upload.rules")));
  input.addEventListener("change", () => { add(input.files); input.value = ""; });

  const tip = (ic, text) => h("li", {}, h("span", { class: "tipicon" }, icon(ic)), h("span", {}, text));

  // Step 1: Men or Women.  Step 2: the usual uploader, with clothing types for that choice.
  function genderStep() {
    const card = (value, hint) => h("button", { type: "button", class: "gender-card", onclick: () => chooseGender(value) },
      h("span", { class: "gender-art", "aria-hidden": "true" }, value === "women" ? "👗" : "👔"),
      h("strong", {}, t("gender." + value)), h("span", { class: "small" }, hint));
    return h("div", { class: "gender-step" }, h("h2", {}, t("upload.who")), h("p", { class: "muted" }, t("upload.whoSub")),
      h("div", { class: "gender-cards" }, card("women", t("upload.womenHint")), card("men", t("upload.menHint"))));
  }
  function page() {
    if (!gender) return content.replaceChildren(pageHead("nav.upload"), genderStep());
    const chip = h("div", { class: "gender-chip" }, h("span", {}, `${t("upload.forGender")}: `), h("strong", {}, t("gender." + gender)),
      h("button", { type: "button", class: "btn ghost sm", onclick: () => { gender = null; page(); } }, t("upload.change")));
    content.replaceChildren(pageHead("nav.upload"),
      h("div", { class: "uploader" },
        h("div", { class: "main" }, chip, drop, input, h("p", { class: "small muted" }, t("upload.typeHint")), previews, bar, problems),
        h("aside", { class: "side" },
          h("div", { class: "setnote" }, h("span", { class: "tipicon gold" }, icon("wardrobe")), h("p", {}, t("upload.setNote"))),
          h("ul", { class: "tips" }, tip("hanger", t("upload.sub")), tip("upload", t("upload.rules")), tip("check", t("upload.notice"))))));
    draw();
  }
  page();
});