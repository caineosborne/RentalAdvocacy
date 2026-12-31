const form = document.querySelector("#question-form");
const button = form.querySelector("button");
const status = document.querySelector("#status");
const result = document.querySelector("#result");

form.elements.question.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.ctrlKey || event.altKey
      || event.metaKey || event.isComposing) return;

  event.preventDefault();
  if (!event.repeat && !button.disabled) form.requestSubmit(button);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (button.disabled) return;

  result.replaceChildren();
  const question = form.elements.question.value.trim();
  if (!question) {
    status.textContent = "Enter a rental law question.";
    return;
  }

  button.disabled = true;
  status.textContent = "Searching the legislation and checking the evidence…";
  try {
    const response = await fetch(form.dataset.endpoint, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        question,
        accommodation_type: form.elements.accommodation_type.value || null,
        agreement_type: form.elements.agreement_type.value || null,
        agreement_signed: form.elements.agreement_signed.value || null,
        agreement_start: form.elements.agreement_start.value || null,
        agreement_end: form.elements.agreement_end.value || null,
        event_date: form.elements.event_date.value || null,
      }),
    });
    if (!response.ok) {
      const error = await response.json();
      status.textContent = typeof error.detail === "string"
        ? error.detail : "Check your question and try again.";
      return;
    }
    // This endpoint returns a server-rendered Jinja template with escaping enabled.
    result.innerHTML = await response.text();
    status.textContent = "Legislative review complete.";
  } catch {
    status.textContent = "Could not reach the application. Try again.";
  } finally {
    button.disabled = false;
  }
});


result.addEventListener("click", (event) => {
  const citation = event.target.closest('a[href^="#provision-"]');
  if (!citation) return;
  const target = document.getElementById(citation.hash.slice(1));
  for (let parent = target; parent && parent !== result; parent = parent.parentElement) {
    if (parent instanceof HTMLDetailsElement) parent.open = true;
  }
});

result.addEventListener("click", async (event) => {
  const copy = event.target.closest(".qa-copy-button");
  if (!copy) return;

  const controls = copy.closest(".qa-copy");
  const headings = controls.querySelector("textarea");
  const message = controls.querySelector('[role="status"]');
  message.textContent = "";
  try {
    await navigator.clipboard.writeText(headings.value);
    headings.hidden = true;
    message.textContent = "Headings copied.";
  } catch {
    headings.hidden = false;
    headings.select();
    message.textContent = "Copy the selected headings manually.";
  }
});
