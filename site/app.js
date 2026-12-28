const CFG = window.JJ_CONFIG || {};

function api(path, opts) {
  return fetch(CFG.API_BASE + path, opts).then(function (r) {
    return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || "Request failed"); return j; });
  });
}
function val(id) { var el = document.getElementById(id); return el ? el.value.trim() : ""; }

// 1. Online tow request -> backend -> email to the owner
const towForm = document.getElementById("estimate-form");
const dispatchStatus = document.getElementById("dispatch-status");
if (towForm) {
  towForm.addEventListener("submit", function (e) {
    e.preventDefault();
    const btn = towForm.querySelector("button[type=submit]");
    btn.disabled = true;
    dispatchStatus.className = "status-msg";
    dispatchStatus.textContent = "Sending your request...";
    api("/api/dispatch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: val("cust-name"), phone: val("cust-phone"), service: val("service-type"),
        pickup: val("pickup-address"), dropoff: val("dropoff-address"), vehicle: val("vehicle-info"),
        drivetrain: val("drivetrain"), keys: val("key-status"), safety: val("safety-status")
      })
    }).then(function () {
      dispatchStatus.textContent = "Request sent. Dispatch will call you back shortly. For anything urgent, call (434) 791-2828.";
      towForm.reset();
    }).catch(function () {
      dispatchStatus.className = "status-msg error";
      dispatchStatus.textContent = "We couldn't send that. Please call (434) 791-2828.";
    }).finally(function () { btn.disabled = false; });
  });
}

// 2. Talk to Dispatch: Vapi voice assistant in the browser
const talkBtn = document.getElementById("talk-btn");
if (talkBtn) {
  let vapiInstance = null;
  window.addEventListener("load", function () {
    if (!window.vapiSDK) { talkBtn.style.display = "none"; return; }
    vapiInstance = window.vapiSDK.run({
      apiKey: CFG.VAPI_PUBLIC_KEY,
      assistant: CFG.VAPI_ASSISTANT_ID,
      config: { position: "bottom-right", idle: { title: "Talk to Dispatch", subtitle: "24/7 AI answering", color: "rgb(198, 40, 40)" } }
    });
  });
  talkBtn.addEventListener("click", function () {
    const widgetBtn = document.getElementById("vapi-support-btn");
    if (widgetBtn) widgetBtn.click();
    else window.location.href = "tel:" + CFG.PHONE;
  });
}

// 3. Owner portal: recent calls and requests
const loginSection = document.getElementById("login-section");
const ownerDashboard = document.getElementById("owner-dashboard");
const ownerLoginForm = document.getElementById("owner-login-form");
const loginError = document.getElementById("login-error");
const logoutBtn = document.getElementById("logout-btn");

function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

function loadCalls(key) {
  return api("/api/calls", { headers: { "X-Owner-Key": key } }).then(function (rows) {
    const list = document.getElementById("calls-list");
    document.getElementById("calls-status").textContent = rows.length ? "" : "No calls or requests yet.";
    list.innerHTML = rows.map(function (r) {
      const d = r.details || {};
      const fields = Object.keys(d).map(function (k) { return "<div><b>" + esc(k.replace(/_/g, " ")) + ":</b> " + esc(d[k]) + "</div>"; }).join("");
      return '<div class="dashboard-block"><h3>' + esc(r.kind || "call") + " &middot; " + esc(new Date(r.received_at).toLocaleString()) + "</h3>" +
        fields + (r.summary ? "<p>" + esc(r.summary) + "</p>" : "") + "</div>";
    }).join("");
  });
}

if (ownerLoginForm) {
  const saved = sessionStorage.getItem("jj_owner_key");
  function show(key) {
    return loadCalls(key).then(function () {
      sessionStorage.setItem("jj_owner_key", key);
      loginSection.classList.add("hidden");
      ownerDashboard.classList.remove("hidden");
    });
  }
  if (saved) show(saved).catch(function () { sessionStorage.removeItem("jj_owner_key"); });
  ownerLoginForm.addEventListener("submit", function (e) {
    e.preventDefault();
    loginError.textContent = "Checking...";
    show(val("owner-pass")).then(function () { loginError.textContent = ""; })
      .catch(function () { loginError.textContent = "Wrong password, or the server is waking up. Try again in a minute."; });
  });
  logoutBtn.addEventListener("click", function () {
    sessionStorage.removeItem("jj_owner_key");
    ownerDashboard.classList.add("hidden");
    loginSection.classList.remove("hidden");
  });
}

// 4. Job application -> backend -> email to the owner
const careerForm = document.getElementById("career-form");
const careerStatus = document.getElementById("career-status");
if (careerForm) {
  careerForm.addEventListener("submit", function (e) {
    e.preventDefault();
    careerStatus.className = "status-msg";
    careerStatus.textContent = "Sending...";
    api("/api/apply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: val("app-name"), phone: val("app-phone"), email: val("app-email"), role: val("app-role"),
        license: val("app-license"), availability: val("app-availability"), experience: val("app-experience")
      })
    }).then(function () {
      careerStatus.textContent = "Thanks for applying to JJ Hogan Towing! We'll be in touch.";
      careerForm.reset();
    }).catch(function () {
      careerStatus.className = "status-msg error";
      careerStatus.textContent = "We couldn't send that. Please call (434) 791-2828.";
    });
  });
}
