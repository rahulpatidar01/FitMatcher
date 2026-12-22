startPage(async (content) => {
  const user = App.user;
  const name = h("input", { id: "name", value: user.full_name, maxlength: 120 });
  const preference = select(opts("gender", GENDERS), user.fashion_preference, "", "preference");
  const notes = h("textarea", { id: "notes", rows: 3, maxlength: 500 });
  notes.value = user.style_notes;
  const language = I18n.LIST.find((l) => l[0] === user.language);
  const photo = h("img", { src: Api.image(user.profile_image), alt: "", style: "width:96px;height:96px;border-radius:50%;object-fit:cover" });
  const file = h("input", { type: "file", accept: "image/jpeg,image/png,image/webp", hidden: true, onchange: async (e) => {
    if (!e.target.files[0]) return;
    const form = new FormData(); form.append("image", e.target.files[0]);
    try { await Api.post("/api/auth/profile/picture", form); location.reload(); } catch (err) { showError(err); }
  } });
  content.replaceChildren(pageHead("nav.profile"),
    h("div", { class: "card" }, h("div", { class: "row field" }, photo, button("profile.photo", () => file.click(), "ghost sm"), file),
      field("auth.fullName", name), field("profile.preference", preference), field("profile.notes", notes),
      button("common.save", (b) => busy(b, async () => {
        App.user = await Api.put("/api/auth/profile", { full_name: name.value, fashion_preference: preference.value, style_notes: notes.value });
        toast(t("msg.saved"));
      }))),
    h("div", { class: "card section" }, h("h2", {}, t("profile.account")), h("ul", { class: "list" },
      [["auth.phone", user.phone],
        ["settings.language", language ? language[1] : ""], ["profile.since", I18n.date(user.created_at)]]
        .map(([k, v]) => h("li", {}, h("span", {}, t(k)), h("span", { class: "muted" }, v)))),
      h("p", { class: "row section" }, h("a", { class: "btn ghost sm", href: "settings.html" }, t("nav.settings")))));
});
