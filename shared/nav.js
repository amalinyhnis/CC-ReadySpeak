/* ReadyTalk sidebar, used by every page. Add it with:
     <script src="/shared/nav.js" defer></script>
   It shows only when a user is signed in. It needs the Module 4 API on the same address (run main.py in the project root).

   Pages can use:
     ReadyTalk.ready      promise: the signed-in user {id, name, email, created_at}, or null
     ReadyTalk.userId()   the stored user id, or null
     ReadyTalk.signIn(id) remember this user, then draw the sidebar
     ReadyTalk.refresh()  load the user again, for example after a name change
     ReadyTalk.signOut()  forget the user and go to the login screen. It does not delete data. */
(() => {
  const KEY = "readytalk_user_id";
  const ICONS = {
    progress: ["M4 4v16h16", "M8 14l3.5-4 3 2.5L20 7"],
    record: ["M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3z", "M5.5 11a6.5 6.5 0 0 0 13 0", "M12 17.5V21"],
    analyse: ["M3 12h4l3-7 4 14 3-7h4"],
    settings: ["M4 7h9M17 7h3M4 17h3M11 17h9", "M15 5a2 2 0 1 0 0 4 2 2 0 0 0 0-4z", "M9 15a2 2 0 1 0 0 4 2 2 0 0 0 0-4z"],
  };
  // Order follows the agent loop: perceive (Record), reason and act (Analyse), remember (Progress).
  const LINKS = [
    { label: "Record", icon: "record" },  // Module 1: add href: "/record" when the page exists
    { label: "Analyse", icon: "analyse", href: "/analyse" },
    { label: "Progress", icon: "progress", href: "/progress" },
    { label: "Settings", icon: "settings", href: "/settings" },
  ];
  const HELP = [
    "Recording is coming soon. It will open from Record in the sidebar.",
    "Scores go from 0 to 100. 75 and above is good, 50 to 74 is okay, and below 50 needs work.",
    "To delete data: use Delete beside a session, or Settings to delete everything.",
  ];

  // ---------- who is signed in ----------
  let memoryId = null;  // used when the browser blocks localStorage

  function userId() {
    let id = memoryId;
    try { id = localStorage.getItem(KEY) || memoryId; } catch (e) {}
    return /^\d+$/.test(id || "") ? id : null;
  }

  function storeId(id) {
    memoryId = id === null ? null : String(id);
    try {
      if (id === null) localStorage.removeItem(KEY);
      else localStorage.setItem(KEY, memoryId);
    } catch (e) {}
  }

  async function refresh() {
    const id = userId();
    let user = null;
    if (id) {
      const res = await fetch(`/api/users/${id}`);
      if (res.ok) user = await res.json();
      else if (res.status === 404) storeId(null);  // the user was deleted
      else throw new Error("Could not load your profile. Try again.");
    }
    draw(user);
    return user;
  }

  function signIn(id) {
    storeId(id);
    return refresh();
  }

  // Sign-out goes to "/", the sign-in page.
  function signOut() {
    storeId(null);
    draw(null);
    location.href = "/";
  }

  // ---------- drawing ----------
  function make(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function icon(name) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    ICONS[name].forEach(d => {
      const path = document.createElementNS(ns, "path");
      path.setAttribute("d", d);
      svg.append(path);
    });
    return svg;
  }

  function navLink({ label, icon: name, href }) {
    const link = make(href ? "a" : "span", "nav-link");
    // A link with no page yet shows only "Coming soon". Screen readers also hear its name.
    const tip = make("span", "nav-tip", href ? label : "Coming soon");
    tip.setAttribute("aria-hidden", "true");
    link.setAttribute("aria-label", href ? label : `${label}: coming soon`);
    if (href) {
      link.href = href;
      const here = location.pathname.replace(/index\.html$/, "");
      if (here === href) link.setAttribute("aria-current", "page");
    } else {
      link.setAttribute("role", "link");
      link.setAttribute("aria-disabled", "true");
      link.tabIndex = 0;
    }
    link.append(icon(name), tip);
    return link;
  }

  function helpDialog(onClose) {
    const dialog = make("dialog", "nav-help");
    dialog.setAttribute("aria-label", "Help");
    const list = make("ul");
    HELP.forEach(line => list.append(make("li", "", line)));
    const close = make("button", "", "Close");
    close.onclick = () => dialog.close();
    dialog.append(make("h2", "", "Help"), list, close);
    dialog.onclick = (e) => { if (e.target === dialog) dialog.close(); };  // click outside the box
    dialog.onclose = onClose;
    return dialog;
  }

  let nav = null;
  let closeMenu = () => {};

  function draw(user) {
    if (nav) nav.remove();
    nav = null;
    closeMenu = () => {};
    document.body.classList.toggle("has-nav", Boolean(user));
    if (!user) return;

    nav = make("nav", "nav");
    nav.setAttribute("aria-label", "Main");

    const account = make("div", "nav-account");
    const avatar = make("button", "nav-avatar", [...user.name][0].toUpperCase());
    avatar.setAttribute("aria-label", "Your account");
    avatar.setAttribute("aria-expanded", "false");
    avatar.setAttribute("aria-controls", "nav-menu");

    const menu = make("div", "nav-menu hidden");
    menu.id = "nav-menu";
    const settings = make("a", "nav-item", "Settings");
    settings.href = "/settings";
    const help = make("button", "nav-item", "Help");
    const out = make("button", "nav-item nav-out", "Sign out");
    menu.append(make("p", "nav-name", user.name), make("p", "nav-email", user.email || "No email"),
                make("hr"), settings, help, make("hr"), out);

    const dialog = helpDialog(() => avatar.focus());
    const toggle = (open) => {
      menu.classList.toggle("hidden", !open);
      avatar.setAttribute("aria-expanded", String(open));
    };
    closeMenu = () => toggle(false);
    avatar.onclick = () => toggle(menu.classList.contains("hidden"));
    help.onclick = () => { toggle(false); dialog.showModal(); };
    out.onclick = signOut;
    account.onkeydown = (e) => {
      if (e.key !== "Escape" || menu.classList.contains("hidden")) return;
      toggle(false);
      avatar.focus();
    };

    account.append(avatar, menu);
    nav.append(...LINKS.map(navLink), account, dialog);
    document.body.prepend(nav);
  }

  document.addEventListener("click", (e) => {
    if (nav && !nav.querySelector(".nav-account").contains(e.target)) closeMenu();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenu(); });
  // The Back button can show an old copy of a page after signing out. Load it again.
  window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });

  const ready = refresh();
  ready.catch(() => {});  // pages that use `ready` show the error themselves
  window.ReadyTalk = { ready, userId, signIn, refresh, signOut };
})();
