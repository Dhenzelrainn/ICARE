(() => {
  const form = document.getElementById("registration-preview-form");
  if (!form) return;

  const panels = Array.from(form.querySelectorAll("[data-step-panel]"));
  const stepIndicators = Array.from(
    document.querySelectorAll("[data-step-indicator]")
  );
  const stepSummaries = Array.from(
    document.querySelectorAll("[data-step-summary]")
  );
  const backButton = document.getElementById("registration-back");
  const nextButton = document.getElementById("registration-next");
  const previewButton = document.getElementById("preview-registration");
  const stepCount = document.getElementById("registration-step-count");
  const progress = document.getElementById("registration-progress");
  const previewResult = document.getElementById("registration-preview-result");
  const stepNames = [
    "Personal details",
    "Address",
    "LGU / work details",
    "Account details",
    "Review",
  ];
  const completedSteps = new Set();
  let currentStep = 1;

  function fieldLabel(control) {
    const label = form.querySelector(`label[for="${control.id}"]`);
    return label?.childNodes[0]?.textContent.trim() || "This field";
  }

  function validationMessage(control) {
    if (control.validity.customError) return control.validationMessage;

    if (control.validity.valueMissing) {
      if (control.tagName === "SELECT") return "Select an option.";
      return `${fieldLabel(control)} is required.`;
    }

    if (control.validity.typeMismatch && control.type === "email") {
      return "Enter a valid email address.";
    }

    if (control.validity.rangeOverflow && control.type === "date") {
      return "Birth date cannot be in the future.";
    }

    if (control.validity.patternMismatch && control.name === "mobile") {
      return "Enter an 11-digit mobile number.";
    }

    return "Check this value.";
  }

  function setFieldValidity(control) {
    const error = form.querySelector(`[data-field-error="${control.name}"]`);
    const isValid = control.checkValidity();

    control.classList.toggle("is-invalid", !isValid);
    if (isValid) {
      control.removeAttribute("aria-invalid");
    } else {
      control.setAttribute("aria-invalid", "true");
    }
    if (error) error.textContent = isValid ? "" : validationMessage(control);

    return isValid;
  }

  function validatePanel(panel) {
    let firstInvalid = null;

    updatePasswordMatch();
    panel.querySelectorAll("input, select").forEach((control) => {
      if (!control.willValidate || setFieldValidity(control)) return;
      if (!firstInvalid) firstInvalid = control;
    });

    if (firstInvalid) {
      firstInvalid.focus();
      return false;
    }
    return true;
  }

  function updatePasswordMatch() {
    const password = form.elements.namedItem("password");
    const confirmation = form.elements.namedItem("confirm_password");
    const mismatch = confirmation.value && password.value !== confirmation.value;

    confirmation.setCustomValidity(mismatch ? "Passwords must match." : "");
    if (confirmation.hasAttribute("aria-invalid")) {
      setFieldValidity(confirmation);
    }
  }

  function updateStepStatus() {
    stepIndicators.forEach((indicator) => {
      const step = Number(indicator.dataset.stepIndicator);
      const isCurrent = step === currentStep;
      indicator.classList.toggle("is-current", isCurrent);
      indicator.classList.toggle("is-complete", completedSteps.has(step));
      if (isCurrent) {
        indicator.setAttribute("aria-current", "step");
      } else {
        indicator.removeAttribute("aria-current");
      }
    });

    stepSummaries.forEach((summary) => {
      const step = Number(summary.dataset.stepSummary);
      const isCurrent = step === currentStep;
      summary.classList.toggle("is-current", isCurrent);
      summary.classList.toggle("is-complete", completedSteps.has(step));

      const status = summary.querySelector("[data-step-status]");
      status.textContent = completedSteps.has(step)
        ? "Complete"
        : isCurrent
          ? "In progress"
          : "Not started";
    });

    const currentPanel = panels.find(
      (panel) => Number(panel.dataset.stepPanel) === currentStep
    );
    panels.forEach((panel) => {
      panel.hidden = panel !== currentPanel;
    });

    stepCount.textContent = `Step ${currentStep} of ${panels.length}: ${stepNames[currentStep - 1]}`;
    progress.setAttribute("aria-valuenow", String(currentStep));
    progress.setAttribute(
      "aria-valuetext",
      `Step ${currentStep} of ${panels.length}: ${stepNames[currentStep - 1]}`
    );
    progress.querySelector("span").style.width =
      `${(currentStep / panels.length) * 100}%`;

    backButton.hidden = currentStep === 1;
    nextButton.hidden = currentStep === panels.length;
    previewButton.hidden = currentStep !== panels.length;
    if (currentStep < panels.length) {
      nextButton.textContent = `Next: ${stepNames[currentStep]}`;
    }

    if (currentStep === panels.length) renderReview();
  }

  function markCurrentStepIncomplete() {
    let changed = false;

    for (let step = currentStep; step <= panels.length; step += 1) {
      changed = completedSteps.delete(step) || changed;
    }

    if (changed) updateStepStatus();
  }

  function moveToStep(step, moveFocus = true) {
    currentStep = step;
    previewResult.hidden = true;
    updateStepStatus();

    if (moveFocus) {
      panels[step - 1].querySelector("h2").focus();
    }
  }

  function advanceStep() {
    const panel = panels[currentStep - 1];
    if (!validatePanel(panel)) return;
    completedSteps.add(currentStep);
    moveToStep(currentStep + 1);
  }

  function finishPreview() {
    completedSteps.add(currentStep);
    updateStepStatus();
    previewResult.textContent = "Preview complete. No account was created.";
    previewResult.hidden = false;
    previewResult.focus();
  }

  function reviewValue(name, fallback = "Not provided") {
    const element = form.elements.namedItem(name);
    return element?.value.trim() || fallback;
  }

  function setReviewValue(name, value) {
    const target = document.querySelector(`[data-review-value="${name}"]`);
    if (target) target.textContent = value;
  }

  function formatBirthDate(value) {
    if (!value) return "Not provided";
    const date = new Date(`${value}T00:00:00`);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleDateString(undefined, {
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  }

  function renderReview() {
    const name = [
      reviewValue("first_name", ""),
      reviewValue("middle_name", ""),
      reviewValue("surname", ""),
    ].filter(Boolean).join(" ");
    const image = form.elements.namedItem("profile_image").files[0];

    setReviewValue("name", name || "Not provided");
    setReviewValue("email", reviewValue("email"));
    setReviewValue("mobile", reviewValue("mobile"));
    setReviewValue("birth_date", formatBirthDate(reviewValue("birth_date", "")));
    setReviewValue("age", reviewValue("age"));
    setReviewValue("gender", reviewValue("gender"));
    setReviewValue("profile_image", image?.name || "Not added");
    setReviewValue("barangay", reviewValue("barangay"));
    setReviewValue("street", reviewValue("street"));
    setReviewValue("username", reviewValue("username"));
  }

  function updateAge() {
    const birthDateField = form.elements.namedItem("birth_date");
    const today = new Date();
    birthDateField.max = [
      today.getFullYear(),
      String(today.getMonth() + 1).padStart(2, "0"),
      String(today.getDate()).padStart(2, "0"),
    ].join("-");

    const birthDate = birthDateField.value;
    const ageField = form.elements.namedItem("age");
    if (!birthDate) {
      ageField.value = "";
      return;
    }

    const birth = new Date(`${birthDate}T00:00:00`);
    if (Number.isNaN(birth.getTime()) || birth > today) {
      ageField.value = "";
      return;
    }

    let age = today.getFullYear() - birth.getFullYear();
    const birthdayHasNotPassed =
      today.getMonth() < birth.getMonth()
      || (
        today.getMonth() === birth.getMonth()
        && today.getDate() < birth.getDate()
      );
    if (birthdayHasNotPassed) age -= 1;
    ageField.value = String(age);
  }

  async function loadBarangays() {
    const select = form.elements.namedItem("barangay");
    const status = document.getElementById("barangay-status");

    try {
      const response = await fetch(form.dataset.barangaysUrl, {
        headers: { Accept: "application/json" },
      });
      if (!response.ok) throw new Error("Barangays could not be loaded.");

      const values = await response.json();
      if (!Array.isArray(values)) throw new Error("Invalid barangay list.");

      const barangays = [...new Set(values)]
        .filter((value) => typeof value === "string" && value.trim())
        .map((value) => value.trim())
        .sort((first, second) => first.localeCompare(second));
      select.replaceChildren(new Option("Select barangay", ""));
      barangays.forEach((barangay) => {
        select.add(new Option(barangay, barangay));
      });

      status.textContent = barangays.length
        ? "Barangay list loaded."
        : "No barangays are available.";
    } catch {
      select.replaceChildren(new Option("Barangay list unavailable", ""));
      status.textContent =
        "Barangay list could not be loaded. Refresh this page to try again.";
    }
  }

  nextButton.addEventListener("click", () => {
    advanceStep();
  });

  backButton.addEventListener("click", () => {
    if (currentStep > 1) moveToStep(currentStep - 1);
  });

  previewButton.addEventListener("click", () => {
    finishPreview();
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (currentStep === panels.length) {
      finishPreview();
      return;
    }
    advanceStep();
  });

  form.addEventListener("input", (event) => {
    const control = event.target;
    if (!(control instanceof HTMLInputElement || control instanceof HTMLSelectElement)) {
      return;
    }

    if (control.id === "birth_date") updateAge();
    if (control.name === "password" || control.name === "confirm_password") {
      updatePasswordMatch();
    }
    if (control.hasAttribute("aria-invalid")) setFieldValidity(control);
    markCurrentStepIncomplete();
    if (currentStep === panels.length) renderReview();
  });

  form.addEventListener("change", (event) => {
    const control = event.target;
    if (control instanceof HTMLInputElement || control instanceof HTMLSelectElement) {
      if (control.hasAttribute("aria-invalid")) setFieldValidity(control);
      markCurrentStepIncomplete();
      if (currentStep === panels.length) renderReview();
    }
  });

  updateStepStatus();
  updateAge();
  loadBarangays();
})();
