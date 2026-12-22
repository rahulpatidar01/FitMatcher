// Shared building blocks. All dynamic text goes through h(), which never parses HTML.
// Clothing types per fashion category (mirrors backend/config.py). Women also get saree, lehenga, blouse ...
const MEN_CATEGORIES = ["suit","kurta_set","sherwani","shirt","tshirt","polo","kurta","hoodie","jeans","trousers","pants","shorts","pyjama","dhoti","jacket","coat","blazer","nehru_jacket","shoes","accessory"];
const WOMEN_CATEGORIES = ["dress","gown","saree","lehenga","salwar","anarkali","jumpsuit","coord_set","top","blouse","tshirt","shirt","kurti","skirt","jeans","trousers","pants","palazzo","leggings","shorts","dupatta","jacket","coat","shoes","accessory"];
const CATEGORIES = [...new Set([...WOMEN_CATEGORIES, ...MEN_CATEGORIES])];
// Shown as sections in the type picker so nobody has to guess: full dress / outfit, tops, bottoms, extras.
const CATEGORY_GROUPS = {
  women: [["full", ["dress", "gown", "saree", "lehenga", "salwar", "anarkali", "jumpsuit", "coord_set"]],
    ["top", ["top", "blouse", "tshirt", "shirt", "kurti"]],
    ["bottom", ["skirt", "jeans", "trousers", "pants", "palazzo", "leggings", "shorts"]],
    ["extra", ["dupatta", "jacket", "coat", "shoes", "accessory"]]],
  men: [["fullMen", ["suit", "kurta_set", "sherwani"]], ["top", ["shirt", "tshirt", "polo", "kurta", "hoodie"]],
    ["bottom", ["jeans", "trousers", "pants", "shorts", "pyjama", "dhoti"]],
    ["extraMen", ["jacket", "coat", "blazer", "nehru_jacket", "shoes", "accessory"]]],
};
function categorySelect(gender, value, label, id) {
  const groups = CATEGORY_GROUPS[gender];
  const el = h("select", { id, "aria-label": label });
  if (!groups) { el.append(...opts("cat", CATEGORIES).map(([v, text]) => h("option", { value: v }, text))); }
  else groups.forEach(([key, list]) => el.append(h("optgroup", { label: t("group." + key) },
    ...list.map((v) => h("option", { value: v }, t("cat." + v))))));
  if (value && [...el.options].some((o) => o.value === value)) el.value = value;
  return el;
}
const categoriesFor = (gender) => (gender === "men" ? MEN_CATEGORIES : gender === "women" ? WOMEN_CATEGORIES : CATEGORIES);
const OCCASIONS = ["daily","college","office","business","casual","party","wedding","festival","travel","sports","date","formal"];
const COLOURS = { black:"#161616",white:"#f5f5f5",grey:"#8a8a8a",navy:"#1f2a52",blue:"#2f6fd0",lightblue:"#9cc3ea",teal:"#12807c",
  green:"#2e8b45",olive:"#6f7333",yellow:"#eccb2f",orange:"#e8771f",red:"#cc2a2a",maroon:"#6e1423",pink:"#e87ba8",purple:"#7a3fa8",brown:"#7a4a26",beige:"#d7c4a1" };
const PATTERNS = ["plain","stripes","checks","floral","printed","geometric"];
const STYLES = ["casual","formal","semiformal","ethnic","sportswear","partywear","streetwear"];
const GENDERS = ["unisex","men","women"];

function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key === "class") el.className = value;
    else if (["value", "checked", "disabled", "selected"].includes(key)) el[key] = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  el.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

const ICONS = {
  home:"M3 11l9-8 9 8v10h-6v-6H9v6H3z", wardrobe:"M5 3h14v18H5zM12 3v18M9 11v2M15 11v2", upload:"M12 16V4M7 9l5-5 5 5M4 20h16",
  match:"M4 7h12l-3-3M20 17H8l3 3", star:"M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z",
  build:"M12 5v14M5 12h14", check:"M4 12l5 5L20 6", heart:"M12 20S3 14.5 3 8.5A4.5 4.5 0 0 1 12 6a4.5 4.5 0 0 1 9 2.5C21 14.5 12 20 12 20z",
  user:"M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4.4 3.6-7 8-7s8 2.6 8 7", settings:"M4 7h16M4 17h16M9 4v6M15 14v6",
  logout:"M10 4H4v16h6M16 8l4 4-4 4M20 12H9", menu:"M4 6h16M4 12h16M4 18h16", bell:"M6 17V10a6 6 0 0 1 12 0v7l2 1H4zM10 21h4",
  hanger:"M10 5a2 2 0 1 1 2 2v3L3 17h18l-9-7",
};

function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", ICONS[name]);
  path.setAttribute("fill", "none");
  path.setAttribute("stroke", "currentColor");
  path.setAttribute("stroke-width", "1.8");
  path.setAttribute("stroke-linecap", "round");
  path.setAttribute("stroke-linejoin", "round");
  svg.append(path);
  return svg;
}

function toast(message, isError) {
  const el = h("div", { class: "toast" + (isError ? " error" : "") }, message);
  document.getElementById("toasts").append(el);
  setTimeout(() => el.remove(), 4500);
}

const errorText = (e) => t("err." + (e.code || "server_error"));
const showError = (e) => toast(errorText(e), true);

async function busy(button, task) {
  button.disabled = true;
  button.classList.add("loading");
  try {
    return await task();
  } catch (e) {
    showError(e);
  } finally {
    button.disabled = false;
    button.classList.remove("loading");
  }
}

const button = (key, onclick, cls = "") =>
  h("button", {
    class: "btn " + cls,
    type: "button",
    onclick: (e) => onclick(e.currentTarget)
  }, t(key));

function select(options, value, label, id) {
  return h("select", { id, "aria-label": label },
    options.map(([v, text]) =>
      h("option", { value: v, selected: v === value }, text)
    )
  );
}

const opts = (prefix, list) => list.map((v) => [v, t(`${prefix}.${v}`)]);
const field = (labelKey, control) =>
  h("div", { class: "field" },
    h("label", { for: control.id }, t(labelKey)),
    control
  );

function openDialog(...children) {
  const dialog = document.getElementById("dialog");
  dialog.replaceChildren(...children);
  if (!dialog.open) dialog.showModal();
  return dialog;
}

const closeDialog = () => document.getElementById("dialog").close();

function confirmDialog(messageKey) {
  return new Promise((resolve) => {
    let answer = false;
    const dialog = openDialog(
      h("p", {}, t(messageKey)),
      h("div", { class: "row" },
        button("common.confirm", () => {
          answer = true;
          closeDialog();
        }),
        button("common.cancel", closeDialog, "ghost")
      )
    );
    dialog.addEventListener("close", () => resolve(answer), { once: true });
  });
}

const empty = (messageKey, actionKey, href) =>
  h("div", { class: "empty" },
    icon("hanger"),
    h("p", {}, t(messageKey)),
    actionKey && h("a", { class: "btn gold", href }, t(actionKey))
  );

const pageHead = (titleKey, subKey) =>
  h("div", { class: "page-head" },
    h("h1", {}, t(titleKey)),
    subKey && h("p", { class: "muted" }, t(subKey))
  );

const itemName = (item) =>
  item.name || `${t("colour." + ((item.attributes.primary_colour || {}).value || "grey"))} ${t("cat." + item.category)}`;

function collage(items) {
  return h("div", { class: "collage" },
    items.map((i) =>
      h("figure", {},
        h("img", {
          src: Api.image(i.image_url),
          alt: itemName(i),
          loading: "lazy"
        }),
        h("figcaption", {}, itemName(i))
      )
    )
  );
}

function breakdown(ev) {
  return h("div", {},
    ["colour", "style", "pattern", "occasion", "balance"].map((k) => {
      const fill = h("b");
      fill.style.width = ev[k] + "%";
      return h("div", { class: "bar" },
        h("span", {}, t("score." + k)),
        h("i", {}, fill),
        h("span", {}, String(ev[k]))
      );
    })
  );
}

function feedback(ev) {
  const list = (titleKey, prefix, keys) =>
    keys.length ? [
      h("strong", {}, t(titleKey)),
      h("ul", { class: "notes" },
        keys.map((k) => h("li", {}, t(`${prefix}.${k}`)))
      )
    ] : [];

  const pairs = (ev.notes || []).map((n) => {
    const name = (x) =>
      `${t("colour." + x.colour)} ${t("cat." + x.category).toLowerCase()}`;
    return h("li", {}, t("pair." + n.code, {
      a: name(n.a),
      b: name(n.b)
    }));
  });

  const reasons = (ev.occasion_notes || []).map((n) => h("li", {}, t("occnote." + n.code, {
    piece: t("cat." + n.category), occasion: t("occ." + n.occasion)
  })));

  const verdict = ev.total >= 85 ? "excellent" :
    ev.total >= 70 ? "good" :
    ev.total >= 55 ? "fair" : "weak";

  return h("div", {},
    h("p", {}, t("verdict." + verdict, {
      occasion: t("occ." + ev.occasion_code)
    })),
    reasons.length ? [
      h("strong", {}, t("outfit.occasionWhy")),
      h("ul", { class: "notes" }, reasons)
    ] : "",
    pairs.length ? [
      h("strong", {}, t("outfit.why")),
      h("ul", { class: "notes" }, pairs)
    ] : "",
    list("outfit.strengths", "good", ev.strengths),
    list("outfit.improvements", "tip", ev.improvements),
    h("p", { class: "small muted" },
      `${t("outfit.suitable")}: `,
      ev.suitable.length
        ? ev.suitable.map((o) => t("occ." + o)).join(", ")
        : t("common.none")
    )
  );
}

function outfitCard({ items, evaluation }, { title, actions = [], details = true } = {}) {
  const unsure = items.some((i) => i.needs_review);
  const detail = [breakdown(evaluation), feedback(evaluation)];

  return h("article", { class: "card outfit" },
    collage(items),
    h("div", { class: "body" },
      h("div", { class: "row between" },
        h("span", { class: "rank" },
          title || t("occ." + evaluation.occasion_code)
        ),
        h("span", { class: "score" },
          String(evaluation.total),
          h("small", {}, "/100")
        )
      ),
      unsure && h("p", { class: "small" },
        h("span", { class: "badge uncertain" }, t("outfit.unconfirmed"))
      ),
      Mannequin.button(items),
      details
        ? detail
        : h("details", {},
            h("summary", {}, t("outfit.details")),
            detail
          ),
      h("div", { class: "row" }, actions)
    )
  );
}

async function saveOutfit(items, occasion, source, favourite) {
  const outfit = await Api.post("/api/outfits", {
    item_ids: items.map((i) => i.id),
    occasion,
    source
  });

  if (favourite) {
    await Api.post("/api/favourites", { outfit_id: outfit.id });
  }

  toast(t(favourite ? "msg.favourited" : "msg.saved"));
  return outfit;
}

async function logout() {
  if (!(await confirmDialog("confirm.logout"))) return;
  try {
    await Api.post("/api/auth/logout");
  } catch {
    /* already signed out */
  }
  Api.clearToken();
  location.href = "login.html";
}

const App = { user: null };

function buildShell(page) {
  const shell = document.getElementById("shell");

  // Existing navigation + Virtual Try-On link
  const links = [
    ["overview", "dashboard.html", "home"],
    ["upload", "upload-clothes.html", "upload"],
    ["matching", "recommendations.html", "match"],
    ["combinations", "outfit-details.html", "star"],
    ["wardrobe", "wardrobe.html", "wardrobe"],
    ["virtual_tryon", "virtual-tryon.html", "hanger"],
    ["favourites", "favourites.html", "heart"],
    ["profile", "profile.html", "user"],
    ["settings", "settings.html", "settings"]
  ];

  const here = page + ".html";

  document.getElementById("sidebar").replaceChildren(
    h("a", { class: "brand", href: "dashboard.html" },
      h("img", {
        src: "assets/logo/fitmatcher-monogram.svg",
        alt: "FM"
      }),
      h("span", {}, "FitMatcher")
    ),

    ...links.map(([key, href, ic]) => {
      const label = key === "virtual_tryon"
        ? t("tryon.nav")
        : t("nav." + key);

      return h("a", {
        class: "nav" + (href === here ? " active" : ""),
        href,
        title: label,
        "aria-current": href === here ? "page" : null
      },
        icon(ic),
        h("span", {}, label)
      );
    }),

    h("button", {
      class: "nav",
      type: "button",
      onclick: logout,
      title: t("nav.logout")
    },
      icon("logout"),
      h("span", {}, t("nav.logout"))
    )
  );

  const closeMenu = () => {
    shell.classList.remove("open");
    document.querySelector(".backdrop")?.remove();
  };

  const toggle = () => {
    if (window.matchMedia("(max-width: 960px)").matches) {
      if (shell.classList.contains("open")) return closeMenu();

      shell.classList.add("open");
      document.body.append(
        h("div", {
          class: "backdrop",
          onclick: closeMenu
        })
      );
    } else {
      shell.classList.toggle("collapsed");
      try {
        localStorage.setItem(
          "fm_collapsed",
          shell.classList.contains("collapsed") ? "1" : ""
        );
      } catch {
        /* optional */
      }
    }
  };

  try {
    if (localStorage.getItem("fm_collapsed")) {
      shell.classList.add("collapsed");
    }
  } catch {
    /* optional */
  }

  const bell = h("button", {
    class: "icon-btn",
    type: "button",
    "aria-label": t("common.notifications")
  }, icon("bell"));

  const menu = h("div", { class: "card menu", hidden: true });
  let notes = [];

  Api.get("/api/notifications")
    .then((data) => {
      notes = data;
      if (data.some((n) => !n.is_read)) {
        bell.append(h("span", { class: "dot" }));
      }
    })
    .catch(() => {});

  bell.addEventListener("click", () => {
    menu.hidden = !menu.hidden;

    menu.replaceChildren(
      h("h3", {}, t("common.notifications")),
      ...(notes.length
        ? notes.map((n) =>
            h("div", {}, t("note." + n.message_key))
          )
        : [h("p", {}, t("common.none"))]
      )
    );

    bell.querySelector(".dot")?.remove();
    Api.put("/api/notifications/read").catch(() => {});
  });

  document.getElementById("topbar").replaceChildren(
    h("button", {
      class: "icon-btn",
      type: "button",
      onclick: toggle,
      "aria-label": t("common.menu")
    }, icon("menu")),

    h("strong", { class: "brand-name-top" }, "FitMatcher"),
    h("span", { class: "spacer" }),

    h("a", {
      class: "icon-btn",
      href: "settings.html#language",
      title: t("settings.language")
    }, I18n.current().toUpperCase()),

    bell,

    h("a", {
      class: "icon-btn",
      href: "profile.html",
      "aria-label": t("nav.profile")
    },
      App.user.profile_image
        ? h("img", { src: Api.image(App.user.profile_image), alt: "" })
        : icon("user")
    ),

    menu
  );
}

// Every signed-in page calls this: checks the session, loads the language, draws the shell.
async function startPage(render) {
  if (!Api.token()) return location.replace("login.html");

  const content = document.getElementById("content");

  try {
    await I18n.load(I18n.saved());

    App.user = await Api.get("/api/auth/profile");

    if (!App.user.language) {
      return location.replace("language-selection.html");
    }

    if (App.user.language !== I18n.current()) {
      await I18n.load(App.user.language);
    }

    buildShell(document.body.dataset.page);

    content.replaceChildren(
      h("div", { class: "spinner", role: "status" })
    );

    await render(content);

  } catch (e) {
    content.replaceChildren(
      h("div", { class: "empty" },
        h("p", {}, I18n.t("err." + (e.code || "server_error"))),
        h("button", {
          class: "btn",
          onclick: () => location.reload()
        }, I18n.t("common.retry"))
      )
    );

    console.error(e);
  }
}