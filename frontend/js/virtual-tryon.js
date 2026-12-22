startPage(async (content) => {
  let resultUrl = null;

  const title = h("div", { class: "page-head" },
    h("h1", {}, t("tryon.title")),
    h("p", { class: "muted" }, t("tryon.subtitle"))
  );

  function uploadBox(id, labelKey) {
    const input = h("input", {
      id,
      type: "file",
      accept: "image/png,image/jpeg,image/webp"
    });

    const preview = h("img", {
      class: "vt-preview",
      alt: t(labelKey),
      hidden: true
    });

    const placeholder = h("div", {
      class: "vt-placeholder"
    },
      h("span", { class: "disc" }, icon("upload")),
      h("span", {}, t("tryon.choose"))
    );

    input.addEventListener("change", () => {
      const file = input.files[0];
      if (!file) return;

      if (!file.type.startsWith("image/")) {
        toast(t("tryon.invalid_image"), true);
        input.value = "";
        return;
      }

      if (file.size > 30 * 1024 * 1024) {
         toast(t("tryon.too_large"), true);
         input.value = "";
         return;
      }

      preview.src = URL.createObjectURL(file);
      preview.hidden = false;
      placeholder.hidden = true;
    });

    return {
      element: h("label", { class: "vt-upload", for: id },
        h("strong", {}, t(labelKey)),
        placeholder,
        preview,
        input
      ),
      input
    };
  }

  const person = uploadBox("vt-person", "tryon.person");
  const garment = uploadBox("vt-garment", "tryon.garment");

  const category = h("select", {
    id: "vt-category",
    class: "vt-select"
  },
    h("option", { value: "tops" }, t("tryon.tops")),
    h("option", { value: "bottoms" }, t("tryon.bottoms")),
    h("option", { value: "one-pieces" }, t("tryon.onepieces"))
  );

  const photoType = h("select", {
    id: "vt-photo-type",
    class: "vt-select"
  },
    h("option", { value: "flat-lay" }, t("tryon.flatlay")),
    h("option", { value: "model" }, t("tryon.model"))
  );

  const fast = h("select", {
    id: "vt-speed",
    class: "vt-select"
  },
    h("option", { value: "true" }, t("tryon.fast")),
    h("option", { value: "false" }, t("tryon.balanced"))
  );

  const generateButton = h("button", {
    class: "btn gold block",
    type: "button"
  }, t("tryon.generate"));

  const status = h("p", {
    class: "vt-status muted",
    role: "status"
  }, t("tryon.start_hint"));

  const output = h("div", {
    class: "vt-output"
  });

  const download = h("a", {
    class: "btn ghost",
    hidden: true,
    download: "fitmatcher-tryon.jpg"
  }, t("tryon.download"));

  generateButton.addEventListener("click", async () => {
    const personFile = person.input.files[0];
    const garmentFile = garment.input.files[0];

    if (!personFile || !garmentFile) {
      toast(t("tryon.both_required"), true);
      return;
    }

    generateButton.disabled = true;
    generateButton.classList.add("loading");
    status.textContent = t("tryon.generating");
    output.replaceChildren();
    download.hidden = true;

    if (resultUrl) {
      URL.revokeObjectURL(resultUrl);
      resultUrl = null;
    }

    const form = new FormData();
    form.append("person_image", personFile);
    form.append("garment_image", garmentFile);
    form.append("category", category.value);
    form.append("garment_photo_type", photoType.value);
    form.append("fast", fast.value);

    try {
      const base = window.FM_CONFIG.API_BASE.replace(/\/$/, "");

      const response = await fetch(
        base + "/api/virtual-tryon/generate",
        {
          method: "POST",
          headers: {
            Authorization: "Bearer " + Api.token()
          },
          body: form
        }
      );

      if (!response.ok) {
        let errorCode = "tryon_generation_failed";

        try {
          const data = await response.json();
          errorCode = data.error?.code || errorCode;
        } catch {}

        throw new Error(errorCode);
      }

      const imageBlob = await response.blob();

      if (!imageBlob.type.startsWith("image/")) {
        throw new Error("invalid_response");
      }

      resultUrl = URL.createObjectURL(imageBlob);

      const image = h("img", {
        src: resultUrl,
        alt: t("tryon.result_title"),
        class: "vt-result-image"
      });

      output.replaceChildren(
        h("h2", {}, t("tryon.result_title")),
        image
      );

      download.href = resultUrl;
      download.hidden = false;
      status.textContent = t("tryon.success");

   } catch (error) {
  console.error("Virtual try-on error:", error);

  const errorMessage = error?.message || "unknown_error";

  status.textContent = t("tryon.failed") + " (" + errorMessage + ")";
  toast(t("tryon.failed") + " (" + errorMessage + ")", true);
  

    } finally {
      generateButton.disabled = false;
      generateButton.classList.remove("loading");
    }
  });

  content.replaceChildren(
    title,
    h("section", { class: "card vt-card" },
      h("div", { class: "vt-grid" },
        person.element,
        garment.element
      ),

      h("div", { class: "vt-options" },
        field("tryon.category", category),
        field("tryon.photo_type", photoType),
        field("tryon.speed", fast)
      ),

      generateButton,
      status,
      output,
      download
    )
  );
});