"use strict";
const $ = (id) => document.getElementById(id);
const icons = {
  upload: "M4 14v5h16v-5M12 15V4m-5 5 5-5 5 5",
  download: "M4 15v5h16v-5M12 3v12m-5-5 5 5 5-5",
  file: "M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h5",
  layers: "M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5",
  refresh: "M20 9a8 8 0 1 0 0 6M20 4v5h-5",
  flag: "M5 21V4c6-4 8 4 15 0v10c-7 4-9-4-15 0",
  cpu: "M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3",
  undo: "M4 10h10a6 6 0 0 1 6 6v2M9 5l-5 5 5 5",
  down: "M7 10l5 5 5-5",
  left: "M15 6l-6 6 6 6",
  right: "M9 6l6 6-6 6",
  plus: "M5 12h14M12 5v14",
  minus: "M5 12h14",
  close: "M6 6l12 12M18 6 6 18",
  check: "M4 12l5 5L20 6",
  angle: "M21 19H3L16 4M12 19a9 9 0 0 0-3-7",
};
for (const icon of document.querySelectorAll("[data-icon]")) {
  icon.innerHTML =
    '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="' +
    icons[icon.dataset.icon] +
    '"/></svg>';
}

const names = {
  stock: "stock-count.png",
  rotation: "shift-schedule.png",
  dispatch: "dispatch-record.png",
  report: "workshop-notes.png",
};
let source,
  scan,
  pages,
  sheets = [],
  active,
  sheet,
  edits = [],
  zoom = 1,
  original = false;
const items = () => sheets.flatMap((s) => s.items);
const flagged = (c) =>
  !c.reviewed && (!c.text.trim() || c.confidence === null || c.confidence < 90);
const changed = (c) => c.text !== c.raw || c.reviewed;
const column = (n) =>
  (n >= 26 ? column(Math.floor(n / 26) - 1) : "") +
  String.fromCharCode(65 + (n % 26));
function address(c) {
  if (c.row === undefined) return "Region " + (sheet.items.indexOf(c) + 1);
  const start = "Cell " + column(c.col) + (c.row + 1);
  return c.rowspan * c.colspan === 1
    ? start
    : start + ":" + column(c.col + c.colspan - 1) + (c.row + c.rowspan);
}

// Map each grid coordinate to its logical owner. Navigation can enter a
// merged cell through any of its edges, but CSV writes its value only once.
function slots(s) {
  const matrix = Array.from({ length: s.rows }, () => Array(s.cols));
  s.items.forEach((c, i) => {
    const row = c.row ?? i,
      col = c.col ?? 0;
    for (let r = row; r < row + (c.rowspan ?? 1); r++)
      for (let j = col; j < col + (c.colspan ?? 1); j++) matrix[r][j] = c;
  });
  return matrix;
}

function notice(msg) {
  $("notice").textContent = msg;
  $("notice").hidden = !msg;
}
function closeMenus() {
  for (const pop of document.querySelectorAll(".popover")) {
    pop.hidden = true;
    pop.previousElementSibling.setAttribute("aria-expanded", "false");
  }
}
document.addEventListener("click", (e) => {
  const target = e.target.closest(".menu > button");
  const open = target?.nextElementSibling.hidden;
  closeMenus();
  if (open) {
    target.nextElementSibling.hidden = false;
    target.setAttribute("aria-expanded", "true");
  }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeMenus();
});
async function replaceAllowed() {
  if (!items().some(changed)) return true;
  const d = $("discard");
  d.returnValue = "cancel";
  d.showModal();
  return new Promise(
    (resolve) => (d.onclose = () => resolve(d.returnValue === "yes")),
  );
}
window.addEventListener("beforeunload", (e) => {
  if (items().some(changed)) {
    e.preventDefault();
    e.returnValue = "";
  }
});
async function checked(response) {
  if (response.ok) return response;
  throw Error(
    (await response.json().catch(() => ({}))).error ||
      "Unable to process image.",
  );
}
async function picture(url) {
  const image = new Image();
  image.src = url;
  await image.decode();
  return image;
}
async function load(next) {
  if (!(await replaceAllowed())) return;
  $("busy").hidden = false;
  document.querySelector("main").inert = document.querySelector(
    "header",
  ).inert = true;
  notice("");
  let url;
  try {
    const blob =
      next.blob ||
      (await (
        await checked(await fetch("/samples/" + next.key + ".png"))
      ).blob());
    const options = new URLSearchParams({
      ocr: +$("ocr").checked,
      deskew: +$("deskew").checked,
    });
    const reply = await checked(
      await fetch("/analyze?" + options, { method: "POST", body: blob }),
    );
    const result = await reply.json();
    url = URL.createObjectURL(blob);
    const images = await Promise.all([picture(result.image), picture(url)]);
    if (pages) URL.revokeObjectURL(pages[1].src);
    pages = images;
    url = null;
    source = { ...next, blob };
    delete result.image;
    scan = result;
    sheets = scan.tables.map((t, i) => ({
      label: "Table " + (i + 1),
      items: t.cells,
      cols: t.cols,
      rows: t.rows,
    }));
    if (scan.regions.length)
      sheets.push({
        label: "Text regions",
        items: scan.regions,
        cols: 1,
        rows: scan.regions.length,
      });
    for (const c of items()) Object.assign(c, { raw: c.text, reviewed: false });
    edits = [];
    sheet = active = null;
    $("filename").textContent = source.name;
    $("engine").textContent =
      {
        off: "OCR off",
        unavailable: "OCR unavailable",
        "no-regions": "No regions",
      }[scan.ocr] || "Tesseract · EN";
    $("engine").classList.toggle("off", scan.ocr !== "tesseract-eng");
    $("correction").textContent = $("deskew").checked
      ? scan.correction.toFixed(2) + "° correction"
      : "Deskew off";
    $("sheet").replaceChildren(...sheets.map((s, i) => new Option(s.label, i)));
    $("review").hidden = $("export").disabled = !sheets.length;
    $("empty").hidden = !!sheets.length;
    $("rerun").disabled = false;
    $("changes").textContent = "";
    notice(scan.warning);
    showView(false);
    if (sheets.length) choose(sheets[0]);
  } catch (err) {
    notice(
      err.message || "Scan failed. Check that the local server is running.",
    );
    if (url) URL.revokeObjectURL(url);
  } finally {
    $("busy").hidden = true;
    document.querySelector("main").inert = document.querySelector(
      "header",
    ).inert = false;
  }
}
for (const b of document.querySelectorAll("[data-key]")) {
  b.onclick = () => load({ key: b.dataset.key, name: names[b.dataset.key] });
}
$("rerun").onclick = () => load(source);
$("open").onclick = () => $("picker").showModal();
document.querySelector(".close").onclick = () => $("picker").close();
function upload(file) {
  if (!file) return;
  $("picker").close();
  $("file").value = "";
  if (file.size > 8388608) return notice("Choose an image of 8 MiB or less.");
  load({ name: file.name, blob: file });
}
$("file").onchange = (e) => upload(e.target.files[0]);
$("drop").ondragover = (e) => e.preventDefault();
$("drop").ondrop = (e) => {
  e.preventDefault();
  upload(e.dataTransfer.files[0]);
};

function resize(factor = zoom) {
  if (!pages) return;
  const stage = $("stage"),
    img = pages[+original];
  const pad = parseFloat(getComputedStyle(stage).padding) * 2;
  const fit = Math.min(
    (stage.clientWidth - pad) / img.width,
    (stage.clientHeight - pad) / img.height,
  );
  zoom = Math.max(1, Math.min(5, factor));
  $("paper").style.width = Math.floor(fit * zoom * img.width) + "px";
  $("paper").style.height = Math.floor(fit * zoom * img.height) + "px";
  $("fit").textContent = zoom === 1 ? "Fit" : Math.round(zoom * 100) + "%";
  $("out").disabled = zoom === 1;
  $("in").disabled = zoom === 5;
}
new ResizeObserver(() => resize()).observe($("stage"));
function showView(raw) {
  if (!pages) return;
  original = raw;
  const img = pages[+raw];
  $("page").src = img.src;
  $("dimensions").textContent = img.width + " × " + img.height + " px";
  $("original").classList.toggle("active", raw);
  $("aligned").classList.toggle("active", !raw);
  $("overlay").disabled = raw;
  $("marks").style.display =
    raw || $("overlay").ariaPressed === "false" ? "none" : "";
  resize(1);
  renderMarks();
}
$("aligned").onclick = () => showView(false);
$("original").onclick = () => showView(true);
$("overlay").onclick = () => {
  const show = $("overlay").ariaPressed !== "true";
  $("overlay").ariaPressed = String(show);
  $("marks").style.display = show ? "" : "none";
};
$("in").onclick = () => {
  resize(zoom + 0.5);
  reveal();
};
$("out").onclick = () => {
  resize(zoom - 0.5);
  reveal();
};
$("fit").onclick = () => resize(1);
function renderMarks() {
  const svg = $("marks");
  svg.setAttribute("viewBox", "0 0 " + scan.width + " " + scan.height);
  svg.replaceChildren();
  for (const s of sheets)
    for (const c of s.items) {
      const rect = document.createElementNS(svg.namespaceURI, "rect");
      ["x", "y", "width", "height"].forEach((k, i) =>
        rect.setAttribute(k, c.box[i]),
      );
      rect.classList.toggle("text", c.row === undefined);
      rect.classList.toggle("flag", flagged(c));
      rect.classList.toggle("selected", active === c);
      rect.onclick = () => choose(s, c);
      svg.append(rect);
    }
}
function reveal() {
  if (zoom > 1 && active && !original) {
    const [x, y, w, h] = active.box,
      stage = $("stage"),
      paper = $("paper");
    const pad = parseFloat(getComputedStyle(stage).padding);
    stage.scrollTo(
      ((x + w / 2) * paper.clientWidth) / scan.width +
        pad -
        stage.clientWidth / 2,
      ((y + h / 2) * paper.clientHeight) / scan.height +
        pad -
        stage.clientHeight / 2,
    );
  }
}
function choose(s, c = s.items.find(flagged) || s.items[0]) {
  if (s !== sheet) {
    sheet = s;
    $("sheet").value = sheets.indexOf(s);
    $("count").textContent =
      s.items.length + (s.items[0].row === undefined ? " regions" : " cells");
    const table = document.querySelector("table");
    table.replaceChildren();
    const head = table.createTHead().insertRow();
    for (let j = -1; j < s.cols; j++) {
      const th = document.createElement("th");
      th.textContent =
        j < 0
          ? ""
          : s.items[0].row === undefined
            ? "Recognized text"
            : column(j);
      head.append(th);
    }
    const body = table.createTBody();
    const matrix = slots(s);
    const rows = matrix.map((_, i) => {
      const row = body.insertRow(),
        th = document.createElement("th");
      th.textContent = i + 1;
      row.append(th);
      return row;
    });
    s.items.forEach((item, i) => {
      const row = item.row ?? i,
        col = item.col ?? 0;
      const td = rows[row].insertCell(),
        btn = document.createElement("button");
      td.rowSpan = item.rowspan ?? 1;
      td.colSpan = item.colspan ?? 1;
      td.style.setProperty("--rows", td.rowSpan);
      btn.onclick = () => choose(s, item);
      btn.ondblclick = () => $("edit").select();
      btn.onkeydown = (event) => {
        const next = {
          ArrowLeft: matrix[row][col - 1],
          ArrowRight: matrix[row][col + td.colSpan],
          ArrowUp: matrix[row - 1]?.[col],
          ArrowDown: matrix[row + td.rowSpan]?.[col],
        }[event.key];
        if (event.key === "Enter") {
          event.preventDefault();
          choose(s, item);
          $("edit").select();
        }
        if (next) {
          event.preventDefault();
          choose(s, next);
          document.querySelector("td .selected").focus();
        }
      };
      td.append(btn);
    });
  }
  active = c;
  $("edit").value = c.text;
  $("address").textContent = address(c);
  const [x, y, w, h] = c.box,
    crop = $("crop");
  crop.width = w;
  crop.height = h;
  crop.getContext("2d").drawImage(pages[0], x, y, w, h, 0, 0, w, h);
  refresh();
  // Scroll only the sheet so initial selection never moves the whole page on phones.
  const grid = $("grid"),
    viewport = grid.getBoundingClientRect();
  const pos = document.querySelector("td .selected").getBoundingClientRect();
  const top = viewport.top + document.querySelector("thead").offsetHeight + 1;
  if (pos.top < top) grid.scrollTop -= top - pos.top;
  if (pos.bottom > viewport.bottom)
    grid.scrollTop += pos.bottom - viewport.bottom + 1;
  if (pos.left < viewport.left) grid.scrollLeft -= viewport.left - pos.left + 1;
  if (pos.right > viewport.right)
    grid.scrollLeft += pos.right - viewport.right + 1;
  reveal();
}
function refresh() {
  document.querySelectorAll("td button").forEach((btn, i) => {
    const c = sheet.items[i];
    btn.textContent = c.text || "—";
    btn.classList.toggle("selected", c === active);
    btn.classList.toggle("flag", flagged(c));
    btn.classList.toggle("done", c.reviewed);
    btn.title = address(c) + " · " + (c.confidence ?? "No score");
  });
  const count = sheet.items.filter(flagged).length;
  $("flagged").disabled = !count;
  $("flagged").querySelector("span").textContent = count
    ? count + " to review"
    : "No flags";
  $("confidence").textContent = active.reviewed
    ? "Reviewed"
    : active.confidence === null
      ? "No score"
      : active.confidence + " / 100";
  $("confidence").classList.toggle("good", !flagged(active));
  $("undo").disabled = !edits.length;
  $("changes").textContent =
    items().filter(changed).length + " edited or reviewed · In this tab";
  $("hint").textContent =
    active.text !== active.raw
      ? "Original OCR value · " + (active.raw || "(blank)")
      : "Edits apply immediately. Press Enter to confirm and advance.";
  renderMarks();
}
function advance(step, onlyFlags = false) {
  const all = sheet.items,
    start = all.indexOf(active);
  for (let k = 1; k <= all.length; k++) {
    const c = all[(start + step * k + all.length) % all.length];
    if (!onlyFlags || flagged(c)) return choose(sheet, c);
  }
}
$("sheet").onchange = (e) => choose(sheets[e.target.value]);
$("prev").onclick = () => advance(-1);
$("next").onclick = () => advance(1);
$("flagged").onclick = () => {
  advance(1, true);
  $("edit").select();
};
function saveEdit(reviewed) {
  if (edits.length >= 500) edits.shift();
  edits.push({ sheet, active, text: active.text, reviewed: active.reviewed });
  active.text = $("edit").value;
  active.reviewed = reviewed;
  refresh();
}
$("edit").oninput = () => saveEdit(false);
$("confirm").onsubmit = (e) => {
  e.preventDefault();
  const wasFlagged = flagged(active);
  saveEdit(true);
  advance(1, wasFlagged && sheet.items.some(flagged));
  $("edit").select();
};
$("undo").onclick = () => {
  const entry = edits.pop();
  Object.assign(entry.active, { text: entry.text, reviewed: entry.reviewed });
  choose(entry.sheet, entry.active);
};
function download(blob, ext) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = source.name.replace(/\.[^.]+$/, "") + "-" + ext;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}
$("json").onclick = () =>
  download(
    new Blob([JSON.stringify(scan, null, 2)], { type: "application/json" }),
    "data.json",
  );
$("csv").onclick = () => {
  const rows = [];
  // Neutralize spreadsheet formula prefixes. JSON retains exact values.
  slots(sheet).forEach((row, r) => {
    rows.push(
      row
        .map((c, j) => {
          if (c.row !== undefined && (c.row !== r || c.col !== j)) return '""';
          const safe = /^[\s\u0000-\u001f]*[=+@-]|^[\t\r\n]/u.test(c.text)
            ? "'" + c.text
            : c.text;
          return '"' + safe.replaceAll('"', '""') + '"';
        })
        .join(","),
    );
  });
  download(
    new Blob([rows.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" }),
    sheet.label.replace(" ", "-") + ".csv",
  );
};
$("png").onclick = () => {
  const canvas = document.createElement("canvas");
  canvas.width = scan.width;
  canvas.height = scan.height;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(pages[0], 0, 0);
  ctx.lineWidth = Math.max(2, scan.width / 700);
  for (const c of items()) {
    ctx.setLineDash(c.row === undefined ? [6, 4] : []);
    ctx.strokeStyle = flagged(c) ? "#df9319" : "#148875";
    ctx.fillStyle = ctx.strokeStyle + "1a";
    ctx.fillRect(...c.box);
    ctx.strokeRect(...c.box);
  }
  canvas.toBlob((blob) => download(blob, "overlay.png"));
};
load({ key: "stock", name: names.stock });
