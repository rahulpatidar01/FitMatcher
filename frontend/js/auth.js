(async () => {
  // Already signed in: go to dashboard.
  if (Api.token()) return location.replace("dashboard.html");

  await I18n.load(I18n.saved());

  const $ = (id) => document.getElementById(id);
  const message = $("message");

  const say = (text, success) => {
    message.textContent = text;
    message.className = "alert" + (success ? " success" : "");
    message.hidden = false;
  };

  // Language selector
  const picker = $("authLang");

  picker.append(
    ...I18n.LIST.map(([code, native]) =>
      h("option", {
        value: code,
        selected: code === I18n.current()
      }, native)
    )
  );

  picker.addEventListener("change", async () => {
    await I18n.load(picker.value);
    message.hidden = true;
    drawResend();
    showSent();
  });

  let phone = "";
  let wait = 0;
  let timer = 0;
  let notificationTimer = null;
  let notificationHideTimer = null;
  const NOTIFICATION_MS = 8000; // auto-hide after 8 seconds

  // Close button on the notification
  const closeBtn = $("otpNotificationClose");
  if (closeBtn) closeBtn.addEventListener("click", hideOtpNotification);

  // Show entered phone number
  function showSent() {
    if (phone) {
      $("otpSent").textContent = t("auth.otpSent", { phone });
    }
  }

  // Switch between phone and OTP screens
  const show = (view) => {
    ["phoneView", "otpView"].forEach((id) => {
      $(id).hidden = id !== view;
    });
  };

  // Hide OTP notification safely
  function hideOtpNotification() {
    const popup = $("otpNotification");
    if (!popup) return;

    clearTimeout(notificationTimer);
    clearTimeout(notificationHideTimer);
    notificationTimer = null;
    notificationHideTimer = null;

    popup.classList.remove("show");

    // Wait for the fade-out transition, then fully hide.
    notificationHideTimer = setTimeout(() => {
      popup.hidden = true;
      notificationHideTimer = null;
    }, 300);
  }

  // Show demo OTP notification
  function showOtpNotification(code) {
    const popup = $("otpNotification");
    const notificationCode = $("notificationCode");

    if (!popup || !notificationCode) {
      console.error("OTP notification elements are missing.");
      return;
    }

    clearTimeout(notificationTimer);
    clearTimeout(notificationHideTimer);
    notificationTimer = null;
    notificationHideTimer = null;

    notificationCode.textContent = String(code);

    // Reset so the animation restarts on every new code.
    popup.classList.remove("show");
    popup.hidden = false;
    void popup.offsetWidth; // force reflow so the slide-in transition plays
    popup.style.setProperty("--otp-duration", NOTIFICATION_MS + "ms");
    popup.classList.add("show");

    notificationTimer = setTimeout(hideOtpNotification, NOTIFICATION_MS);
  }

  // Resend countdown
  function drawResend() {
    const button = $("resend");

    button.disabled = wait > 0;

    button.textContent = wait > 0
      ? t("auth.resendIn", { n: wait })
      : t("auth.resend");
  }

  function countdown(seconds) {
    clearInterval(timer);

    wait = seconds;
    drawResend();

    timer = setInterval(() => {
      wait -= 1;
      drawResend();

      if (wait <= 0) {
        clearInterval(timer);
        timer = 0;
      }
    }, 1000);
  }

  // Common form submission handler
  function onSubmit(formId, handler) {
    const form = $(formId);

    form.addEventListener("submit", async (e) => {
      e.preventDefault();

      message.hidden = true;

      const btn = form.querySelector("[type=submit]");

      btn.disabled = true;
      btn.classList.add("loading");

      try {
        await handler();
      } catch (error) {
        say(errorText(error));
      } finally {
        btn.disabled = false;
        btn.classList.remove("loading");
      }
    });
  }

  // Request OTP from existing Flask backend
  async function request(number) {
    hideOtpNotification();

    const data = await Api.post(
      "/api/auth/request-otp",
      { phone: number }
    );

    phone = data.phone;

    show("otpView");
    showSent();

    countdown(data.resend_after);

    // Keep OTP input empty.
    $("code").value = "";

    // Display OTP only in demo notification.
    if (
      data.delivery === "console" &&
      data.test_code
    ) {
      showOtpNotification(data.test_code);
    }

    $("code").focus();
  }

  // Mobile number submission
  onSubmit("phoneForm", async () => {
    if (!$("phone").value.trim()) {
      return say(t("err.required_fields"));
    }

    await request($("phone").value);
  });

  // Manual OTP verification
  onSubmit("otpForm", async () => {
    const code = $("code").value.replace(/\s/g, "");

    if (!/^\d{6}$/.test(code)) {
      return say(t("err.otp_wrong"));
    }

    // Backend validates the actual generated OTP.
    const { token, user } = await Api.post(
      "/api/auth/verify-otp",
      { phone, code }
    );

    // Only successful backend verification reaches here.
    Api.setToken(token);

    hideOtpNotification();

    if (user.language) {
      await I18n.load(user.language);
    }

    location.href = user.language
      ? "dashboard.html"
      : "language-selection.html";
  });

  // Resend OTP
  $("resend").addEventListener("click", async () => {
    message.hidden = true;

    try {
      await request(phone);
    } catch (error) {
      say(errorText(error));
    }
  });

  // Change mobile number
  $("changeNumber").addEventListener("click", () => {
    message.hidden = true;

    clearInterval(timer);
    timer = 0;

    hideOtpNotification();

    $("code").value = "";

    phone = "";
    wait = 0;

    show("phoneView");
    $("phone").focus();
  });

})();