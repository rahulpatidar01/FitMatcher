// Used by settings.html and language-selection.html
function languageChooser(selected, onPick) {
  const grid = h("div", { class: "lang-grid" });
  let current = selected, query = "";
  const draw = () => grid.replaceChildren(...I18n.LIST
    .filter(([code, native, english]) => `${code} ${native} ${english}`.toLowerCase().includes(query))
    .map(([code, native, english]) => h("button", { type: "button", class: "lang", "data-code": code, "aria-pressed": String(code === current),
      onclick: () => { current = code; draw(); onPick(code); } }, h("strong", { lang: code }, native), h("span", { class: "muted small" }, english))));
  draw();
  return { grid, filter: (q) => { query = q.trim().toLowerCase(); draw(); } };
}

if (!document.body.dataset.page) {
  // language-selection.html
  (async () => {
    if (!Api.token()) return location.replace("login.html");
    await I18n.load(I18n.saved());
    let chosen = I18n.current();
    const next = document.getElementById("continue");
    const search = document.getElementById("search");
    const chooser = languageChooser(chosen, async (code) => { chosen = code; await I18n.load(code); });
    chooser.grid.id = "languages";
    document.getElementById("languages").replaceWith(chooser.grid);
    search.addEventListener("input", () => chooser.filter(search.value));
    next.disabled = false;
    next.addEventListener("click", () => busy(next, async () => {
      await Api.put("/api/users/language", { language: chosen });
      location.href = "dashboard.html";
    }));
  })();
} else {
  startPage(async (content) => {
    const chooser = languageChooser(App.user.language, async (code) => {
      try { await Api.put("/api/users/language", { language: code }); await I18n.load(code); location.reload(); } catch (e) { showError(e); }
    });
    const search = h("input", { type: "search", placeholder: t("lang.search"), "aria-label": t("lang.search"), oninput: (e) => chooser.filter(e.target.value) });
    const notify = h("input", { type: "checkbox", checked: App.user.notify_inapp, onchange: async (e) => {
      try { await Api.put("/api/auth/profile", { notify_inapp: e.target.checked }); toast(t("msg.saved")); } catch (err) { showError(err); }
    } });
    const card = (titleKey, id, ...body) => h("section", { class: "card section", id }, h("h2", {}, t(titleKey)), ...body);
    async function deleteAccount(b) {
      if (!(await confirmDialog("confirm.deleteAccount"))) return;
      await busy(b, async () => {
        await Api.post("/api/auth/delete-account", { confirm: true });
        Api.clearToken();
        toast(t("msg.accountDeleted"));
        setTimeout(() => { location.href = "login.html"; }, 1500);
      });
    }
    content.replaceChildren(pageHead("nav.settings"),
      card("settings.language", "language", h("div", { class: "field" }, search), chooser.grid),
      card("nav.profile", "profile", h("a", { class: "btn ghost", href: "profile.html" }, t("settings.updateProfile"))),
      card("common.notifications", "notifications", h("label", { class: "check" }, notify, t("settings.notify"))),
      card("settings.security", "security", h("div", { class: "row" },
        button("settings.logoutOthers", (b) => busy(b, async () => { await Api.post("/api/auth/logout-others"); toast(t("msg.saved")); }), "ghost"))),
      card("settings.deleteTitle", "delete", h("p", { class: "muted" }, t("settings.deleteInfo")),
        h("div", { class: "row" }, button("settings.deleteBtn", deleteAccount, "danger"))),
      h("p", { class: "section" }, button("nav.logout", logout, "danger")));
  });
}