// Used by favourites.html and outfit-details.html (saved outfits and their ratings)
startPage(async (content) => {
  const page = document.body.dataset.page;
  const isFav = page === "favourites";
  const id = Number(new URLSearchParams(location.search).get("id")) || null;
  const grid = h("div", { class: "grid outfits" + (id ? " wide" : "") });

  async function load() {
    const list = isFav ? await Api.get("/api/favourites") : id ? [await Api.get(`/api/outfits/${id}`)] : await Api.get("/api/outfits");
    grid.replaceChildren(...(list.length ? list.map(card) : [empty(isFav ? "empty.favourites" : "empty.outfits", "nav.matching", "recommendations.html")]));
  }
  // Draws the outfit as one picture, then shares it (phones) or downloads it (computers)
  async function shareImage(o) {
    await (document.fonts && document.fonts.ready);
    const urls = [];
    const load = async (item) => {
      const blob = await (await fetch(Api.image(item.image_url))).blob();
      const url = URL.createObjectURL(blob);
      urls.push(url);
      const img = new Image();
      img.src = url;
      await img.decode();
      return img;
    };
    try {
      const images = await Promise.all(o.items.map(load));
      const rtl = document.documentElement.dir === "rtl";
      const W = 1080, pad = 48, gap = 24, head = 150, foot = 90;
      const cols = images.length <= 2 ? images.length : images.length <= 4 ? 2 : 3;
      const rows = Math.ceil(images.length / cols);
      const cell = Math.floor((W - pad * 2 - gap * (cols - 1)) / cols);
      const H = head + rows * cell + (rows - 1) * gap + foot;
      const canvas = document.createElement("canvas");
      canvas.width = W; canvas.height = H;
      const ctx = canvas.getContext("2d");
      const box = (x, y, w, h2, r) => {
        ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h2, r); ctx.arcTo(x + w, y + h2, x, y + h2, r);
        ctx.arcTo(x, y + h2, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
      };
      ctx.fillStyle = "#F8FAFC"; ctx.fillRect(0, 0, W, H);
      ctx.direction = rtl ? "rtl" : "ltr";
      ctx.textAlign = rtl ? "right" : "left";
      ctx.textBaseline = "middle";
      const title = o.name || `${t("occ." + o.occasion)} #${o.id}`;
      let size = 46;
      const font = (px, weight) => `${weight} ${px}px Inter, "Noto Nastaliq Urdu", sans-serif`;
      ctx.font = font(size, 700);
      while (size > 24 && ctx.measureText(title).width > W - pad * 2 - 220) { size -= 2; ctx.font = font(size, 700); }
      ctx.fillStyle = "#111827";
      ctx.fillText(title, rtl ? W - pad : pad, head / 2);
      ctx.textAlign = rtl ? "left" : "right";
      ctx.direction = "ltr";
      ctx.fillStyle = "#8a6d35"; ctx.font = font(48, 700);
      ctx.fillText(`${o.evaluation.total}/100`, rtl ? pad : W - pad, head / 2);
      images.forEach((img, n) => {
        const row = Math.floor(n / cols), inRow = Math.min(cols, images.length - row * cols);   // centre a short last row
        const x = pad + ((cols - inRow) * (cell + gap)) / 2 + (n % cols) * (cell + gap), y = head + row * (cell + gap);
        box(x, y, cell, cell, 24); ctx.fillStyle = "#FFFFFF"; ctx.fill();
        ctx.strokeStyle = "#E2E8F0"; ctx.lineWidth = 2; ctx.stroke();
        const inner = cell - 32, k = Math.min(inner / img.naturalWidth, inner / img.naturalHeight);
        const w = img.naturalWidth * k, h2 = img.naturalHeight * k;
        ctx.drawImage(img, x + (cell - w) / 2, y + (cell - h2) / 2, w, h2);
      });
      ctx.textAlign = "center"; ctx.fillStyle = "#8a6d35"; ctx.font = font(30, 600);
      ctx.fillText("FitMatcher", W / 2, H - foot / 2);
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
      if (!blob) throw new Error("image");
      const file = new File([blob], `fitmatcher-outfit-${o.id}.png`, { type: "image/png" });
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        try { await navigator.share({ files: [file], title }); return; } catch (e) { if (e.name === "AbortError") return; }
      }
      const link = h("a", { href: URL.createObjectURL(blob), download: file.name });
      document.body.append(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    } finally {
      urls.forEach((u) => URL.revokeObjectURL(u));
    }
  }
  const act = (task) => (b) => busy(b, async () => { await task(); await load(); });
  function card(o) {
    const name = h("input", { value: o.name, placeholder: t("outfit.name"), "aria-label": t("outfit.name"), maxlength: 120 });
    const el = outfitCard(o, { title: o.name || `${t("occ." + o.occasion)} #${o.id}`, details: Boolean(id), actions: [
      h("a", { class: "btn gold sm", href: `outfit-builder.html?edit=${o.id}` }, t("outfit.reopen")),
      !id && h("a", { class: "btn ghost sm", href: `outfit-details.html?id=${o.id}` }, t("outfit.details")),
      o.favourite_id ? button("outfit.unfavourite", act(() => Api.del(`/api/favourites/${o.favourite_id}`)), "ghost sm")
        : button("outfit.favourite", act(() => Api.post("/api/favourites", { outfit_id: o.id })), "ghost sm"),
      button("outfit.share", (b) => busy(b, async () => {
        try { await shareImage(o); } catch { toast(t("msg.imageFailed"), true); }
      }), "ghost sm"),
      button("common.delete", async (b) => {
        if (!(await confirmDialog("confirm.deleteOutfit"))) return;
        busy(b, async () => { await Api.del(`/api/outfits/${o.id}`); toast(t("msg.deleted")); if (id) location.href = "outfit-details.html"; else await load(); });
      }, "danger sm")] });
    el.querySelector(".body").append(
      h("p", { class: "small muted" }, `${t("outfit.savedRating")}: ${o.saved_total}/100 · ${I18n.date(o.created_at)} · ${t("source." + o.source)}`),
      id ? h("div", { class: "row" }, name, button("common.save", act(async () => { await Api.put(`/api/outfits/${o.id}`, { name: name.value }); toast(t("msg.saved")); }), "sm")) : "");
    return el;
  }
  content.replaceChildren(pageHead(isFav ? "nav.favourites" : "nav.combinations", isFav ? null : "outfit.evaluationSub"), grid);
  await load();
});