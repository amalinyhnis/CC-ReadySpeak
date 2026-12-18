// The login screen in index.html: sign in, create an account, and fill in the demo account.
// This is a demo login. The API does not check who is asking (see "Security notes" in README.md).

// Show the progress page if a user is signed in, or the login screen if not.
async function start(userPromise) {
  let user = null;
  try {
    user = await userPromise;
  } catch (e) {
    setStatus(e.message, true);
  }
  $("login").classList.toggle("hidden", Boolean(user));
  $("app").classList.toggle("hidden", !user);
  if (user) await loadProgress();
  else await checkDemo();
}

// The demo button shows only when the server is in demo mode.
async function checkDemo() {
  try {
    const demo = await api("/api/demo");
    $("fillDemo").classList.remove("hidden");
    return demo;
  } catch (e) {
    $("fillDemo").classList.add("hidden");
    return null;
  }
}

function showForm(id) {
  ["signInForm", "registerForm"].forEach(form => $(form).classList.toggle("hidden", form !== id));
  $("loginError").textContent = "";
  $(id).querySelector("input").focus();
}

// Send a form. Both answers contain the user's id.
function onSubmit(formId, path, readFields) {
  $(formId).onsubmit = async (ev) => {
    ev.preventDefault();
    const button = $(formId).querySelector("button[type=submit]");
    $("loginError").textContent = "";
    button.disabled = true;
    try {
      const user = await api(path, "POST", readFields());
      $(formId).reset();  // do not keep the password in the page
      setStatus("");
      await start(ReadyTalk.signIn(user.id));
    } catch (e) {
      $("loginError").textContent = e.message;
    } finally {
      button.disabled = false;
    }
  };
}

onSubmit("signInForm", "/api/auth/login", () => ({ email: $("email").value, password: $("password").value }));
onSubmit("registerForm", "/api/auth/register", () => ({
  name: $("newName").value, email: $("newEmail").value, password: $("newPassword").value,
}));

$("fillDemo").onclick = async () => {
  const demo = await checkDemo();
  if (!demo) return;
  $("email").value = demo.email;
  $("password").value = demo.password;
  $("loginError").textContent = "";
};
$("toRegister").onclick = () => showForm("registerForm");
$("toSignIn").onclick = () => showForm("signInForm");

start(ReadyTalk.ready);
