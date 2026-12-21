// The behaviour of the instance tools (P005-C03; design D3, D4, D6 of m5-console-design), loaded by the templates that
// use it. Small named functions, one behaviour each; every page keeps working without them (forms post as before).
// Text from the cluster (log lines, commands) is always added as text, never as HTML.

"use strict";

const MAXIMUM_LOG_LINES_KEPT = 5000;
const MENU_GAP_PIXELS = 4;

// Row menus (AC1): native popovers, placed under their button; scrolling closes them.

function placeMenuUnderItsButton(event) {
  const menu = event.target;
  if (!(menu instanceof HTMLElement) || !menu.classList.contains("menu")) return;
  menu.toggleAttribute("data-open", event.newState === "open");
  if (event.newState !== "open") return;
  const button = document.querySelector(`[popovertarget="${CSS.escape(menu.id)}"]`);
  if (!button) return;
  const buttonBox = button.getBoundingClientRect();
  const fitsBelow = buttonBox.bottom + MENU_GAP_PIXELS + menu.offsetHeight <= window.innerHeight;
  const top = fitsBelow ? buttonBox.bottom + MENU_GAP_PIXELS : buttonBox.top - MENU_GAP_PIXELS - menu.offsetHeight;
  const left = Math.max(MENU_GAP_PIXELS, buttonBox.right - menu.offsetWidth);
  Object.assign(menu.style, { inset: "auto", margin: "0", top: `${Math.max(MENU_GAP_PIXELS, top)}px`, left: `${left}px` });
}

function closeOpenMenus() {
  document.querySelectorAll(".menu[data-open]").forEach((menu) => menu.hidePopover());
}

function startMenus() {
  // `toggle` does not bubble: listened to while capturing, it reaches menus of tables that were refreshed since.
  document.addEventListener("toggle", placeMenuUnderItsButton, true);
  window.addEventListener("scroll", closeOpenMenus, { passive: true });
}

// Refreshed content (AC4, D6): the instances table every 10 s, the processes table every 5 s (P003-C03-AC1), while
// shown and with no menu open, each request waiting for the previous one.

function isWorthRefreshing(container) {
  const isShown = document.visibilityState === "visible" && container.offsetParent !== null;
  return isShown && !container.querySelector(".menu[data-open]");
}

async function replaceContent(container, url) {
  try {
    // A redirect means the session ended (sign-in page): the last content stays rather than a sign-in page.
    const response = await fetch(url, { redirect: "error" });
    container.innerHTML = await response.text();
  } catch {
    // Offline or signed out: keep the last content; the next round tries again.
  }
}

function startRefreshing(container) {
  const url = container.dataset.refreshUrl;
  const intervalMilliseconds = Number(container.dataset.refreshSeconds) * 1000;
  const refreshThenWait = async () => {
    if (isWorthRefreshing(container)) await replaceContent(container, url);
    setTimeout(refreshThenWait, intervalMilliseconds);
  };
  setTimeout(refreshThenWait, intervalMilliseconds);
}

// Terminal-like console (AC2): Enter posts the form; Up and Down move through the commands run in this console.

function createCommandHistory(commands) {
  let position = commands.length;
  let draft = "";
  return {
    previous(currentText) {
      if (position === 0) return null;
      if (position === commands.length) draft = currentText;
      position -= 1;
      return commands[position];
    },
    next() {
      if (position === commands.length) return null;
      position += 1;
      return position === commands.length ? draft : commands[position];
    },
    add(command) {
      commands.push(command);
      position = commands.length;
      draft = "";
    },
  };
}

function recallOnArrowKeys(prompt, history) {
  prompt.addEventListener("keydown", (event) => {
    let recalled = null;
    if (event.key === "ArrowUp") recalled = history.previous(prompt.value);
    if (event.key === "ArrowDown") recalled = history.next();
    if (recalled === null) return;
    event.preventDefault();
    prompt.value = recalled;
    prompt.setSelectionRange(recalled.length, recalled.length);
  });
}

function showRunningWhileSubmitting(form, prompt) {
  form.addEventListener("submit", (event) => {
    // A command sent on the socket is not posted (streamCommands).
    if (event.defaultPrevented) return;
    // Read-only, not disabled: a disabled field would not be posted.
    prompt.readOnly = true;
    form.querySelector("button[type=submit]").textContent = "Running…";
  });
}

// Streamed commands (P003-C01-AC5, design D7 of console-streamed-output): while the page's socket is open, a command
// goes over it and its output is appended as it comes; Stop or Ctrl+C asks the console to stop it. Without the socket
// (closed, or never opened), the form posts as before.

function appendText(element, text, className) {
  if (!className) {
    element.append(text);
    return;
  }
  const span = document.createElement("span");
  span.className = className;
  span.textContent = text;
  element.append(span);
}

function startStreamedEntry(transcript, directory, command) {
  const entry = document.createElement("pre");
  entry.className = "entry";
  entry.dataset.command = command;
  const heading = document.createElement("strong");
  heading.textContent = `${directory}> ${command}`;
  entry.append(heading, "\n");
  transcript.append(entry);
  return entry;
}

function streamCommands(terminal, prompt, history) {
  const form = prompt.form;
  const transcript = terminal.querySelector(".transcript");
  const runButton = form.querySelector("button[type=submit]");
  const stopButton = form.querySelector("button.stop");
  const directoryLabel = form.querySelector("code");
  const elapsed = form.querySelector(".elapsed");
  const socketScheme = location.protocol === "https:" ? "wss:" : "ws:";
  const socket = new WebSocket(`${socketScheme}//${location.host}${terminal.dataset.socketUrl}`);
  let runningEntry = null;
  let elapsedTimer = null;

  const showElapsed = (startedAt) => {
    const seconds = Math.floor((Date.now() - startedAt) / 1000);
    elapsed.textContent = `Running ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
  };
  const showRunning = (isRunning) => {
    prompt.readOnly = isRunning;
    runButton.hidden = isRunning;
    stopButton.hidden = !isRunning;
    elapsed.hidden = !isRunning;
    clearInterval(elapsedTimer);
    if (!isRunning) return;
    const startedAt = Date.now();
    showElapsed(startedAt);
    elapsedTimer = setInterval(() => showElapsed(startedAt), 1000);
  };
  const scrollToEnd = () => { transcript.scrollTop = transcript.scrollHeight; };
  const askToStop = () => {
    if (runningEntry && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ stop: true }));
  };

  form.addEventListener("submit", (event) => {
    if (socket.readyState !== WebSocket.OPEN) return;
    event.preventDefault();
    const command = prompt.value.trim();
    if (!command || runningEntry) return;
    const changeToken = form.querySelector("input[name=change_token]").value;
    socket.send(JSON.stringify({ command, change_token: changeToken }));
    runningEntry = startStreamedEntry(transcript, directoryLabel.textContent.replace(/>$/, ""), command);
    history.add(command);
    prompt.value = "";
    showRunning(true);
    scrollToEnd();
  });
  stopButton.addEventListener("click", askToStop);
  prompt.addEventListener("keydown", (event) => {
    if (event.ctrlKey && event.key === "c" && runningEntry) {
      event.preventDefault();
      askToStop();
    }
  });

  socket.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.reload) location.reload();
    if (!runningEntry) return;
    if ("output" in message) {
      appendText(runningEntry, message.output, message.stream === "stderr" ? "failing" : "");
      scrollToEnd();
    }
    if ("outcome" in message) {
      appendText(runningEntry, `\n${message.outcome}`, "muted");
      directoryLabel.textContent = `${message.directory}>`;
      runningEntry = null;
      showRunning(false);
      scrollToEnd();
      prompt.focus();
    }
  });
  socket.addEventListener("close", (event) => {
    if (runningEntry) {
      appendText(runningEntry, `\nThe connection to the console ended (${event.reason || "closed"}); reload the page.`, "failing");
      runningEntry = null;
    }
    // From here the form posts, as without the script.
    showRunning(false);
  });
}

function startConsole() {
  const prompt = document.querySelector(".terminal input[name=command]");
  if (!prompt) return;
  const terminal = prompt.closest(".terminal");
  const transcript = terminal.querySelector(".transcript");
  transcript.scrollTop = transcript.scrollHeight;
  const commands = Array.from(transcript.querySelectorAll("[data-command]"), (entry) => entry.dataset.command);
  const history = createCommandHistory(commands);
  recallOnArrowKeys(prompt, history);
  if (terminal.dataset.socketUrl && "WebSocket" in window) streamCommands(terminal, prompt, history);
  showRunningWhileSubmitting(prompt.form, prompt);
}

// Log stream (P001-C04-AC1) and its toolbar (AC3): filter by instance, search with highlights, pause, wrap.

const logView = { instance: "", searchPattern: null, isPaused: false, heldLines: [] };

function escapeForPattern(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function showLineText(lineElement) {
  const text = lineElement.dataset.text;
  if (!logView.searchPattern) {
    lineElement.textContent = text;
    return;
  }
  // Splitting on a capturing pattern keeps the matches at the odd positions.
  const parts = text.split(logView.searchPattern);
  const nodes = parts.map((part, index) => {
    if (index % 2 === 0) return document.createTextNode(part);
    const mark = document.createElement("mark");
    mark.textContent = part;
    return mark;
  });
  lineElement.replaceChildren(...nodes);
}

function applyInstanceFilter(lineElement) {
  lineElement.hidden = logView.instance !== "" && lineElement.dataset.instance !== logView.instance;
}

function addInstanceOption(instance) {
  const select = document.getElementById("log-instance");
  const isKnown = Array.from(select.options).some((option) => option.value === instance);
  if (!isKnown) select.append(new Option(instance, instance));
}

function appendLogLine(line) {
  const logLines = document.getElementById("log-lines");
  const isFollowingTheEnd = window.innerHeight + window.scrollY >= document.body.scrollHeight - 8;
  const lineElement = document.createElement("div");
  lineElement.className = "log-line";
  lineElement.dataset.instance = line.instance;
  lineElement.dataset.text = `${line.time} [${line.instance}] ${line.text}`;
  showLineText(lineElement);
  applyInstanceFilter(lineElement);
  logLines.append(lineElement);
  addInstanceOption(line.instance);
  if (logLines.childElementCount > MAXIMUM_LOG_LINES_KEPT) logLines.firstElementChild.remove();
  if (isFollowingTheEnd) window.scrollTo(0, document.body.scrollHeight);
}

function showHeldCount() {
  const held = logView.heldLines.length;
  document.getElementById("log-held").textContent = logView.isPaused ? `Paused: ${held} new line(s) held.` : "";
}

function receiveLogLine(line) {
  if (!logView.isPaused) {
    appendLogLine(line);
    return;
  }
  logView.heldLines.push(line);
  if (logView.heldLines.length > MAXIMUM_LOG_LINES_KEPT) logView.heldLines.shift();
  showHeldCount();
}

function togglePause(button) {
  logView.isPaused = !logView.isPaused;
  button.textContent = logView.isPaused ? "Resume" : "Pause";
  button.setAttribute("aria-pressed", String(logView.isPaused));
  if (!logView.isPaused) logView.heldLines.splice(0).forEach(appendLogLine);
  showHeldCount();
}

function startLogToolbar() {
  const logLines = document.getElementById("log-lines");
  document.getElementById("log-instance").addEventListener("change", (event) => {
    logView.instance = event.target.value;
    logLines.querySelectorAll(".log-line").forEach(applyInstanceFilter);
  });
  document.getElementById("log-search").addEventListener("input", (event) => {
    const searched = event.target.value;
    logView.searchPattern = searched ? new RegExp(`(${escapeForPattern(searched)})`, "i") : null;
    logLines.querySelectorAll(".log-line").forEach(showLineText);
  });
  const pauseButton = document.getElementById("log-pause");
  pauseButton.addEventListener("click", () => togglePause(pauseButton));
  document.getElementById("log-wrap").addEventListener("change", (event) => {
    logLines.classList.toggle("no-wrap", !event.target.checked);
  });
}

function showInstanceCount(count) {
  document.getElementById("log-status").textContent =
    count === 0
      ? "No instance is running (an app scaled to zero has none); its logs appear here as soon as one starts."
      : `Streaming the logs of ${count} instance(s).`;
}

function startLogStream() {
  // One JSON message per line, tagged with its instance; or the count of instances followed.
  const logStatus = document.getElementById("log-status");
  const socketScheme = location.protocol === "https:" ? "wss:" : "ws:";
  const socket = new WebSocket(`${socketScheme}//${location.host}${location.pathname}`);
  socket.onopen = () => {
    logStatus.textContent = "Streaming the logs of every instance.";
  };
  socket.onmessage = (event) => {
    const message = JSON.parse(event.data);
    if ("instances" in message) showInstanceCount(message.instances);
    else receiveLogLine(message);
  };
  socket.onclose = (event) => {
    const reason = event.reason || "The log stream closed.";
    logStatus.textContent = `${reason} Reload the page to stream again.`;
  };
}

function startLogs() {
  if (!document.getElementById("log-lines") || !document.getElementById("log-status")) return;
  startLogToolbar();
  startLogStream();
}

startMenus();
document.querySelectorAll("[data-refresh-url]").forEach(startRefreshing);
startConsole();
startLogs();
