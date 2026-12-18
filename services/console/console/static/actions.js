// Actions and feedback (m5-console-design D4, D7): dialogs before a change is posted, snackbars for its result, and the
// key/value settings editor. Progressive enhancement only: every form posts exactly as without this script, with the
// session's change token, so the server's guard (change token, Origin) is unchanged.

"use strict";

const SNACKBAR_SECONDS = 6;

// A form with data-dialog="<id>" posts only after the button with value "confirm" is pressed in that <dialog>.
function confirmChangesInDialogs() {
  for (const form of document.querySelectorAll("form[data-dialog]")) {
    const dialog = document.getElementById(form.dataset.dialog);
    if (!dialog || typeof dialog.showModal !== "function") continue;
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      dialog.returnValue = "";
      dialog.showModal();
    });
    dialog.addEventListener("close", () => {
      if (dialog.returnValue === "confirm") form.submit();
    });
  }
}

// The server renders the result of a change (the `done` query parameter) as a snackbar; it closes by itself unless it
// is marked to stay (an error), and the parameter leaves the address so that a reload does not show it again.
function showSnackbars() {
  for (const snackbar of document.querySelectorAll(".snackbar")) {
    const dismissButton = snackbar.querySelector("[data-dismiss]");
    if (dismissButton) {
      dismissButton.hidden = false;
      dismissButton.addEventListener("click", () => snackbar.remove());
    }
    if (!snackbar.hasAttribute("data-stays")) {
      setTimeout(() => snackbar.remove(), SNACKBAR_SECONDS * 1000);
    }
  }
  forgetDoneParameter();
}

function forgetDoneParameter() {
  const address = new URL(window.location.href);
  if (!address.searchParams.has("done")) return;
  address.searchParams.delete("done");
  history.replaceState(null, "", address);
}

// The editor's rows have no name: they are not posted. Each change rewrites the form's textarea as one NAME=value per
// line, the format the server reads (ADR-0006); without this script the textarea is edited directly.
function editSettingsAsRows() {
  for (const editor of document.querySelectorAll("[data-settings-editor]")) {
    const textarea = editor.closest("form").querySelector("textarea[name=settings]");
    const rows = editor.querySelector("tbody");
    editor.hidden = false;
    textarea.hidden = true;
    editor.addEventListener("input", () => writeSettingsText(rows, textarea));
    editor.addEventListener("click", (event) => removeSettingRow(event, rows, textarea));
    editor.querySelector("[data-add-setting]").addEventListener("click", () => addSettingRow(editor, rows));
  }
}

function addSettingRow(editor, rows) {
  const newRow = editor.querySelector("template").content.firstElementChild.cloneNode(true);
  rows.append(newRow);
  newRow.querySelector("input").focus();
}

function removeSettingRow(event, rows, textarea) {
  const removeButton = event.target.closest("[data-remove-setting]");
  if (!removeButton) return;
  removeButton.closest("tr").remove();
  writeSettingsText(rows, textarea);
}

function writeSettingsText(rows, textarea) {
  const lines = [];
  for (const row of rows.querySelectorAll("tr")) {
    const name = row.querySelector("[data-setting-name]").value.trim();
    const value = row.querySelector("[data-setting-value]").value;
    if (name || value) lines.push(`${name}=${value}`);
  }
  textarea.value = lines.join("\n");
}

document.addEventListener("DOMContentLoaded", () => {
  confirmChangesInDialogs();
  showSnackbars();
  editSettingsAsRows();
});
