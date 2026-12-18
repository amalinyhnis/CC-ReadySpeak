// The settings page: change the profile, or delete all data.

function showProfile(user) {
  $("name").value = user.name;
  $("email").value = user.email || "";
  $("created").textContent = `Account created: ${fmtDate(user.created_at)}`;
}

function profileMessage(text, isError) {
  $("profileMsg").textContent = text;
  $("profileMsg").className = "msg" + (isError ? " error" : "");
}

$("profileForm").onsubmit = async (ev) => {
  ev.preventDefault();
  profileMessage("");
  try {
    const user = await api(`/api/users/${ReadyTalk.userId()}`, "PATCH", {
      name: $("name").value, email: $("email").value,
    });
    showProfile(user);
    profileMessage("Changes saved.");
    await ReadyTalk.refresh();  // the sidebar shows the new name
  } catch (e) {
    profileMessage(e.message, true);
  }
};

armedConfirm($("wipe"), "Click again to delete everything", async () => {
  await api(`/api/users/${ReadyTalk.userId()}/data`, "DELETE");
  ReadyTalk.signOut();  // forgets the deleted user and opens the login screen
});

ReadyTalk.ready.then(user => {
  if (!user) { location.replace("/"); return; }
  showProfile(user);
  $("settings").classList.remove("hidden");
}).catch(e => setStatus(e.message, true));
