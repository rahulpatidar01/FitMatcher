const I18n = (() => {
  const LIST = [["en","English","English"],["hi","हिन्दी","Hindi"],["mr","मराठी","Marathi"],["bn","বাংলা","Bengali"],
    ["gu","ગુજરાતી","Gujarati"],["ta","தமிழ்","Tamil"],["te","తెలుగు","Telugu"],["kn","ಕನ್ನಡ","Kannada"],
    ["ml","മലയാളം","Malayalam"],["pa","ਪੰਜਾਬੀ","Punjabi"],["ur","اردو","Urdu"],["or","ଓଡ଼ିଆ","Odia"]];
  const FONTS = { hi: "Noto+Sans+Devanagari", mr: "Noto+Sans+Devanagari", bn: "Noto+Sans+Bengali", gu: "Noto+Sans+Gujarati",
    ta: "Noto+Sans+Tamil", te: "Noto+Sans+Telugu", kn: "Noto+Sans+Kannada", ml: "Noto+Sans+Malayalam", pa: "Noto+Sans+Gurmukhi",
    or: "Noto+Sans+Oriya", ur: "Noto+Nastaliq+Urdu" };
  function loadFont(code) {   // one stylesheet for the current script, added once
    const family = FONTS[code];
    if (!family || document.getElementById("font-" + code)) return;
    const link = document.createElement("link");
    link.id = "font-" + code; link.rel = "stylesheet";
    link.href = `https://fonts.googleapis.com/css2?family=${family}:wght@400;500;600;700&display=swap`;
    document.head.appendChild(link);
  }
  let strings = {}, english = {}, current = "en";
  const stored = () => { try { return localStorage.getItem("fm_lang"); } catch { return null; } };
  const fetchLocale = async (code) => (await fetch(`locales/${code}.json`)).json();

  function t(key, vars = {}) {
    let value = strings[key] || english[key] || key;
    for (const [k, v] of Object.entries(vars)) value = value.replace(`{${k}}`, v);
    return value;
  }
  function apply(root = document) {
    root.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
    root.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      el.placeholder = t(el.dataset.i18nPlaceholder); el.setAttribute("aria-label", el.placeholder);
    });
    root.querySelectorAll("[data-i18n-aria]").forEach((el) => {
      el.setAttribute("aria-label", t(el.dataset.i18nAria));
    });
  }
  async function load(code) {
    current = LIST.some((l) => l[0] === code) ? code : "en";
    if (!Object.keys(english).length) english = await fetchLocale("en");
    strings = current === "en" ? english : await fetchLocale(current);
    loadFont(current);
    document.documentElement.lang = current;
    document.documentElement.dir = current === "ur" ? "rtl" : "ltr";
    try { localStorage.setItem("fm_lang", current); } catch { /* storage blocked */ }
    apply();
  }
  const date = (value) => new Date(value.replace(" ", "T") + "Z")
    .toLocaleDateString(current === "en" ? "en-IN" : `${current}-IN`, { day: "numeric", month: "short", year: "numeric" });
  return { LIST, t, apply, load, date, current: () => current, saved: () => stored() || "en" };
})();
const t = I18n.t;