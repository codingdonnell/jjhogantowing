// API lives on the Render backend; when Flask serves this page itself, use the same origin.
const API_BASE = (location.hostname === "jjhogan-api.onrender.com" || location.hostname === "localhost" || location.hostname === "127.0.0.1")
  ? ""
  : "https://jjhogan-api.onrender.com";

// Vapi voice assistant (public key is safe to publish)
const VAPI_PUBLIC_KEY = "88d770df-0871-4f58-a6fb-f7d9ff025bf5";
const VAPI_ASSISTANT_ID = "60d84772-b793-47c7-83ef-423e931a9ed4";

const dispatchForm = document.querySelector("#dispatch-form");
const careerForm = document.querySelector("#career-form");
const ticketId = document.querySelector("#ticketId");

ticketId.value = `JJH-${Date.now().toString().slice(-8)}`;
document.querySelector("#year").textContent = new Date().getFullYear();

async function submitForm(form, endpoint, statusElement) {
  const submitButton = form.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  statusElement.className = "form-status";
  statusElement.textContent = "Sending...";

  const data = Object.fromEntries(new FormData(form).entries());

  try {
    const response = await fetch(API_BASE + endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.message || "Please check your entries and try again.");
    }

    statusElement.textContent = result.message;
    statusElement.classList.add("success");
    form.reset();
  } catch (error) {
    statusElement.textContent = error.message || "Unable to send your request.";
    statusElement.classList.add("error");
  } finally {
    submitButton.disabled = false;
  }
}

dispatchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  submitForm(
    dispatchForm,
    "/api/dispatch",
    document.querySelector("#dispatch-status"),
  ).then(() => {
    ticketId.value = `JJH-${Date.now().toString().slice(-8)}`;
  });
});

careerForm.addEventListener("submit", (event) => {
  event.preventDefault();
  submitForm(
    careerForm,
    "/api/job-application",
    document.querySelector("#career-status"),
  );
});

// Talk to Dispatch: opens the Vapi assistant in the browser
window.addEventListener("load", () => {
  const talkButton = document.querySelector("#talk-dispatch");
  if (!window.vapiSDK) {
    if (talkButton) talkButton.style.display = "none";
    return;
  }
  window.vapiSDK.run({
    apiKey: VAPI_PUBLIC_KEY,
    assistant: VAPI_ASSISTANT_ID,
    config: { position: "bottom-right", idle: { title: "Talk to Dispatch", subtitle: "24/7 answering", color: "rgb(16, 24, 32)" } },
  });
  if (talkButton) {
    talkButton.addEventListener("click", () => {
      const widget = document.querySelector("#vapi-support-btn");
      if (widget) widget.click();
      else window.location.href = "tel:+14347912828";
    });
  }
});
