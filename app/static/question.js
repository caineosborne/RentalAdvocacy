const form = document.querySelector("#question-form");
const button = form.querySelector("button");
const status = document.querySelector("#status");
const result = document.querySelector("#result");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  result.replaceChildren();
  const question = form.elements.question.value.trim();
  if (!question) {
    status.textContent = "Enter a rental law question.";
    return;
  }

  button.disabled = true;
  status.textContent = "Searching the legislation and checking the evidence…";
  try {
    const response = await fetch("/answer", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question}),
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
