
(() => {
  const $ = (id) => document.getElementById(id);

  const area = $("progressArea");
  const label = $("progressLabel");
  const number = $("progressNumber");
  const fill = $("progressFill");
  const track = $("progressTrack");
  const hint = $("progressHint");
  const errorBox = $("startupError");
  const errorMessage = $("errorMessage");

  const wait = (ms) =>
    new Promise((resolve) => setTimeout(resolve, ms));

  let animationFrame = null;
  let launchId = 0;

  const steps = [
    $("stepSession"),
    $("stepWardrobe"),
    $("stepMatches")
  ];

  function updateStep(index, status) {
    const element = steps[index];

    element.classList.remove("active", "done");

    if (status === "active") {
      element.classList.add("active");
      element.querySelector(".step-status").textContent = "Loading...";
    }

    if (status === "done") {
      element.classList.add("done");
      element.querySelector(".step-icon").textContent = "✓";
      element.querySelector(".step-status").textContent = "Complete";
    }
  }

  function resetSteps() {
    steps.forEach((step, index) => {
      step.classList.remove("active", "done");
      step.querySelector(".step-icon").textContent = index + 1;
      step.querySelector(".step-status").textContent = "";
    });
  }

  function progress(value, title, detail) {
    area.hidden = false;

    const percent = Math.round(value);

    label.textContent = title;
    number.textContent = `${percent}%`;
    fill.style.width = `${percent}%`;

    track.setAttribute("aria-valuenow", String(percent));
    hint.textContent = detail;
  }

  async function runStage(
    start,
    end,
    title,
    detail,
    stepIndex,
    request,
    thisLaunch
  ) {
    const started = performance.now();
    let finished = false;

    updateStep(stepIndex, "active");

    label.textContent = title;
    hint.textContent = detail;

    const animate = () => {
      if (finished || thisLaunch !== launchId) return;

      const elapsed = performance.now() - started;

      // Smooth progress, while waiting for the real API.
      const ratio = Math.min(elapsed / 4000, 0.97);
      const estimated = start + (end - start) * ratio;

      progress(
        Math.min(end - 1, estimated),
        title,
        detail
      );

      animationFrame = requestAnimationFrame(animate);
    };

    animationFrame = requestAnimationFrame(animate);

    try {
      const result = await request();

      // Keep each step visible for at least 1.8 seconds.
      const elapsed = performance.now() - started;

      if (elapsed < 1800) {
        await wait(1800 - elapsed);
      }

      if (thisLaunch !== launchId) return;

      finished = true;
      cancelAnimationFrame(animationFrame);

      progress(end, title, detail);
      updateStep(stepIndex, "done");

      return result;

    } catch (error) {
      finished = true;
      cancelAnimationFrame(animationFrame);
      throw error;
    }
  }

  function showError(error) {
    area.hidden = true;
    errorBox.hidden = false;

    errorMessage.textContent =
      error && error.code === "network"
        ? "Please check your internet connection or make sure the FitMatcher server is running."
        : "FitMatcher couldn't finish loading. Please try again.";
  }

  async function launch() {
    const thisLaunch = ++launchId;

    if (animationFrame) {
      cancelAnimationFrame(animationFrame);
    }

    errorBox.hidden = true;
    area.hidden = true;

    fill.style.width = "0%";
    number.textContent = "0%";
    track.setAttribute("aria-valuenow", "0");

    resetSteps();

    // Minimum time for the opening experience.
    const logoMinimum = wait(5000);

    try {
      progress(
        0,
        "Checking session...",
        "Getting your FitMatcher experience ready"
      );

      if (typeof I18n !== "undefined") {
        await I18n.load(I18n.saved());
      }

      // User is not logged in.
      if (!Api.token()) {
        await logoMinimum;

        if (thisLaunch !== launchId) return;

        location.replace("login.html");
        return;
      }

      // STEP 1: Verify session.
      const profile = await runStage(
        0,
        30,
        "Checking session...",
        "Verifying your account securely",
        0,
        () => Api.get("/api/auth/profile"),
        thisLaunch
      );

      if (thisLaunch !== launchId) return;

      // STEP 2: Load wardrobe.
      await runStage(
        30,
        70,
        "Loading your wardrobe...",
        "Getting your saved clothes",
        1,
        () => Api.get("/api/clothes"),
        thisLaunch
      );

      if (thisLaunch !== launchId) return;

      // STEP 3: Prepare matches.
      await runStage(
        70,
        100,
        "Preparing matches...",
        "Getting your outfit recommendations ready",
        2,
        () => Api.get("/api/ai/recommendations"),
        thisLaunch
      );

      if (thisLaunch !== launchId) return;

      progress(
        100,
        "All set!",
        "Opening your FitMatcher dashboard"
      );

      if (
        profile &&
        profile.language &&
        typeof I18n !== "undefined" &&
        profile.language !== I18n.current()
      ) {
        await I18n.load(profile.language);
      }

      await logoMinimum;

      if (thisLaunch !== launchId) return;

      location.replace(
        profile && profile.language
          ? "dashboard.html"
          : "language-selection.html"
      );

    } catch (error) {
      if (thisLaunch !== launchId) return;

      console.error("FitMatcher startup error:", error);

      await logoMinimum;

      if (thisLaunch !== launchId) return;

      showError(error);
    }
  }

  $("retryButton").addEventListener("click", launch);

  launch();
})();
