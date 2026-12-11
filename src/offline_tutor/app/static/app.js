// Offline Tutor screens. Plain JavaScript, no framework; talks only to the
// local server that served this page.
"use strict";

(function () {
  var PING_MS = 5000;

  // Screen tree: each screen knows its parent (for Back) and its crumb label.
  var SCREENS = {
    signin: { parent: null, label: null },
    home: { parent: null, label: "Home" },
    subjects: { parent: "home", label: "Grade 9" },
    topics: { parent: "subjects", label: "Maths" },
    chat: { parent: "topics", label: "Linear equations" },
    closed: { parent: null, label: null }
  };

  var state = { profile: null, screen: "signin", pendingProfile: null, busy: false };

  function $(id) { return document.getElementById(id); }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }

  // --- Markdown-lite -------------------------------------------------------
  // A small, safe subset for tutor text: "## " headings, "- " and "1. "
  // lists, "> " callouts, **bold**, `code` for equations, and paragraphs.
  // Built with createElement and textContent only (never HTML parsing), so any
  // "<" in the text stays text. Each call redraws the whole text, so a reply
  // that grows piece by piece can be drawn again as each piece arrives; a
  // marker that is not closed yet shows as plain text until it is.

  var INLINE = /(`[^`\n]+`|\*\*[^*\n]+\*\*)/;

  function appendInline(parent, text) {
    // split() with a capturing group puts the matches at the odd places.
    text.split(INLINE).forEach(function (part, i) {
      if (!part) { return; }
      if (i % 2 === 0) {
        parent.appendChild(document.createTextNode(part));
      } else if (part.charAt(0) === "`") {
        parent.appendChild(el("code", null, part.slice(1, -1)));
      } else {
        parent.appendChild(el("strong", null, part.slice(2, -2)));
      }
    });
    return parent;
  }

  function renderMarkdown(container, text) {
    container.textContent = "";
    var open = null; // the list, callout or paragraph that the next line may join
    String(text || "").split("\n").forEach(function (raw) {
      var line = raw.replace(/\s+$/, "");
      var m;
      if (!line) {
        open = null;
      } else if ((m = /^#{1,3}\s+(.*)$/.exec(line))) {
        container.appendChild(appendInline(el("h3", "md-heading"), m[1]));
        open = null;
      } else if ((m = /^\s*[-*]\s+(.*)$/.exec(line))) {
        if (!open || open.type !== "ul") {
          open = { type: "ul", node: container.appendChild(el("ul", "md-list")) };
        }
        open.node.appendChild(appendInline(el("li"), m[1]));
      } else if ((m = /^\s*(\d+)[.)]\s+(.*)$/.exec(line))) {
        if (!open || open.type !== "ol") {
          open = { type: "ol", node: container.appendChild(el("ol", "md-list")) };
          if (m[1] !== "1") { open.node.setAttribute("start", m[1]); }
        }
        open.node.appendChild(appendInline(el("li"), m[2]));
      } else if ((m = /^>\s?(.*)$/.exec(line))) {
        if (open && open.type === "quote") {
          appendInline(open.para, " " + m[1]);
        } else {
          var quote = container.appendChild(el("blockquote", "md-callout"));
          open = { type: "quote", node: quote, para: quote.appendChild(el("p")) };
          appendInline(open.para, m[1]);
        }
      } else if (open && open.type === "p") {
        appendInline(open.node, " " + line.trim());
      } else {
        open = { type: "p", node: container.appendChild(el("p")) };
        appendInline(open.node, line.trim());
      }
    });
    return container;
  }

  // --- Reply drawing -------------------------------------------------------
  // A solved reply is drawn from its structured fields (title, steps, answer,
  // check), which come from the verified Solution; any other reply, or a
  // solved one without those fields, is drawn from its text.

  function renderSolved(body, reply) {
    body.appendChild(el("h3", "md-heading", reply.title));
    var list = body.appendChild(el("ol", "md-list steps"));
    reply.steps.forEach(function (step) {
      var item = list.appendChild(el("li"));
      item.appendChild(el("span", "step-label", step.label));
      if (step.math) { item.appendChild(el("code", "step-math", step.math)); }
    });
    var box = body.appendChild(el("div", "answer-box"));
    box.appendChild(el("span", "answer-label", "Answer"));
    box.appendChild(el("span", "answer-value", reply.answer));
    var check = body.appendChild(el("p", "check"));
    check.appendChild(el("span", "tick", "\u2705")).setAttribute("aria-hidden", "true");
    check.appendChild(document.createTextNode(" Check: " + reply.check));
  }

  // A lesson reply has only its section title and one fixed line; the
  // server never sends lesson text.
  function renderLesson(body, reply) {
    body.appendChild(el("h3", "md-heading", reply.title));
    var lines = String(reply.text || "").split("\n");
    body.appendChild(el("p", "lesson-note", lines.slice(1).join(" ")));
  }

  function renderReply(body, reply) {
    body.textContent = "";
    if (reply.kind === "solved" && reply.title && reply.steps && reply.steps.length) {
      renderSolved(body, reply);
    } else if (reply.kind === "lesson" && reply.title) {
      renderLesson(body, reply);
    } else {
      renderMarkdown(body, reply.text);
    }
    return body;
  }

  // --- Server calls -------------------------------------------------------

  function api(method, path, body) {
    var options = { method: method, cache: "no-store", headers: {} };
    if (method === "POST") {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body || {});
    }
    return fetch(path, options).then(function (response) {
      return response.json().then(function (data) {
        if (!response.ok) {
          var error = new Error(data.error || "Something went wrong.");
          error.status = response.status;
          throw error;
        }
        return data;
      });
    });
  }

  // One way to ask the tutor. A later streaming endpoint can replace the
  // body of this function and keep the same reply fields.
  function askTutor(question, mode) {
    return api("POST", "/api/ask", { question: question, mode: mode });
  }

  // --- Heartbeat: the server stops when the pings stop ---------------------

  function startHeartbeat() {
    // A worker keeps pinging even when the window is in the background,
    // where page timers may be slowed down.
    try {
      var worker = new Worker("ping-worker.js");
      worker.onmessage = function (event) {
        if (event.data === "down") { showStopped(); }
      };
      worker.postMessage({ intervalMs: PING_MS });
      state.worker = worker;
      return;
    } catch (e) {
      // Fall back to a page timer.
    }
    state.timer = window.setInterval(function () {
      fetch("/api/ping", { cache: "no-store" }).catch(showStopped);
    }, PING_MS);
  }

  function stopHeartbeat() {
    if (state.worker) { state.worker.terminate(); state.worker = null; }
    if (state.timer) { window.clearInterval(state.timer); state.timer = null; }
  }

  function showStopped() {
    stopHeartbeat();
    if (state.screen !== "closed") { show("closed"); }
  }

  // --- Navigation ----------------------------------------------------------

  function trail(name) {
    var names = [];
    for (var n = name; n; n = SCREENS[n].parent) { names.unshift(n); }
    return names.filter(function (n) { return SCREENS[n].label; });
  }

  function renderCrumbs(name) {
    var list = $("crumbs");
    list.textContent = "";
    var names = trail(name);
    names.forEach(function (n, i) {
      var item = el("li");
      if (i > 0) {
        var sep = el("span", "sep", "\u203a");
        sep.setAttribute("aria-hidden", "true");
        item.appendChild(sep);
        item.appendChild(document.createTextNode(" "));
      }
      if (i === names.length - 1) {
        var here = el("span", null, SCREENS[n].label);
        here.setAttribute("aria-current", "page");
        item.appendChild(here);
      } else {
        var link = el("button", null, SCREENS[n].label);
        link.type = "button";
        link.addEventListener("click", function () { show(n); });
        item.appendChild(link);
      }
      list.appendChild(item);
    });
  }

  function show(name) {
    Object.keys(SCREENS).forEach(function (n) {
      $("screen-" + n).hidden = n !== name;
    });
    state.screen = name;
    renderCrumbs(name);
    var signedIn = state.profile !== null && name !== "signin" && name !== "closed";
    $("who").hidden = !signedIn;
    $("switch-profile").hidden = !signedIn;
    $("quit").hidden = name === "closed";
    if (name === "chat") {
      $("question").focus();
    } else {
      var heading = $("screen-" + name).querySelector("h1");
      if (heading) { heading.focus(); }
    }
  }

  function goBack() {
    var parent = SCREENS[state.screen].parent;
    if (parent) { show(parent); }
  }

  // --- Sign in -------------------------------------------------------------

  function signedIn(profile) {
    state.profile = profile;
    $("who-name").textContent = profile.name;
    $("greeting").textContent = profile.guest
      ? "Hello, Guest. Choose your grade. Nothing from this visit is saved."
      : "Hello, " + profile.name + ". Choose your grade.";
    clearChat();
    show("home");
  }

  function loadProfiles() {
    return api("GET", "/api/profiles").then(function (data) {
      var list = $("profile-list");
      list.textContent = "";
      data.profiles.forEach(function (profile) {
        var item = el("li");
        var button = el("button", "profile-btn");
        button.type = "button";
        button.appendChild(el("span", null, profile.name));
        if (profile.has_pin) { button.appendChild(el("span", "lock", "PIN")); }
        button.addEventListener("click", function () { chooseProfile(profile); });
        item.appendChild(button);
        list.appendChild(item);
      });
      $("no-profiles").hidden = data.profiles.length > 0;
    }).catch(function () {
      $("no-profiles").hidden = false;
    });
  }

  function chooseProfile(profile) {
    if (!profile.has_pin) {
      api("POST", "/api/signin", { id: profile.id }).then(signedIn).catch(function (e) {
        $("profiles-error").textContent = e.message;
      });
      return;
    }
    state.pendingProfile = profile;
    $("pin-for").textContent = profile.name;
    $("pin-input").value = "";
    $("pin-error").textContent = "";
    $("pin-form").hidden = false;
    $("pin-input").focus();
  }

  function closePinForm() {
    state.pendingProfile = null;
    $("pin-form").hidden = true;
  }

  function showSignIn() {
    state.profile = null;
    closePinForm();
    $("new-error").textContent = "";
    $("profiles-error").textContent = "";
    loadProfiles();
    show("signin");
  }

  // --- Chat ----------------------------------------------------------------

  function selectedMode() {
    var checked = document.querySelector('input[name="mode"]:checked');
    return checked ? checked.value : "auto";
  }

  function clearChat() {
    $("messages").textContent = "";
    addTutorMessage(null, "Type a linear equation to solve, or ask a question about the lesson.");
  }

  // Bring the newest message into view: its top if it is taller than the
  // list, otherwise the bottom (the browser stops at the end of the list).
  function scrollToMessage(item) {
    var list = $("messages");
    var top = Math.max(0, item.offsetTop - 16);
    var still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (list.scrollTo) {
      list.scrollTo({ top: top, behavior: still ? "auto" : "smooth" });
    } else {
      list.scrollTop = top;
    }
  }

  function addStudentMessage(text) {
    var item = el("li", "msg msg-student");
    item.appendChild(el("div", "msg-who", "You"));
    item.appendChild(el("div", "msg-body", text));
    $("messages").appendChild(item);
    scrollToMessage(item);
  }

  // Copy through the clipboard API, else through a hidden selected textarea.
  function copyText(text) {
    function bySelection() {
      var area = el("textarea", "visually-hidden");
      area.value = text;
      document.body.appendChild(area);
      area.select();
      var ok = document.execCommand("copy");
      area.remove();
      if (!ok) { throw new Error("copy failed"); }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).catch(bySelection);
    }
    return Promise.resolve().then(bySelection);
  }

  function copyButton(text) {
    var button = el("button", "copy", "Copy");
    button.type = "button";
    button.setAttribute("aria-label", "Copy this reply");
    button.addEventListener("click", function () {
      copyText(text).then(function () {
        button.textContent = "Copied";
      }).catch(function () {
        button.textContent = "Copy failed";
      }).then(function () {
        window.setTimeout(function () { button.textContent = "Copy"; }, 1500);
      });
    });
    return button;
  }

  // Draw a reply into a tutor message, in place, so the list does not jump.
  function showReply(item, reply, text) {
    var who = item.querySelector(".msg-who");
    var body = item.querySelector(".msg-body");
    item.className = "msg msg-tutor";
    who.textContent = "Tutor";
    if (reply && reply.badge) {
      who.appendChild(el("span", "badge badge-" + reply.kind, reply.badge));
    }
    if (reply && reply.text) { who.appendChild(copyButton(reply.text)); }
    renderReply(body, reply || { kind: "note", text: text });
    scrollToMessage(item);
  }

  function addTutorMessage(reply, text) {
    var item = el("li", "msg msg-tutor");
    item.appendChild(el("div", "msg-who"));
    item.appendChild(el("div", "msg-body rich"));
    $("messages").appendChild(item);
    showReply(item, reply, text);
    return item;
  }

  // Three pulsing dots while a reply is on its way.
  function addThinking() {
    var item = addTutorMessage(null, "");
    item.className = "msg msg-tutor msg-pending";
    var dots = el("span", "thinking");
    dots.appendChild(el("span", "visually-hidden", "Thinking"));
    for (var i = 0; i < 3; i++) {
      dots.appendChild(el("span", "dot")).setAttribute("aria-hidden", "true");
    }
    item.querySelector(".msg-body").appendChild(dots);
    return item;
  }

  function send(question) {
    question = question.trim();
    if (state.busy) { return; }
    if (!question) {
      $("question").focus();
      return;
    }
    state.busy = true;
    $("send").disabled = true;
    addStudentMessage(question);
    $("question").value = "";
    var pending = addThinking();
    askTutor(question, selectedMode()).then(function (reply) {
      showReply(pending, reply);
    }).catch(function (e) {
      showReply(pending, { kind: "error", badge: "Error", text: e.message });
    }).then(function () {
      state.busy = false;
      $("send").disabled = false;
      $("question").focus();
    });
  }

  function loadExamples() {
    api("GET", "/api/config").then(function (config) {
      var holder = $("examples");
      holder.textContent = "";
      config.examples.forEach(function (example) {
        var button = el("button", "example", example);
        button.type = "button";
        button.addEventListener("click", function () { send(example); });
        holder.appendChild(button);
      });
      $("examples-row").hidden = config.examples.length === 0;
    }).catch(function () { /* examples are optional */ });
  }

  // --- Quit ----------------------------------------------------------------

  function quit() {
    stopHeartbeat();
    api("POST", "/api/quit").catch(function () { /* already stopped */ }).then(function () {
      show("closed");
      // Works in an app window; a normal browser tab may ignore it.
      window.close();
    });
  }

  // --- Wiring --------------------------------------------------------------

  function wire() {
    $("guest").addEventListener("click", function () {
      api("POST", "/api/guest").then(signedIn).catch(function (e) {
        $("profiles-error").textContent = e.message;
      });
    });

    $("pin-form").addEventListener("submit", function (event) {
      event.preventDefault();
      var profile = state.pendingProfile;
      if (!profile) { return; }
      api("POST", "/api/signin", { id: profile.id, pin: $("pin-input").value })
        .then(function (p) { closePinForm(); signedIn(p); })
        .catch(function (e) {
          $("pin-error").textContent = e.message;
          $("pin-input").select();
        });
    });
    $("pin-cancel").addEventListener("click", closePinForm);

    $("new-profile-form").addEventListener("submit", function (event) {
      event.preventDefault();
      var pin = $("new-pin").value;
      api("POST", "/api/profiles", { name: $("new-name").value, pin: pin || null })
        .then(function (profile) {
          $("new-name").value = "";
          $("new-pin").value = "";
          $("new-error").textContent = "";
          signedIn(profile);
        })
        .catch(function (e) { $("new-error").textContent = e.message; });
    });

    document.querySelectorAll("[data-go]").forEach(function (button) {
      button.addEventListener("click", function () { show(button.getAttribute("data-go")); });
    });
    document.querySelectorAll("[data-back]").forEach(function (button) {
      button.addEventListener("click", goBack);
    });

    $("composer").addEventListener("submit", function (event) {
      event.preventDefault();
      send($("question").value);
    });

    $("switch-profile").addEventListener("click", showSignIn);
    $("quit").addEventListener("click", quit);
  }

  // Under node (tests only) hand out the drawing functions instead of
  // starting the screens.
  if (typeof module === "object" && module.exports) {
    module.exports = { renderMarkdown: renderMarkdown, renderReply: renderReply };
    return;
  }

  document.addEventListener("DOMContentLoaded", function () {
    wire();
    startHeartbeat();
    loadExamples();
    showSignIn();
  });
})();
