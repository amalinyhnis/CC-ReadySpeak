// Small helpers used by app.js, login.js and settings.js.

const $ = (id) => document.getElementById(id);

function setStatus(text, isError) {
  $("status").textContent = text || "";
  $("status").className = "msg" + (isError ? " error" : "");
}

// Call the API. `body` is sent as JSON. Errors have a message to show, and the HTTP status.
async function api(path, method = "GET", body) {
  const options = { method };
  if (body !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  const res = await fetch(path, options);
  if (!res.ok) {
    let detail = null;
    try { detail = (await res.json()).detail; } catch (e) {}
    if (Array.isArray(detail) && detail.length) detail = detail[0].msg;  // a field was not valid
    const error = new Error(typeof detail === "string" ? detail : "Request failed");
    error.status = res.status;
    throw error;
  }
  return res.status === 204 ? null : res.json();
}

function fmtDate(iso) {
  return new Date(iso + (iso.endsWith("Z") ? "" : "Z")).toLocaleString();
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

// A button that needs two clicks, so data is not deleted by accident.
function armedConfirm(button, armedText, action) {
  const original = button.textContent;
  let timer = null;
  button.addEventListener("click", async (ev) => {
    ev.stopPropagation();
    if (!button.classList.contains("armed")) {
      button.classList.add("armed");
      button.textContent = armedText;
      timer = setTimeout(() => { button.classList.remove("armed"); button.textContent = original; }, 4000);
      return;
    }
    clearTimeout(timer);
    button.classList.remove("armed");
    button.textContent = original;
    try { await action(); } catch (e) { setStatus(e.message, true); }
  });
}
