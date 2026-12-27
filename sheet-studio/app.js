"use strict";

const byId = id => document.getElementById(id);
const localKey = document.querySelector('meta[name="local-token"]').content;
const query = new URLSearchParams(location.search);
const compactMode = query.get("compact") === "1";
const dialogMode = compactMode && query.get("dialog") === "1";
const frameDialog = dialogMode && query.get("view") === "frames";
const dialogContent = frameDialog ? (query.get("tab") === "stamp" ? "stamp" : "frame") : null;
const nativeHost = query.get("host") === "1" ? window.chrome?.webview : null;
const sheetTools = {
  CSTSHEETNEW: "frames", CSTSHEETFRAME: "frames", CSTSHEETFORMAT: "frames", CSTSHEETSTAMP: "stamp",
  CADSTUDIOBOOK: "book", CSTSHEETNUMBER: "book", CSTSHEETBOOK: "release",
};
const formatGroup = "Оформление";
const compactGroupOrder = [formatGroup, "Вентиляция", "Водоснабжение и канализация", "Отопление", "Аннотации", "Редактирование", "Утилиты", "Сведения и расчёты",
  "Изделия", "Листы и PDF", "СПДС"];
const compactShortcuts = [
  {command: "CSTSHEETFRAME", label: "Форматки", keywords: "рамки формат листа"},
  {command: "CSTSHEETSTAMP", label: "Штампы", keywords: "поля штампа основная надпись"},
  {command: "CADSTUDIOBOOK", label: "Ведомость листов", keywords: "общие данные"},
  {command: "CSTSHEETNUMBER", label: "Нумератор листов", keywords: "нумерация листов"},
  {command: "CSTSHEETBOOK", label: "Выпуск комплекта", keywords: "PDF Excel XLSX проверка печать ведомость публикация"},
].map(item => ({...item, group: formatGroup}));
const peopleFields = {role: ["Должность", 30], name: ["Фамилия", 40], signature: ["Подпись", 16], date: ["Дата", 20]};
const revisionLabels = ["Изм.", "Кол. уч.", "Лист", "№ док.", "Подп.", "Дата"];
const revisionLimit = 24;
const manualSizeFields = ["custom_width", "custom_height"];
const sizeError = "Укажи ширину и высоту от 26 до 5000 мм с шагом 0,1 мм.";
const outgoing = ["place-new", "place-current", "fill-selected", "place-configured"];
let state;
let draft;
let cad;
let lastCadDocument;
let cadFailure = "";
let zoomed = false;
let saveTimer;
let queue = Promise.resolve();
let edits = 0;
let saved = 0;
let busy = false;
let readingStamp = false;
let cadCancelAvailable = false;
let canceling = false;
let placementRetry;
let book;
let bookSession;
let configuredPreview = false;
let commandCatalog;
let operation;
let selectionOwner;
let selectionHandles = [];
let measureTimer;
let cadRequest;
let cadCheckedAt = 0;
let cadFocusTimer;
let previewFrame;
let nativeFramePlacement = false;
let nativeFramePaperRepair = false;
let nativeFramePdfSetup = false;
let nativeFrameNumbering = false;
let frameRequestId = 0;
let frameRequest;
let framePlacementVersion = 0;
let framePdfRetry;
const visualTools = {
  CSTMULTIROTATE: {label: "Мультиповорот", fields: [
    ["angle", "Угол, °", "number", 90], ["copy", "Повернуть копии", "checkbox", false],
  ]},
  CSTMULTISCALE: {label: "Мультимасштаб", fields: [
    ["factor", "Коэффициент", "positive", 2], ["copy", "Масштабировать копии", "checkbox", false],
  ]},
  CSTMULTIMIRROR: {label: "Мультизеркало", fields: [
    ["axis", "Ось отражения", "select", [["vertical", "Вертикальная"], ["horizontal", "Горизонтальная"]]],
    ["copy", "Создать отражённые копии", "checkbox", true],
  ]},
  CSTMULTIOFFSET: {label: "Мультисмещение", fields: [
    ["distances", "Смещения через пробел", "text", "10 10 -5"],
  ]},
  CSTSETZ: {label: "Задать высоту", fields: [
    ["elevation", "Отметка Z", "number", 0], ["anchor", "Точка объекта", "select",
      [["min", "Нижняя"], ["center", "Середина"], ["max", "Верхняя"]]],
  ]},
  CADSTUDIOLENGTH: {label: "Сумма длин", measure: true, fields: [
    ["factor", "Множитель", "positive", 1], ["divisor", "Делитель масштаба", "positive", 1],
  ]},
  CSTTOTALAREA: {label: "Сумма площадей", measure: true, fields: [
    ["factor", "Множитель", "positive", 1], ["divisor", "Делитель масштаба", "positive", 1],
    ["closed", "Только замкнутые объекты", "checkbox", true],
  ]},
};

async function api(path, body, signal) {
  const headers = {"X-Local-Token": localKey};
  if(body!==undefined && window.studioNano?.ticket)headers["X-Cad-Selection"]=window.studioNano.ticket;
  const options = {headers, signal};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    options.method = "POST";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  const result = await response.json();
  if (!response.ok) throw Object.assign(new Error(result.error || "Действие не завершилось."), {code: result.code});
  return result;
}

function message(text, error = false) {
  const element = byId("message");
  element.classList.toggle("error", error);
  element.textContent = text;
  element.hidden = !text;
}

const positionSets = [
  ["Проектный отдел", ["Разраб.", "Проверил", "Нач. отд.", "", "Н. контр.", "ГИП"]],
  ["Руководители", ["ГИП", "Нач. отд.", "Проверил"]],
  ["ОВ и ВК", ["Исполнил", "Проверил", "Вед. инж.", "Нач. отд.", "Н. контр.", "ГИП"]],
  ["Курсовой проект", ["Выполнил", "Проверил"]],
  ["Дипломный проект", ["Студент", "Руковод.", "Консульт.", "Н. контр.", "Зав. каф."]],
  ["Архитектура", ["Архитектор", "Проверил", "ГАП", "Н. контр.", "ГИП"]],
  ["Согласование", ["Составил", "Проверил", "Согласовал", "Утвердил"]],
  ["Пустые строки", []],
];
const signatureStorage = "cadstudio.signatureSets.v1";
let savedSignatures = [];
let undoPeople;
let peopleEdited = false;

function signatureRows() {
  return state.forms.people[draft.form];
}

function signatureNotice(text) {
  byId("signature-feedback").textContent = text;
  byId("signature-feedback").hidden = !text;
}

function emptyPerson(role = "") {
  return {role, name: "", signature: "", date: ""};
}

function signatureSets() {
  const count = signatureRows().length;
  const sets = positionSets.map(([title, roles]) => {
    const visible = roles.map(s=>drawingTerm(s));
    if (count === 5 && visible.length === 6) visible.splice(visible.includes("") ? visible.indexOf("") : 2, 1);
    return {title, rows: Array.from({length: count}, (_, i) => emptyPerson(visible[i]))};
  });
  return sets.concat(savedSignatures.filter(item => item.rows.length === count));
}

function showSignatureSet() {
  const set = signatureSets()[byId("signature-set").selectedIndex];
  if (!set) return;
  const names = set.rows.map(row => row.role || (row.name ? row.name : "")).filter(Boolean);
  const details = set.full ? "Включая фамилии, подписи и даты." : "Сохранятся данные совпадающих должностей.";
  byId("signature-summary").textContent = names.length ? names.join(" · ") + ". " + details
    : "Очистятся все видимые строки подписей. Действие можно отменить.";
}

function loadSignatureSets() {
  try {
    const sets = JSON.parse(localStorage.getItem(signatureStorage) || "[]");
    if (!Array.isArray(sets)) return;
    savedSignatures = sets.filter(item => typeof item?.title === "string" && item.title.length <= 40
      && Array.isArray(item.rows) && [5, 6].includes(item.rows.length)
      && item.rows.every(row => Object.entries(peopleFields).every(([key, [, limit]]) =>
        typeof row?.[key] === "string" && row[key].length <= limit && !/[\x00-\x1f\x7f]/.test(row[key]))));
  } catch {
    signatureNotice("Сохранённые наборы недоступны. Можно менять строки вручную.");
  }
}

function refreshSignatureSets(preferred = "") {
  const select = byId("signature-set");
  const sets = signatureSets();
  select.replaceChildren(...sets.map(({title}, i) =>
    new Option((i >= positionSets.length ? "Мои · " : "") + title, title)));
  for (const opt of Array.from(select.options).slice(positionSets.length)) opt.dataset.personal = "";
  const match = sets.find(item => item.rows.every((row, i) => row.role === draft.people[signatureRows()[i]].role));
  select.value = preferred || match?.title || sets[0].title;
  showSignatureSet();
}

function updateInheritance() {
  if (dialogContent !== "frame" || !state.nextSheetFromPrevious) return;
  const enabled = byId("frame-inherit-previous").checked;
  const hasPeople = signatureRows().length > 0;
  byId("inherit-signatures-option").hidden = !(enabled && hasPeople && state.chooseInheritedPeople);
  const usePrevious = !state.chooseInheritedPeople || byId("inherit-signatures").checked;
  const note = byId("frame-inherit-hint");
  if (!enabled) {
    note.textContent = peopleEdited && !state.chooseInheritedPeople && hasPeople
      ? "Перенос выключен для этой вставки, чтобы сохранить правки подписей. Проверь номер нового листа."
      : "Для нового листа можно перенести данные и увеличить номер на один.";
  } else {
    const fields = state.forms.fields[draft.form];
    const values = [fields.includes("object") && "объект", fields.includes("stage") && "стадия",
      hasPeople && usePrevious && "подписи"].filter(Boolean);
    note.textContent = (values.length ? "С предыдущего листа берутся " + values.join(", ") + ". " : "")
      + "Номер увеличивается на один." + (hasPeople && !usePrevious ? " Подписи из редактора." : "");
  }
}

function peopleChanged() {
  peopleEdited = true;
  if (dialogContent === "frame" && state.nextSheetFromPrevious) {
    if (state.chooseInheritedPeople) byId("inherit-signatures").checked = false;
    else if (byId("frame-inherit-previous").checked) {
      byId("frame-inherit-previous").checked = false;
      message("Автоперенос отключён в этом окне, чтобы сохранить твои подписи. Проверь номер нового листа.");
    }
    updateInheritance();
  }
  changed();
}

function replacePeople(rows, note, remember = true) {
  const indices = signatureRows();
  undoPeople = remember ? indices.map(index => draft.people[index]) : undefined;
  indices.forEach((index, i) => { draft.people[index] = rows[i]; });
  byId("undo-signatures").disabled = !undoPeople;
  fillRows();
  peopleChanged();
  signatureNotice(note);
}

function setupSignatures() {
  loadSignatureSets();
  const sets = byId("signature-set");
  sets.addEventListener("change", showSignatureSet);
  byId("apply-signatures").addEventListener("click", () => {
    const set = signatureSets()[sets.selectedIndex];
    if (!set) return;
    const previous = signatureRows().map(index => draft.people[index]);
    const key = role => role.toLowerCase().replace(/[.\s]/g, "").replace(/^разработал$/, "разраб");
    const rows = set.rows.map(row => {
      if (set.full || !row.role) return {...row};
      const found = previous.findIndex(person => key(person.role) === key(row.role));
      return found < 0 ? emptyPerson(row.role) : {...previous.splice(found, 1)[0], role: row.role};
    });
    replacePeople(rows, "Применён набор «" + set.title + "». Проверь строки перед вставкой.");
  });
  byId("undo-signatures").addEventListener("click", () => {
    if (undoPeople) replacePeople(undoPeople, "Предыдущие строки восстановлены.", false);
  });
  byId("save-signatures").addEventListener("click", () => {
    const input = byId("signature-name");
    const title = input.value.trim();
    loadSignatureSets();
    if (!title || signatureSets().some(set => set.title.toLowerCase() === title.toLowerCase())) {
      signatureNotice(title ? "Такое имя уже есть. Укажи другое название." : "Укажи название набора.");
      input.focus();
      return;
    }
    const full = byId("save-signers").checked;
    const rows = signatureRows().map(i => full ? {...draft.people[i]} : emptyPerson(draft.people[i].role));
    const updated = [...savedSignatures, {title, full, rows}];
    try {
      localStorage.setItem(signatureStorage, JSON.stringify(updated));
    } catch {
      signatureNotice("Не удалось сохранить набор. Проверь доступ к локальному хранилищу.");
      return;
    }
    savedSignatures = updated;
    refreshSignatureSets(title);
    byId("signature-library").open = false;
    input.value = "";
    byId("save-signers").checked = false;
    signatureNotice("Набор «" + title + "» сохранён для форм с " + rows.length + " строками.");
    sets.focus();
  });
}

function personTools(box, index) {
  const indices = signatureRows();
  const row = draft.people[indices[index]];
  const input = box.querySelector("input");
  const choices = new Set([...[...positionSets.flatMap(([, roles]) => roles), "Разработал", "Гл. констр.",
    "Рецензент", "Руководитель", "Куратор"].map(s=>drawingTerm(s)), ...savedSignatures.flatMap(set => set.rows.map(item => item.role)),
    ...draft.people.map(item => item.role)]);
  const picker = document.createElement("select");
  picker.title = "Выбрать должность";
  picker.setAttribute("aria-label", "Выбрать должность в строке " + (index + 1));
  picker.replaceChildren(new Option("Выбрать должность", ""), new Option("Без должности", " "),
    ...Array.from(choices).filter(Boolean).map(text => new Option(text, text)));
  picker.options[0].disabled = true;
  picker.addEventListener("change", () => {
    const selected = picker.value.trim();
    const rows = indices.map(i => draft.people[i]);
    rows[index] = {...row, role: selected};
    replacePeople(rows, selected ? "Должность изменена." : "Должность убрана.");
    byId("signature-rows").children[index].querySelector("input").focus();
  });
  const wrap = document.createElement("div");
  wrap.className = "role-input";
  input.parentElement.before(wrap);
  wrap.append(input.parentElement, picker);
  const controls = document.createElement("div");
  controls.className = "person-actions";
  for (const [step, label, icon] of [[-1, "Переместить выше", "↑"], [1, "Переместить ниже", "↓"], [0, "Очистить", "×"]]) {
    const button = document.createElement("button");
    button.type = "button";
    button.title = label;
    button.textContent = icon;
    button.setAttribute("aria-label", label + ", строка " + (index + 1));
    button.disabled = indices[index + step] === undefined;
    button.addEventListener("click", () => {
      const rows = indices.map(i => draft.people[i]);
      if (!step) rows[index] = emptyPerson();
      else [rows[index], rows[index + step]] = [rows[index + step], rows[index]];
      replacePeople(rows, step ? "Строка перемещена." : "Строка очищена.");
      byId("signature-rows").children[index + step].querySelector("input").focus();
    });
    controls.append(button);
  }
  box.append(controls);
}

function fillRows() {
  const people = byId("signature-rows");
  const revisions = byId("revision-fields");
  people.replaceChildren();
  revisions.replaceChildren();
  function group(parent, title, values, fields) {
    const box = document.createElement("fieldset");
    const legend = document.createElement("legend");
    legend.textContent = title;
    box.append(legend);
    for (const [key, [label, limit]] of fields) {
      const wrapper = document.createElement("label");
      wrapper.textContent = label;
      const input = document.createElement("input");
      input.maxLength = limit;
      input.value = values[key];
      input.addEventListener("input", () => {
        values[key] = input.value;
        if (parent === people) {
          undoPeople = undefined;
          byId("undo-signatures").disabled = true;
          signatureNotice("");
          peopleChanged();
        } else changed();
      });
      wrapper.append(input);
      box.append(wrapper);
    }
    parent.append(box);
    return box;
  }
  signatureRows().forEach((i, index) => personTools(
    group(people, `Строка подписи ${index + 1}`, draft.people[i], Object.entries(peopleFields)), index));
  draft.revisions.slice(0, state.forms.revisions[draft.form]).forEach((row, i) => group(revisions, `Строка изменений ${i + 1}`, row,
    revisionLabels.map((label, index) => [index, [label, revisionLimit]])));
}

function formControls() {
  undoPeople = undefined;
  byId("undo-signatures").disabled = true;
  signatureNotice("");
  refreshSignatureSets();
  updateInheritance();
  const keys = state.forms.fields[draft.form];
  for (const [key, [title]] of Object.entries(state.fields)) {
    const label = byId(key).parentElement;
    label.hidden = !keys.includes(key);
    label.firstChild.textContent = state.forms.fieldLabels[draft.form]?.[key] || title;
  }
  const signatures = document.querySelector('[data-page="people-fields"]');
  signatures.hidden = !state.forms.people[draft.form].length;
  if (signatures.hidden && signatures.getAttribute("aria-pressed") === "true") {
    document.querySelector('[data-page="main-fields"]').click();
  }
  fillRows();
}

function changed() {
  edits += 1;
  window.hybridEditor?.changed();
  if (framePdfRetry) {
    framePdfRetry = undefined;
    message("");
    buttons();
  }
  const status = byId("save-state");
  if (window.studioLanguage.original(status) !== "Сохраняем изменения…") status.textContent = "Сохраняем изменения…";
  scheduleDraw();
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => flush().catch(error => message(error.message, true)), 350);
}

function flush() {
  clearTimeout(saveTimer);
  queue = queue.catch(() => {}).then(async () => {
    if (edits === saved) return;
    const pending = edits;
    try {
      const previousForm = state.stamp.form;
      state = await api("/api/save", {...draft, revision: state.revision});
      saved = pending;
      byId("save-state").textContent = saved === edits ? "Сохранено на этом компьютере" : "Сохраняем изменения…";
      if (previousForm !== state.stamp.form) scheduleDraw();
    } catch (error) {
      byId("save-state").textContent = "Есть несохранённые изменения";
      throw error;
    }
  });
  return queue;
}

function sameCad(a, b) {
  return a === b || Boolean(a && b && a.document === b.document && a.target === b.target
    && a.drawing === b.drawing && a.layout === b.layout && a.model === b.model
    && a.width === b.width && a.height === b.height && a.orientation === b.orientation
    && (a.paperValid !== false) === (b.paperValid !== false)
    && Boolean(a.paperNeedsSetup) === Boolean(b.paperNeedsSetup));
}

function hasPaper(info) {
  return Boolean(info && !info.model && info.paperValid !== false
    && Number.isFinite(info.width) && info.width > 0 && Number.isFinite(info.height) && info.height > 0);
}

function needsPaperSetup(info) {
  return Boolean(info && !info.model && (info.paperNeedsSetup || !hasPaper(info)));
}

function frameWithStamp() {
  return dialogContent === "frame" && state?.placementContents?.includes("frame_stamp")
    && byId("frame-with-stamp").checked;
}

function updateCad(info, failure = "") {
  if (info?.document) lastCadDocument = info.document;
  if (sameCad(cad, info) && cadFailure === failure) return;
  if (!sameCad(cad, info)) framePdfRetry = undefined;
  cad = info;
  cadFailure = failure;
  const display = info ? `${info.drawing} / ${info.model ? "Модель" : info.layout}` : "Открой чертёж в AutoCAD";
  const activeLayout = byId("active-layout-name");
  activeLayout.textContent = display;
  activeLayout.title = display;
  const paperSize = byId("active-paper-size");
  const showPaperSize = dialogContent === "frame" && hasPaper(info);
  paperSize.textContent = showPaperSize ? `${info.width} × ${info.height} мм` : "";
  paperSize.hidden = !showPaperSize;
  const connection = byId("cad-state");
  connection.textContent = info ? "AutoCAD подключён" : "AutoCAD недоступен";
  connection.parentElement.title = connection.textContent;
  byId("cad-light").classList.toggle("ready", Boolean(info));
  const note = byId("paper-setup-note");
  let detail = failure;
  if (needsPaperSetup(info)) {
    detail = dialogContent === "frame"
      ? "При вставке рамки настроим печать листа в PDF без полей."
      : "Для этого листа настрой бумагу через «Форматки».";
  } else if (dialogContent === "frame" && /В параметрах листа укажи бумагу/.test(failure)) {
    detail += " Для нового листа переключись в «Модель» и выбери «Создать лист».";
  }
  note.textContent = detail;
  note.hidden = !detail;
  buttons();
  scheduleDraw();
}

function buttons() {
  if(drawingPanel) drawingPanel.inert=busy||canceling||readingStamp||Boolean(window.hybridSheetsBusy?.());
  const unavailable = dialogContent && !state?.placementContents?.includes(dialogContent);
  const usablePaper = hasPaper(cad);
  outgoing.forEach(id => {
    const canChoosePaper = id === "place-configured" && dialogContent === "frame" && cad && !cad.model;
    byId(id).disabled = Boolean(unavailable || busy || readingStamp || canceling || !cad || (id !== "place-new" && !usablePaper && !canChoosePaper));
  });
  for (const button of document.querySelectorAll("[data-cancel-cad]")) {
    button.hidden = !cadCancelAvailable;
    button.disabled = busy || canceling;
  }
  byId("refresh-cad").disabled = busy || canceling;
  byId("read-stamp").disabled = busy || readingStamp || canceling || !usablePaper;
  if (dialogContent === "frame") {
    const withStamp = frameWithStamp();
    byId("open-book").disabled = busy;
    byId("frame-with-stamp").disabled = busy;
    byId("frame-inherit-previous").disabled = busy;
    byId("inherit-signatures").disabled = busy;
    byId("place-current").textContent = withStamp ? "Вставить рамку и штамп" : "Рамка по размеру листа";
    byId("place-configured").textContent = needsPaperSetup(cad) && !usablePaper
      ? "Настроить лист и вставить" : withStamp ? "Рамка и штамп по формату" : "Вставить выбранный формат";
    const primary = cad?.model ? "place-new" : usablePaper ? "place-current" : "place-configured";
    for (const id of ["place-current", "place-configured", "place-new"]) {
      byId(id).classList.toggle("primary", id === primary);
      byId(id).classList.toggle("secondary", id !== primary);
    }
    byId("place-pdf").hidden = !framePdfRetry;
    byId("place-pdf").disabled = busy || canceling;
    byId("frame-numbering-options").hidden = !canNumberFrame();
  }
  window.hybridEditor?.sync();
}

async function getCad({report = false, required = false} = {}) {
  const placementVersion = framePlacementVersion;
  cadRequest ??= api("/api/cad").finally(() => {
    cadRequest = undefined;
    cadCheckedAt = Date.now();
  });
  try {
    const info = await cadRequest;
    if (placementVersion !== framePlacementVersion) return cad;
    updateCad(info);
    if (report) {
      if (info.model) message("Открыта модель. Переключись на лист или создай новый.");
      else if (needsPaperSetup(info)) message("");
      else message("Параметры листа обновлены.");
    }
    return info;
  } catch (error) {
    if (placementVersion !== framePlacementVersion) return cad;
    if (!cad || error.code !== "cad_busy") updateCad(null, error.message);
    if (report) message(error.message, true);
    if (required) throw error;
    return null;
  }
}

function placementOptions(mode) {
  const content = frameWithStamp() ? "frame_stamp" : dialogContent;
  const inheritPrevious = mode === "new" && content === "frame_stamp"
    && state?.nextSheetFromPrevious === true && byId("frame-inherit-previous").checked;
  const numbering = canNumberFrame() ? byId("frame-numbering").value : "";
  const volume = numbering === "manual" ? byId("frame-volume-number").value : "";
  const keepPeople = inheritPrevious && state.chooseInheritedPeople === true && signatureRows().length > 0
    && !byId("inherit-signatures").checked;
  return {content, inheritPrevious, keepPeople, numbering, volume};
}

function retryStillMatches(retry) {
  return sameCad(cad, retry.retryCad) && edits === retry.edits
    && Object.entries(placementOptions(retry.mode)).every(([key, value]) => value === retry.options[key]);
}

function validPlacementSize(mode, content) {
  if ((mode !== "configured" && mode !== "new") || draft.standard !== "manual" || content === "stamp") return true;
  const invalid = manualSizeFields.map(byId).find(input => !input.validity.valid);
  if (!invalid) return true;
  message(sizeError, true);
  invalid.focus();
  return false;
}

async function place(mode, {pageSetup, retryCad, canceledRetry} = {}) {
  if (busy || readingStamp || canceling) return;
  placementRetry = undefined;
  const options = placementOptions(mode);
  const {content, inheritPrevious} = options;
  if (!validPlacementSize(mode, content)) return;
  const placementEdits = edits;
  if (content && !state?.placementContents?.includes(content)) {
    message("Для вставки нужна обновлённая служба «Листы и штампы».", true);
    return;
  }
  const intended = cad;
  if (retryCad && !sameCad(intended, retryCad)) {
    framePdfRetry = undefined;
    buttons();
    message("Текущий лист изменился. Проверь его и повтори вставку.", true);
    return;
  }
  const useNativeFrame = content === "frame" && nativeFramePlacement && (pageSetup ? nativeFramePdfSetup
    : nativeFramePaperRepair || !needsPaperSetup(intended) || (mode === "new" && hasPaper(intended)));
  if (dialogContent === "frame") {
    configuredPreview = mode !== "current";
    scheduleDraw();
  }
  framePdfRetry = undefined;
  busy = true;
  buttons();
  message("Передаём данные в AutoCAD…");
  let canQueueRetry = true;
  try {
    let active = intended;
    if (!useNativeFrame || retryCad) {
      active = await getCad({required: true});
      if (!active || !intended || active.document !== intended.document || active.target !== intended.target) {
        throw new Error("Текущий лист изменился. Проверь его и повтори вставку.");
      }
      if (retryCad && !sameCad(active, retryCad)) {
        throw new Error("Параметры листа изменились. Проверь их и повтори вставку.");
      }
    }
    canQueueRetry = false;
    await flush();
    if (!validPlacementSize(mode, content)) return;
    if (placementEdits !== edits || (canceledRetry && !retryStillMatches(canceledRetry))) {
      throw new Error("Параметры вставки изменились. Проверь их и повтори вставку.");
    }
    canQueueRetry = true;
    let result;
    if (useNativeFrame) {
      result = await placeNativeFrame(mode, active, pageSetup);
    } else {
      const request = {mode, target: active.target || "", document: active.document, revision: state.revision};
      if (content) request.content = content;
      if (pageSetup) request.pageSetup = pageSetup;
      if (inheritPrevious) request.inheritPrevious = true;
      if (options.keepPeople) request.inheritPeople = false;
      result = await api("/api/place", request);
    }
    framePlacementVersion += 1;
    updateCad(result);
    const [width, height] = result.frameSize || [result.width, result.height];
    message(`${result.message}. ${result.layout}, ${width} × ${height} мм.${result.warning ? " " + result.warning : ""}`);
  } catch (error) {
    message(error.message, true);
    if (cadCancelAvailable && !canceledRetry && canQueueRetry && error.code === "cad_busy"
      && mode !== "selected" && intended?.document && (intended.model || intended.target)) {
      placementRetry = {mode, pageSetup, retryCad: intended, options, edits: placementEdits};
      message("AutoCAD занят. Нажми «Снять команду», чтобы повторить вставку.", true);
    }
    if (!pageSetup && dialogContent === "frame" && (mode === "current" || mode === "configured")
      && sameCad(cad, intended) && (nativeFramePdfSetup || state?.placementPdfSetup === true)
      && (error.code === "frame_print_area" || /Поля устройства печати больше|Для обозначения формата мало места/.test(error.message))) {
      framePdfRetry = {mode, retryCad: intended};
    }
    if (useNativeFrame) void getCad();
  } finally {
    busy = false;
    buttons();
  }
}

function cancelStatus(scope, text, error = false) {
  if (scope === "vent-panel") window.ductTools.status(text,error);
  else if (scope === "palette-room") window.roomStatus?.(text, error);
  else if (scope === "operation-dialog") operationResult(text, error);
  else if (scope === "book-dialog") byId("book-message").textContent = text;
  else if (scope === "commands-dialog") byId("command-note").textContent = text;
  else message(text, error);
}

async function cancelCadCommand(button) {
  if (!cadCancelAvailable || canceling || busy) return;
  const scope = button.closest("dialog")?.id;
  const session = scope === "book-dialog" ? bookSession : null;
  const retry = scope ? null : placementRetry;
  const documentId = (session && book?.target) || (scope === "operation-dialog" && selectionOwner)
    || retry?.retryCad?.document || cad?.document || lastCadDocument;
  canceling = true;
  buttons();
  cancelStatus(scope, "Проверяем текущую команду AutoCAD…");
  if (session) clearTimeout(session.retry);
  let result;
  try {
    result = await api("/api/cad/cancel", documentId ? {document: documentId} : {});
    framePlacementVersion += 1;
    if (cadRequest) await cadRequest.catch(() => {});
    if (result.cad) updateCad(result.cad);
    else await getCad();
  } catch (error) {
    cancelStatus(scope, error.message, true);
    return;
  } finally {
    canceling = false;
    buttons();
  }
  const status = result.cancelled ? "Текущая команда AutoCAD отменена." : "В AutoCAD нет активной команды.";
  if (retry && retry === placementRetry) {
    placementRetry = undefined;
    if (retryStillMatches(retry)) {
      return place(retry.mode, {...retry, canceledRetry: retry});
    }
    return cancelStatus(scope, `${status} Лист или параметры вставки изменились. Проверь их и повтори вставку.`);
  }
  if (isBookOpen(session)) {
    await refreshBook(session);
    if (!session.ready) return;
  } else if (scope === "operation-dialog" && byId(scope).open) {
    clearTimeout(measureTimer);
    if (!await captureSelection({measure: false})) return;
  }
  cancelStatus(scope, status);
}

function currentFrameCaption(width, height) {
  const small = Math.min(width, height);
  const large = Math.max(width, height);
  const matches = size => Math.abs(size[0]-small)<.05 && Math.abs(size[1]-large)<.05;
  for (const [format, size] of Object.entries({...state.papers.iso,...state.papers.ansi})) {
    if (matches(size)) return format;
  }
  for (const [format, multiples] of Object.entries(state.papers.extended)) {
    for (const [multiple, size] of Object.entries(multiples)) {
      if (matches(size)) return `${format}×${multiple}`;
    }
  }
  return frameDimensionsCaption(width, height);
}

function frameDimensionsCaption(width, height) {
  return `${Number(width.toPrecision(6))} × ${Number(height.toPrecision(6))}`;
}

function placeNativeFrame(mode, intended, pageSetup) {
  if (!intended || (mode !== "new" && intended.model)) {
    throw new Error("Обнови текущий лист в приложении перед вставкой.");
  }
  const numberingSettings = {};
  if (canNumberFrame()) {
    numberingSettings.numbering = byId("frame-numbering").value;
    if (numberingSettings.numbering === "manual") {
      const input = byId("frame-volume-number");
      if (!input.checkValidity()) {
        input.reportValidity();
        throw new Error("Введи номер листа в томе от 1 до 9999.");
      }
      numberingSettings.volumeNumber = input.valueAsNumber;
    }
  }
  const settings = state.stamp;
  const [width, height] = mode === "current" ? [intended.width, intended.height] : configuredSize(intended, settings);
  const caption = mode === "current" ? currentFrameCaption(width, height)
    : settings.standard === "manual" ? frameDimensionsCaption(width, height)
      : `${settings.format}${settings.multiple > 1 ? `×${settings.multiple}` : ""}`;
  const request = ++frameRequestId;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      frameRequest = undefined;
      reject(new Error("AutoCAD не подтвердил вставку рамки. Проверь текущий лист."));
    }, 15000);
    frameRequest = {request, resolve, reject, timer};
    try {
      nativeHost.postMessage({action: "place-frame", request, mode, document: intended.document,
        target: intended.target || "", gost: settings.standard === "gost", bottomMargin: settings.bottom_margin,
        drawingProfile:settings.drawing_profile, drawingLanguage:settings.drawing_locale,
        width, height, caption, autoOrient: settings.standard !== "manual" && settings.orientation === "auto",
        ...(pageSetup ? {pageSetup} : {}), ...numberingSettings});
    } catch (error) {
      clearTimeout(timer);
      frameRequest = undefined;
      reject(error);
    }
  });
}

function canNumberFrame() {
  return !frameWithStamp() && nativeFrameNumbering && (nativeFramePaperRepair || !needsPaperSetup(cad));
}

function showFrameNumbering() {
  if (nativeFrameNumbering) return;
  nativeFrameNumbering = true;
  const mode = byId("frame-numbering");
  const input = byId("frame-volume-number");
  const storageKey = "cadstudio.frameNumbering";
  try {
    const preference = JSON.parse(localStorage.getItem(storageKey));
    if (["none", "auto", "manual"].includes(preference?.mode)) mode.value = preference.mode;
    if (Number.isInteger(preference?.number) && preference.number >= 1 && preference.number <= 9999) {
      input.value = preference.number;
    }
  } catch {
    // Numbering also works if browser storage is unavailable.
  }
  const update = () => {
    const manual = mode.value === "manual";
    byId("frame-volume-control").hidden = !manual;
    input.disabled = !manual;
    byId("frame-numbering-order").hidden = mode.value !== "auto";
    try {
      localStorage.setItem(storageKey, JSON.stringify({mode: mode.value, number: input.valueAsNumber}));
    } catch {
      // The current selection remains available for this window.
    }
    scheduleDraw();
  };
  mode.addEventListener("change", update);
  input.addEventListener("input", update);
  byId("frame-numbering-options").hidden = !canNumberFrame();
  update();
}

function layoutSize() {
  if (!configuredPreview && hasPaper(cad)) return [cad.width, cad.height];
  return configuredSize();
}

function configuredSize(current = cad, settings = draft) {
  if (settings.standard === "manual") return [settings.custom_width, settings.custom_height];
  const [a, b] = settings.multiple > 1 ? state.papers.extended[settings.format][settings.multiple]
    : state.papers[settings.standard][settings.format];
  const automatic = current?.orientation || (["A4", "A5","ANSI A"].includes(settings.format) ? "portrait" : "landscape");
  return (settings.orientation === "auto" ? automatic : settings.orientation) === "landscape" ? [b, a] : [a, b];
}

function landscapeA4(width, height) {
  return Math.abs(width - 297) <= .05 && Math.abs(height - 210) <= .05;
}

function updateA4Options() {
  if (!draft) return;
  byId("tabular-a4-note").hidden = draft.standard !== "gost" || !landscapeA4(...layoutSize());
}

function paperControls() {
  const modes = state.papers[draft.standard] || state.papers.gost;
  const manual = draft.standard === "manual";
  if (!manual && !Object.hasOwn(modes,draft.format)) draft.format = draft.standard === "ansi" ? "ANSI B" : "A3";
  const format = byId("format");
  format.replaceChildren(...Object.keys(modes).map(value => new Option(value, value)));
  format.value = draft.format;
  const multiple = byId("multiple");
  const sizes = state.papers.extended[draft.format] || {};
  const multiples = [1, ...Object.keys(sizes).map(Number)];
  if (draft.standard !== "gost" || !multiples.includes(draft.multiple)) draft.multiple = 1;
  multiple.replaceChildren(...multiples.map(value => new Option(String(value), value)));
  multiple.value = String(draft.multiple);
  multiple.parentElement.hidden = draft.standard !== "gost";
  byId("orientation").parentElement.hidden = manual;
  format.parentElement.hidden = manual;
  for (const key of manualSizeFields) byId(key).parentElement.hidden = !manual;
  const margin = byId("bottom_margin");
  for (const option of margin.options) {
    option.hidden = option.disabled = draft.standard === "gost" && Number(option.value) > 10;
  }
  if (draft.standard === "gost" && draft.bottom_margin > 10) draft.bottom_margin = 5;
  margin.value = String(draft.bottom_margin);
  for (const tab of byId("standard-tabs").querySelectorAll('[role="tab"]')) {
    const active = tab.dataset.standard === draft.standard;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    if (active) byId("paper-options").setAttribute("aria-labelledby", tab.id);
  }
}

function cellValue(cell) {
  if (cell.source) {
    const [section, row, key] = cell.source;
    return draft[section][row][key];
  }
  if (cell.key) return draft.fields[cell.key] ? drawingPrefix(cell) + draft.fields[cell.key] : drawingPrefix(cell).trim();
  if (draft.form !== 3) return fixedDrawingText(cell);
  if (cell.r < 4 && cell.c < 6) return draft.revisions[cell.r][cell.c];
  if (cell.r >= 5 && cell.c < 6) {
    const row = draft.people[cell.r - 5];
    return row[{0: "role", 2: "name", 4: "signature", 5: "date"}[cell.c]] || "";
  }
  return fixedDrawingText(cell);
}

function lineWrap(context, text, max) {
  const out = [];
  for (const section of text.split("\n")) {
    if (context.measureText(section).width <= max) {
      out.push(section);
      continue;
    }
    let current = "";
    for (const char of section) {
      if (current && context.measureText(current + char).width > max) {
        const space = current.lastIndexOf(" ");
        if (space > 0) {
          out.push(current.slice(0, space));
          current = current.slice(space + 1);
        } else {
          out.push(current);
          current = "";
        }
      }
      current += char;
    }
    out.push(current);
  }
  return out;
}

function stampPreview(context, x, y, scale) {
  const starts = [0];
  drawingLayout().widths.forEach(width => starts.push(starts.at(-1) + width));
  const tops = [0];
  drawingLayout().heights.forEach(height => tops.push(tops.at(-1) + height));
  context.strokeStyle = "#2b3544";
  context.lineWidth = Math.max(.45, scale * .22);
  context.textAlign = "center";
  context.textBaseline = "middle";
  const font = Math.max(2.8, 2.45 * scale);
  for (const cell of drawingLayout().cells) {
    const left = x + starts[cell.c] * scale;
    const top = y + tops[cell.r] * scale;
    const width = (starts[cell.c2 + 1] - starts[cell.c]) * scale;
    const height = (tops[cell.r2 + 1] - tops[cell.r]) * scale;
    context.fillStyle = cell.key ? "#f6f8fc" : "white";
    context.fillRect(left, top, width, height);
    context.strokeRect(left, top, width, height);
    if (scale < .85) continue;
    const actualText = cellValue(cell);
    const placeholder = zoomed && cell.key && !actualText ? drawingTerm(state.forms.fieldLabels[draft.form]?.[cell.key] || state.fields[cell.key][0]) : "";
    const value = actualText || placeholder;
    if (!value) continue;
    context.fillStyle = placeholder ? "#4d596b" : "#2b3544";
    context.save();
    context.beginPath();
    context.rect(left + .6, top + .6, width - 1.2, height - 1.2);
    context.clip();
    context.font = `400 ${font}px ${drawingFont(value)}`;
    const lines = lineWrap(context, value, width - 2 * scale);
    lines.forEach((line, i) => context.fillText(line, left + width / 2,
      top + height / 2 + (i - (lines.length - 1) / 2) * font * 1.12));
    context.restore();
  }
}

function scheduleDraw() {
  if (previewFrame !== undefined) return;
  previewFrame = requestAnimationFrame(() => {
    previewFrame = undefined;
    draw();
  });
}

function drawStampDetail() {
  if (!byId("stamp-detail").open) return;
  const canvas = byId("stamp-detail-canvas");
  const w = canvas.clientWidth;
  if (!w) return;
  const height = drawingLayout().heights.reduce((sum, mm) => sum + mm, 0);
  const scale = (w - 4) / drawingWidth();
  const h = Math.ceil(height * scale + 4);
  const ratio = window.devicePixelRatio || 1;
  canvas.style.height = h + "px";
  canvas.width = Math.round(w * ratio);
  canvas.height = Math.round(h * ratio);
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  stampPreview(ctx, 2, 2, scale);
}

function draw() {
  if (!state || !draft) return;
  drawStampDetail();
  updateA4Options();
  if (dialogContent === "stamp") return;
  const canvas = byId("preview");
  const w = canvas.clientWidth;
  const h = canvas.clientHeight;
  if (!w || !h) return;
  const ratio = window.devicePixelRatio || 1;
  const pixelWidth = Math.round(w * ratio);
  const pixelHeight = Math.round(h * ratio);
  if (canvas.width !== pixelWidth) canvas.width = pixelWidth;
  if (canvas.height !== pixelHeight) canvas.height = pixelHeight;
  const ctx = canvas.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, pixelWidth / ratio, pixelHeight / ratio);
  const [pw, ph] = layoutSize();
  const showingCurrent = dialogContent === "frame" && !configuredPreview && hasPaper(cad);
  const orientation = pw > ph ? "альбомная" : "книжная";
  const mark = showingCurrent ? currentFrameCaption(pw, ph)
    : draft.standard === "manual" ? `${pw} × ${ph}`
    : `${draft.format}${draft.multiple > 1 ? `×${draft.multiple}` : ""}`;
  const gost = draft.standard === "gost";
  const formatLabel = gost ? drawingTerm("Формат")+" "+(draft.drawing_locale==="ru"?mark.replace(/^A(?=\d)/,"А"):mark) : mark;
  if (dialogContent === "frame") {
    const title = showingCurrent ? "Текущий лист" : "Выбранный формат";
    if (byId("sheet-preview-title").textContent !== title) byId("sheet-preview-title").textContent = title;
  }
  if (!showingCurrent && draft.standard === "manual" && manualSizeFields.some(id => !byId(id).validity.valid)) {
    byId("paper-size").textContent = "Проверь размеры рамки";
    ctx.fillStyle = "#4d596b";
    ctx.font = "14px Segoe UI, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("От 26 до 5000 мм", w / 2, h / 2, w - 12);
    return;
  }
  const dimensions = `${dialogContent === "frame" && (showingCurrent || draft.standard !== "manual") ? `${formatLabel} · ` : ""}${pw} × ${ph} мм · ${orientation}`;
  if (byId("paper-size").textContent !== dimensions) byId("paper-size").textContent = dimensions;
  const withStamp = dialogContent === "frame" ? frameWithStamp() : draft.include_stamp;
  const stampHeight = drawingLayout().heights.reduce((total, height) => total + height, 0);
  if (zoomed) {
    const scale = Math.min((w - 30) / drawingWidth(), (h - 30) / stampHeight);
    stampPreview(ctx, (w - drawingWidth() * scale) / 2, (h - stampHeight * scale) / 2, scale);
    return;
  }
  const scale = Math.min((w - 40) / pw, (h - 38) / ph);
  const x = (w - pw * scale) / 2;
  const y = (h - ph * scale) / 2;
  ctx.save();
  ctx.shadowColor = "#1a394434";
  ctx.shadowBlur = 12;
  ctx.shadowOffsetY = 3;
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(x, y, pw * scale, ph * scale);
  ctx.restore();
  const [leftMargin,rightMargin,topMargin,pen] = drawingMargins(pw,ph);
  const bottomMargin = draft.bottom_margin;
  const frameWidth = pw - leftMargin - rightMargin;
  const frameHeight = ph - topMargin - bottomMargin;
  if (frameWidth <= 0 || frameHeight <= 0) return;
  ctx.strokeStyle = "#232b38";
  ctx.lineWidth = Math.max(.65, scale * pen);
  ctx.strokeRect(x + leftMargin * scale, y + topMargin * scale, frameWidth * scale, frameHeight * scale);
  const stampFits = withStamp && frameWidth >= drawingWidth() - .01 && frameHeight >= stampHeight + 2;
  if (stampFits) {
    stampPreview(ctx, x + (pw - rightMargin - drawingWidth()) * scale, y + (ph - stampHeight - bottomMargin) * scale, scale);
  }
  if (dialogContent === "frame") {
    const right = x + (pw - rightMargin) * scale;
    const top = y + topMargin * scale;
    const numbering = canNumberFrame() ? byId("frame-numbering").value : "none";
    const volumeNumber = byId("frame-volume-number").valueAsNumber;
    const validNumber = Number.isInteger(volumeNumber) && volumeNumber >= 1 && volumeNumber <= 9999;
    let boxHeight = 0;
    if (numbering !== "none") {
      const boxWidth = Math.min(Math.max(28, 14 * scale), frameWidth * scale);
      boxHeight = Math.min(Math.max(13, 6 * scale), frameHeight * scale);
      ctx.strokeRect(right - boxWidth, top, boxWidth, boxHeight);
      ctx.fillStyle = "#232b38";
      ctx.font = "400 10px " + drawingFont();
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(numbering === "manual" && validNumber ? String(volumeNumber) : "№",
        right - boxWidth / 2, top + boxHeight / 2, boxWidth);
    }
    ctx.fillStyle = "#232b38";
    ctx.textAlign = "right";
    if (gost) {
      ctx.font = `400 ${2.5 * scale}px ${drawingFont(formatLabel)}`;
      ctx.textBaseline = "bottom";
      const inkBottom = (bottomMargin - 2.5) / 2;
      ctx.fillText(formatLabel, right - scale, y + (ph - inkBottom) * scale, frameWidth * scale);
    } else {
      ctx.font = "400 14px " + drawingFont(formatLabel);
      ctx.textBaseline = "top";
      ctx.fillText(formatLabel, right - 5, top + boxHeight + 5, Math.max(1, frameWidth * scale - 10));
    }
    const volumeLabel = numbering === "auto" ? ", номер в томе по порядку вкладок"
      : numbering === "manual" && validNumber ? `, номер в томе ${volumeNumber}` : "";
    const stampLabel = stampFits ? ", штамп справа снизу" : "";
    canvas.setAttribute("aria-label", `Рамка листа, ${formatLabel}${volumeLabel}${stampLabel}`);
  }
}

function showBook(data, selected) {
  book = data;
  const caption = data.layout ? `${data.drawing} / ${data.layout}` : data.drawing;
  byId("book-drawing").textContent = caption;
  byId("book-drawing").title = caption;
  byId("book-kind-control").hidden = !data.volumeNumbering;
  byId("book-volume-column").hidden = !data.volumeNumbering;
  byId("book-stamp-column").textContent = data.volumeNumbering ? "В штампе" : "Номер";
  const body = byId("book-rows");
  body.replaceChildren();
  const rows = [...data.rows];
  const mode = byId("book-order").value;
  const volume = data.volumeNumbering && byId("book-kind").value === "volume";
  if (mode === "name") rows.sort((a, b) => a.name.localeCompare(b.name, "ru", {numeric: true}));
  const numberOf = row => (volume ? row.volume : row.number) || "";
  if (mode === "number") rows.sort((a, b) => Number(!numberOf(a)) - Number(!numberOf(b))
    || numberOf(a).localeCompare(numberOf(b), "ru", {numeric: true}));
  for (const row of rows) {
    const line = document.createElement("tr");
    const pick = document.createElement("td");
    const box = document.createElement("input");
    box.type = "checkbox";
    const canNumber = volume ? Boolean(row.volume) : row.stamp;
    box.checked = canNumber && (!selected || selected.has(row.handle));
    box.disabled = !canNumber;
    box.value = row.handle;
    box.setAttribute("aria-label", `Выбрать лист ${row.layout}`);
    pick.append(box);
    line.append(pick);
    const values = [row.layout, row.name.replaceAll("\\P", " "), row.number];
    if (data.volumeNumbering) values.push(row.volume);
    values.push(row.total);
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value ?? "";
      line.append(cell);
    }
    body.append(line);
  }
}

function isBookOpen(session) {
  return session && bookSession === session && byId("book-dialog").open;
}

function updateBookButtons(session) {
  byId("refresh-book").disabled = session.pending;
  byId("number-book").disabled = session.pending || !session.ready || !byId("book-rows").querySelector("input:checked");
  byId("insert-book").disabled = session.pending || !session.ready || !book?.rows.some(row => row.stamp);
}

async function refreshBook(session, retries = 3) {
  if (!isBookOpen(session) || session.pending) return;
  clearTimeout(session.retry);
  session.pending = true;
  session.ready = false;
  updateBookButtons(session);
  const status = byId("book-message");
  status.textContent = "Получаем список листов…";
  try {
    const data = await api("/api/book", undefined, session.controller.signal);
    if (!isBookOpen(session)) return;
    // A service started before the update only returns the drawing ID.
    if (!data.layoutTarget) {
      const active = await api("/api/cad", undefined, session.controller.signal);
      if (!isBookOpen(session)) return;
      if (active.document !== data.target) throw new Error("Сменился чертёж. Обнови ведомость.");
      data.layout = active.layout;
      data.layoutTarget = active.target || "";
      data.checkLayout = true;
    }
    const sameDrawing = book && data.target === book.target;
    if (!sameDrawing) session.selected = undefined;
    const selected = sameDrawing && (session.selected || new Set(Array.from(
      byId("book-rows").querySelectorAll('input:checked'), box => box.value)));
    const hasVolume = data.volumeNumbering && data.rows.some(row => row.volume);
    const hasStamp = data.rows.some(row => row.stamp);
    if (!sameDrawing || !hasVolume || !hasStamp) {
      byId("book-kind").value = hasVolume && (session.preferVolume || !hasStamp) ? "volume" : "stamp";
    }
    showBook(data, selected);
    session.ready = true;
    status.textContent = hasVolume || hasStamp ? "" : "Добавь штамп или номер через «Форматки».";
  } catch (error) {
    if (!isBookOpen(session)) return;
    if (error.code === "cad_busy" && retries > 0) {
      status.textContent = "Ждём завершения текущей команды AutoCAD…";
      session.retry = setTimeout(() => refreshBook(session, retries - 1), 800);
    } else {
      status.textContent = error.message;
    }
  } finally {
    session.pending = false;
    if (isBookOpen(session)) updateBookButtons(session);
  }
}

function stopBookRequest() {
  if (!bookSession) return;
  clearTimeout(bookSession.retry);
  bookSession.controller.abort();
  bookSession = undefined;
}

function openBook(preferVolume = false) {
  const dialog = byId("book-dialog");
  if (dialog.open) return;
  stopBookRequest();
  book = undefined;
  byId("book-drawing").textContent = "";
  byId("book-drawing").removeAttribute("title");
  byId("book-rows").replaceChildren();
  byId("book-kind-control").hidden = true;
  byId("book-volume-column").hidden = true;
  byId("book-stamp-column").textContent = "Номер";
  bookSession = {preferVolume, controller: new AbortController()};
  dialog.showModal();
  return refreshBook(bookSession);
}

async function openBookFromEditor() {
  if (!frameDialog) return openBook();
  const button = byId("open-book");
  button.disabled = true;
  try {
    await flush();
    await openBook(dialogContent === "frame");
  } catch (error) {
    message(error.message, true);
  } finally {
    buttons();
  }
}

async function bookAction(kind) {
  const session = bookSession;
  if (canceling || !isBookOpen(session) || !session.ready || session.pending) return;
  session.pending = true;
  updateBookButtons(session);
  const status = byId("book-message");
  status.textContent = "Передаём запрос в AutoCAD…";
  try {
    if (kind === "renumber") {
      const handles = Array.from(byId("book-rows").querySelectorAll('input:checked'), box => box.value);
      const request = {target: book.target, handles, first: Number(byId("first-number").value)};
      if (book.volumeNumbering) request.kind = byId("book-kind").value;
      const result = await api("/api/book/renumber", request);
      if (!isBookOpen(session)) return;
      if (!result.layoutTarget && book.checkLayout) {
        Object.assign(result, {layout: book.layout, layoutTarget: book.layoutTarget, checkLayout: true});
      }
      showBook(result, new Set(handles));
      status.textContent = "Выбранные листы пронумерованы.";
    } else {
      if (book.checkLayout) {
        const active = await api("/api/cad", undefined, session.controller.signal);
        if (!isBookOpen(session)) return;
        if (!active.target || active.document !== book.target || active.target !== book.layoutTarget) {
          throw new Error("Текущий лист изменился. Нажми «Обновить» в ведомости и проверь лист вставки.");
        }
      }
      const result = await api("/api/book/insert", {target: book.target, layoutTarget: book.layoutTarget});
      if (!isBookOpen(session)) return;
      status.textContent = `Ведомость вставлена на текущий лист. Строк: ${result.count}.`;
    }
  } catch (error) {
    if (isBookOpen(session)) status.textContent = error.message;
  } finally {
    session.pending = false;
    if (isBookOpen(session)) updateBookButtons(session);
  }
}

async function pinWindow() {
  const button = byId("pin-window");
  try {
    const result = await api("/api/window/pin", {enabled: button.getAttribute("aria-pressed") !== "true"});
    button.setAttribute("aria-pressed", String(result.enabled));
  } catch (error) {
    message(error.message, true);
  }
}

async function readStamp() {
  if (busy || readingStamp || canceling) return;
  const requestedSheet = cad;
  const requestedEdit = edits;
  readingStamp = true;
  buttons();
  try {
    await flush();
    const data = await api("/api/stamp");
    if (requestedEdit !== edits) throw new Error("Поля изменились во время чтения. Для замены повтори чтение штампа.");
    if (!sameCad(requestedSheet, cad) || (data.target && data.target !== requestedSheet?.target)) {
      throw new Error("Текущий лист изменился. Обнови лист и повтори чтение штампа.");
    }
    const fields = Object.entries(data.fields);
    if (fields.some(([key, value]) => value.length > byId(key).maxLength)) {
      throw new Error("В штампе есть значение длиннее поля редактора.");
    }
    const invalidPerson = data.people?.findIndex(row => Object.entries(peopleFields)
      .some(([key, [, limit]]) => row[key]?.length > limit));
    if (invalidPerson >= 0) throw new Error(`Слишком длинное значение в строке подписей № ${invalidPerson + 1}. Поля сохранены без изменений.`);
    const invalidRevision = data.revisions?.findIndex(row => row.some(value => value.length > revisionLimit));
    if (invalidRevision >= 0) throw new Error(`Слишком длинное значение в строке изменений № ${invalidRevision + 1}. Поля сохранены без изменений.`);
    for (const [key, value] of fields) {
      draft.fields[key] = value;
      byId(key).value = value;
    }
    if (data.people) {
      // An eplisp block contains names and dates but has no signature/revision cells.
      const block = data.form === 3 && !data.revisions;
      draft.people = draft.people.map((row, i) => ({...(block ? emptyPerson() : row), ...data.people[i]}));
      if (block) draft.revisions = Array.from({length: 4}, () => Array(6).fill(""));
    }
    if (data.revisions) draft.revisions = data.revisions;
    if (data.form) {
      draft.form = data.form;
      if(data.drawing_locale && drawingLanguages[data.drawing_locale]){
        draft.drawing_locale=draft.drawing_language=data.drawing_locale;
      }
      refreshDrawingControls();
      byId("form").value = String(data.form);
    }
    formControls();
    changed();
    message("Поля считаны с текущего листа.");
  } catch (error) {
    message(error.message, true);
  } finally {
    readingStamp = false;
    buttons();
  }
}

const commandKey = item => item.ductTool ? "duct:" + item.ductTool : item.command;
let favorites = new Set(), favoriteSaving = false;

async function loadFavorites() {
  try {
    favorites = new Set(await api("/api/favorites"));
    return "";
  } catch (error) {
    return error.message;
  }
}

function commandRow(item, button) {
  const row = document.createElement("div"), star = document.createElement("button");
  row.className = "command-row";
  star.type = "button";
  star.className = "command-star";
  star.dataset.key = commandKey(item);
  star.setAttribute("aria-label", `Избранное · ${item.label}`);
  star.setAttribute("aria-pressed", String(favorites.has(star.dataset.key)));
  star.title = favorites.has(star.dataset.key) ? "Убрать из избранного" : "Добавить в избранное";
  star.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 3 14.8 9l6.5.8-4.8 4.5 1.3 6.4-5.8-3.2-5.8 3.2 1.3-6.4-4.8-4.5L9.2 9Z"/></svg>';
  star.addEventListener("click", () => toggleFavorite(star));
  row.append(button, star);
  return row;
}

function pinnedItems() {
  const catalog = new Map(compactCommandItems().map(item => [commandKey(item), item]));
  return Array.from(favorites, key => catalog.get(key)).filter(Boolean);
}

function refreshPins() {
  const container = byId("compact-favorites");
  const pins = pinnedItems();
  const expanded = container.firstElementChild?.open ?? true;
  container.replaceChildren();
  if (pins.length) {
    const section = compactCommandGroup("Избранное", pins);
    section.open = expanded;
    container.append(section);
  }
  container.hidden = !pins.length || Boolean(byId("compact-search").value.trim());
}

async function toggleFavorite(star) {
  if (favoriteSaving) return;
  favoriteSaving = true;
  const key = star.dataset.key;
  const dialog = byId("commands-dialog").open;
  const note = byId(dialog ? "command-note" : "compact-note");
  const scope = star.closest("#compact-favorites, #command-results");
  const index = scope ? Array.from(scope.querySelectorAll(".command-star")).indexOf(star) : -1;
  star.setAttribute("aria-busy","true");
  try {
    favorites = new Set(await api("/api/favorites",{command:key, active:!favorites.has(key)}));
    const focused = document.activeElement === star;
    if (compactMode) refreshPins();
    if (byId("commands-dialog").open) displayCommands();
    for (const other of document.querySelectorAll(".command-star")) {
      const active = favorites.has(other.dataset.key);
      other.setAttribute("aria-pressed", String(active));
      other.title = active ? "Убрать из избранного" : "Добавить в избранное";
    }
    if (focused && !star.isConnected && scope) {
      const stars = Array.from(scope.querySelectorAll(".command-star"));
      (stars.find(item => item.dataset.key === key) || stars[Math.min(index, stars.length-1)]
        || byId(dialog ? "command-search" : "compact-search")).focus();
    }
    note.textContent = "";
  } catch (error) {
    note.textContent = error.message;
  } finally {
    favoriteSaving = false;
    star.removeAttribute("aria-busy");
  }
}

function searchableCommand(item) {
  const localize = window.studioLanguage.translate;
  return [item.label, item.command, item.group, item.keywords, localize(item.label), localize(item.group)]
    .filter(Boolean).join(" ").toLowerCase();
}

document.addEventListener("studio-language", () => {
  if (byId("compact-search").value) displayCompactCommands();
  if (byId("commands-dialog").open) displayCommands();
});

function displayCommands() {
  const search = byId("command-search").value.trim().toLocaleLowerCase("ru");
  const list = byId("command-results");
  list.replaceChildren();
  let group = "";
  let count = 0;
  const pinned = search ? [] : pinnedItems().map(item => ({...item,group:"Избранное"}));
  for (const item of [...pinned, ...compactCommandItems()]) {
    if (!searchableCommand(item).includes(search)) continue;
    if (item.group !== group) {
      group = item.group;
      const title = document.createElement("h3");
      title.textContent = group;
      list.append(title);
    }
    count += 1;
    const button = document.createElement("button");
    button.className = "secondary compact";
    button.type = "button";
    button.textContent = item.label;
    button.addEventListener("click", () => runCommand(item, button, byId("commands-dialog")));
    list.append(commandRow(item, button));
  }
  byId("command-note").textContent = count ? "" : "Проверь название команды.";
}

let roomAssets;
async function openPaletteRoom() {
  if (!roomAssets) {
    roomAssets = Promise.all(["css", "js"].map(ext => new Promise((resolve, reject) => {
      const node = document.createElement(ext === "css" ? "link" : "script");
      if (ext === "css") { node.rel = "stylesheet"; node.href = "/room-area.css"; }
      else node.src = "/room-area.js";
      node.onload = resolve;
      node.onerror = () => reject(Error("Не удалось открыть «Площадь комнаты»."));
      document.head.append(node);
    })));
  }
  try { await roomAssets; } catch (error) { roomAssets = null; throw error; }
  if (byId("palette-room")) return;
  const dialog = document.createElement("dialog");
  dialog.id = "palette-room";
  dialog.setAttribute("aria-label", "Площадь комнаты");
  const root = document.createElement("main");
  root.id = "room-root";
  dialog.append(root);
  document.body.append(dialog);
  dialog.oncancel = e => { e.preventDefault(); byId("room-close")?.click(); };
  dialog.onclose = () => dialog.remove();
  window.closeUtility = () => dialog.close();
  dialog.showModal();
  window.openRoomArea();
}

if (nativeHost && dialogMode) {
  // A ventilation panel launched from the stamp's appearance tab also belongs to AutoCAD.
  window.openOwnedRoom = openPaletteRoom;
}

function openUtility(tool) {
  if (nativeHost && !dialogMode) {
    if (query.get("utilityHost") === "1") return openTool(tool);
    if (["check","axon","network","water","drain","heat","model"].includes(tool)) return api("/api/window/utility", {tool});
    // The 1.1 palette only accepts sheet tools. Stay inside its WebView until it is updated.
    window.openOwnedRoom = openPaletteRoom;
    return tool === "room" ? openPaletteRoom() : window.ductTools.open(tool);
  }
  return api("/api/window/utility", {tool});
}

async function runCommand(item, button, dialog) {
  if (canceling) return;
  if (item.ductTool && window.ductTools) {
    dialog?.close();
    button.disabled=true;
    try { await openUtility(item.ductTool); }
    catch(e){ message(e.message,true); }
    finally{button.disabled=false;}
    return;
  }
  const tool = (compactMode || window.studioNano || item.command === "CSTSHEETBOOK") && Object.hasOwn(sheetTools, item.command) ? sheetTools[item.command] : null;
  if (tool || Object.hasOwn(visualTools, item.command)) {
    dialog?.close();
    await openTool(tool || item.command);
    return;
  }
  button.disabled = true;
  try {
    const active = await getCad({required: true});
    await api("/api/command", {command: item.command, document: active.document});
    dialog?.close();
    message(`${item.label}. Продолжи в AutoCAD.`);
  } catch (error) {
    if (dialog) byId("command-note").textContent = error.message;
    else message(error.message, true);
  } finally {
    button.disabled = false;
  }
}

function openTool(tool) {
  if (nativeHost && !dialogMode) {
    nativeHost.postMessage({action: "open-tool", tool});
    return;
  }
  if (tool === "stamp" && !dialogMode && state?.geometries && window.mountHybridStamp) {
    return openStampEditor();
  }
  if (tool === "frames" || tool === "stamp") {
    showCompactTab(tool === "stamp" ? "stamp" : "paper");
    showCompactEditor(true);
    return;
  }
  if (tool === "release") return window.openRelease();
  return tool === "book" ? openBook() : openOperation(tool);
}

async function saveBeforeLeaving() {
  if (window.releaseCanClose && !window.releaseCanClose()) {
    throw new Error("Дождись завершения текущего действия в AutoCAD.");
  }
  if (dialogMode && query.get("view") === "release") return;
  if (window.ductTools?.prepareClose && !await window.ductTools.prepareClose()) {
    throw new Error("Есть несохранённые изменения");
  }
  do {
    if (busy || readingStamp || canceling || window.hybridSheetsBusy?.() || window.ductTools?.busy()) {
      throw new Error("Дождись завершения текущего действия в AutoCAD.");
    }
    await flush();
  } while (edits !== saved);
  if (busy || readingStamp || canceling || window.hybridSheetsBusy?.() || window.ductTools?.busy()) {
    throw new Error("Дождись завершения текущего действия в AutoCAD.");
  }
}

async function openStampEditor() {
  try {
    await saveBeforeLeaving();
    location.assign("/?compact=1&dialog=1&view=frames&tab=stamp" + (compactMode ? "" : "&from=studio"));
  } catch (error) { message(error.message, true); }
}

async function closeFrameDialog() {
  if (window.hybridSheetsBusy?.()) return;
  try {
    await saveBeforeLeaving();
    if (nativeHost) nativeHost.postMessage({action: "close-tool"});
    else location.assign(query.get("from") === "studio" ? "/" : "/?compact=1");
  } catch (error) {
    message(error.message, true);
  }
}

async function receiveNativeMessage(event) {
  let command = event.data;
  if (typeof command === "string") {
    try {
      command = JSON.parse(command);
    } catch {
      return;
    }
  }
  if (command?.action === "frame-placement-ready") {
    if (dialogContent === "frame") {
      nativeFramePlacement = true;
      nativeFramePaperRepair = command.paperRepair === true;
      nativeFramePdfSetup = command.pdfPageSetup === true;
      if (command.numbering === true) showFrameNumbering();
    }
    return;
  }
  if (command?.action === "frame-placement-result") {
    if (!frameRequest || command.request !== frameRequest.request) return;
    const pending = frameRequest;
    frameRequest = undefined;
    clearTimeout(pending.timer);
    if (typeof command.error === "string") pending.reject(Object.assign(new Error(command.error), {code: command.code}));
    else if (command.result) pending.resolve(command.result);
    else pending.reject(new Error("AutoCAD не подтвердил вставку рамки. Проверь текущий лист."));
    return;
  }
  if (command?.action !== "prepare-tool-change") return;
  try {
    await saveBeforeLeaving();
    nativeHost.postMessage({action: "tool-change-ready", request: command.request});
  } catch (error) {
    message(error.message, true);
    nativeHost.postMessage({action: "tool-change-blocked", request: command.request});
  }
}

function replaceCompactRoute(view = "", tab = "") {
  const url = new URL(location.href);
  for (const key of ["view", "tab", "tool"]) url.searchParams.delete(key);
  if (view) url.searchParams.set("view", view);
  if (tab === "stamp") url.searchParams.set("tab", tab);
  if (url.href !== location.href) history.replaceState(history.state, "", url);
}

function showCompactEditor(open, focus = true) {
  if (!open) placementRetry = undefined;
  byId("compact-menu").hidden = open || dialogMode;
  byId("compact-back").hidden = !open || dialogMode;
  byId("editor-heading").hidden = !open;
  byId("editor-workspace").hidden = !open;
  if (focus) {
    replaceCompactRoute(open ? "frames" : "", open ? byId("editor-workspace").dataset.editorTab : "");
    message("");
    byId(open ? "editor-title" : "compact-search").focus();
    window.scrollTo(0, 0);
  }
}

function showCompactTab(tab) {
  byId("editor-workspace").dataset.editorTab = tab;
  byId("frame-dialog-actions").dataset.editorTab = tab;
  for (const button of byId("compact-editor-tabs").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.editorTab === tab));
  }
}

function compactCommandItems() {
  const shortcuts = new Set(compactShortcuts.map(item => item.command));
  return [...compactShortcuts, ...(window.ductTools?.commands || []),
    ...(commandCatalog || []).filter(item => !shortcuts.has(item.command))];
}

function compactCommandButton(item, showGroup = false) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = item.label;
  if (showGroup) {
    const group = document.createElement("small");
    group.textContent = item.group;
    button.append(group);
  }
  button.addEventListener("click", () => runCommand(item, button));
  return commandRow(item, button);
}

function compactCommandGroup(name, items) {
  const group = document.createElement("details");
  const summary = document.createElement("summary");
  const list = document.createElement("div");
  summary.textContent = name;
  list.className = "compact-commands";
  list.append(...items.map(item => compactCommandButton(item)));
  group.append(summary, list);
  return group;
}

function makeCompactGroups() {
  const items = compactCommandItems();
  const names = new Set([...compactGroupOrder, ...items.map(item => item.group)]);
  const groups = byId("compact-groups");
  const canShowShortcuts = !nativeHost || (window.innerWidth >= 245 && window.innerHeight >= 320);
  for (const name of names) {
    const commands = items.filter(item => item.group === name);
    if (!commands.length) continue;
    const isSheetGroup = name === formatGroup;
    const group = compactCommandGroup(name, isSheetGroup ? compactShortcuts : commands);
    group.name = "studio-tool-groups";
    group.open = isSheetGroup && canShowShortcuts;
    if (isSheetGroup && commands.length > compactShortcuts.length) {
      const more = compactCommandGroup("Другие команды", commands.slice(compactShortcuts.length));
      more.className = "compact-more-commands";
      group.append(more);
    }
    groups.append(group);
  }
}

function displayCompactCommands() {
  const search = byId("compact-search").value.trim().toLocaleLowerCase("ru");
  const list = byId("compact-results");
  byId("compact-groups").hidden = Boolean(search);
  byId("compact-favorites").hidden = Boolean(search) || !byId("compact-favorites").childElementCount;
  list.hidden = !search;
  const words = search.split(/\s+/);
  const results = search ? compactCommandItems().filter(item => {
    const text = searchableCommand(item);
    return words.every(word => text.includes(word));
  }) : [];
  list.replaceChildren(...results.map(item => compactCommandButton(item, true)));
  byId("compact-note").textContent = search && !results.length ? "Команды не найдены." : "";
}

async function loadCompactCommands() {
  const search = byId("compact-search");
  let errorNote;
  try {
    commandCatalog = await api("/api/commands");
  } catch (error) {
    errorNote = error.message;
  }
  const favoriteError = await loadFavorites();
  refreshPins();
  makeCompactGroups();
  displayCompactCommands();
  search.disabled = false;
  byId("compact-groups").setAttribute("aria-busy", "false");
  if (errorNote || favoriteError) byId("compact-note").textContent = errorNote || favoriteError;
}

function operationResult(text, error = false) {
  const result = byId("operation-result");
  result.hidden = !text;
  result.textContent = text;
  result.classList.toggle("error", error);
}

function currentOperation(tool) {
  return tool && operation === tool && byId("operation-dialog").open;
}

async function captureSelection({measure = true} = {}) {
  const tool = operation;
  if (canceling || !currentOperation(tool) || tool.capturing || tool.running) return false;
  clearTimeout(measureTimer);
  tool.capturing = true;
  const control = byId("capture-selection");
  control.disabled = true;
  byId("execute-operation").disabled = true;
  try {
    const active = await getCad({required: true});
    if (!currentOperation(tool)) return false;
    const data = await api("/api/selection", {document: active.document});
    if (!currentOperation(tool)) return false;
    selectionOwner = active.document;
    selectionHandles = data.handles;
    byId("operation-drawing").textContent = active.drawing;
    byId("operation-drawing").title = active.drawing;
    byId("operation-selection").textContent = data.count ? `Выбрано объектов: ${data.count}` : "Выдели нужные объекты в чертеже.";
    byId("execute-operation").disabled = !data.count;
    operationResult("");
    if (measure && tool.measure && data.count) await executeOperation(tool);
    return true;
  } catch (error) {
    if (!currentOperation(tool)) return false;
    selectionOwner = null;
    selectionHandles = [];
    byId("execute-operation").disabled = true;
    operationResult(error.message, true);
    return false;
  } finally {
    tool.capturing = false;
    if (currentOperation(tool)) control.disabled = false;
  }
}

if(window.studioNano)window.addEventListener("cad-selection-change",()=>{
  if(!operation||!byId("operation-dialog").open)return;
  clearTimeout(measureTimer);
  selectionOwner=null;
  selectionHandles=[];
  byId("operation-selection").textContent="Считайте выделение заново.";
  byId("execute-operation").disabled=true;
  operationResult("");
});

async function openOperation(code) {
  window.studioNano?.mount(byId("operation-selection").parentElement,()=>captureSelection());
  clearTimeout(measureTimer);
  selectionOwner = null;
  selectionHandles = [];
  operation = visualTools[code] ? {...visualTools[code], code} : null;
  if (!operation) return;
  const tool = operation;
  byId("operation-title").textContent = operation.label;
  byId("operation-drawing").textContent = "";
  byId("operation-drawing").removeAttribute("title");
  byId("operation-selection").textContent = "Выдели нужные объекты в чертеже.";
  byId("execute-operation").textContent = operation.measure ? "Рассчитать" : "Применить";
  byId("execute-operation").disabled = true;
  const fields = byId("operation-fields");
  fields.replaceChildren();
  for (const [key, title, type, value] of operation.fields) {
    const label = document.createElement("label");
    const input = document.createElement(type === "select" ? "select" : "input");
    input.name = key;
    if (type === "select") {
      input.replaceChildren(...value.map(([val, text]) => new Option(text, val)));
    } else if (type === "checkbox") {
      label.className = "check-line";
      input.type = "checkbox";
      input.checked = value;
    } else if (type === "text") {
      input.type = "text";
      input.value = value;
      input.maxLength = 200;
      input.required = true;
    } else {
      input.type = "number";
      input.step = "any";
      input.value = value;
      input.required = true;
      if (type === "positive") input.min = String(Number.MIN_VALUE);
    }
    if (type === "checkbox") label.append(input, title);
    else label.append(title, input);
    if (operation.measure) input.addEventListener("input", () => {
      clearTimeout(measureTimer);
      operationResult("");
      if (tool.running) tool.recalculate = true;
      else if (selectionOwner && !tool.capturing) scheduleMeasure(tool);
    });
    fields.append(label);
  }
  operationResult("");
  byId("operation-dialog").showModal();
  await captureSelection();
}

function scheduleMeasure(tool) {
  if (tool.measure && currentOperation(tool) && !byId("operation-fields").querySelector(":invalid")) {
    measureTimer = setTimeout(() => executeOperation(tool), 150);
  }
}

async function executeOperation(tool) {
  if(window.studioNano?.busy)return;
  if (canceling || !currentOperation(tool) || tool.running || !selectionHandles.length) return;
  clearTimeout(measureTimer);
  const options = {handles: selectionHandles};
  for (const input of byId("operation-fields").querySelectorAll("input,select")) {
    if (!input.reportValidity()) return;
    options[input.name] = input.type === "checkbox" ? input.checked : input.type === "number" ? Number(input.value) : input.value;
  }
  const control = byId("execute-operation");
  tool.running = true;
  tool.recalculate = false;
  control.disabled = true;
  byId("capture-selection").disabled = true;
  try {
    const data = await api("/api/operation", {command: tool.code, options, document: selectionOwner});
    if (!currentOperation(tool) || tool.recalculate) return;
    const details = Array.isArray(data.details) ? data.details.map(item => typeof item === "string" ? item
      : `${item.label || item.type} · ${item.count} · ${item.total}`) : [];
    const total = typeof data.total === "number"
      ? `Итого  ${new Intl.NumberFormat("ru", {maximumFractionDigits: 6}).format(data.total)} ${data.unit}` : "";
    operationResult([total || data.message, ...details].filter(Boolean).join("\n"));
  } catch (error) {
    if (currentOperation(tool) && !tool.recalculate) operationResult(error.message, true);
  } finally {
    tool.running = false;
    if (currentOperation(tool)) {
      control.disabled = false;
      byId("capture-selection").disabled = tool.capturing;
      if (tool.recalculate) scheduleMeasure(tool);
    }
  }
}

async function openCommands() {
  try {
    commandCatalog = await api("/api/commands");
    const favoriteError = await loadFavorites();
    byId("command-search").value = "";
    displayCommands();
    if (favoriteError) byId("command-note").textContent = favoriteError;
    byId("commands-dialog").showModal();
    byId("command-search").focus();
  } catch (error) {
    message(error.message, true);
  }
}

function initializeStampForm(update) {
  const form = byId("form");
  form.replaceChildren(...Object.entries(state.forms.labels).map(([key, title]) => new Option(title, key)));
  form.value = String(draft.form);
  form.addEventListener("change", () => {
    const old=draft.form;
    draft.form = Number(form.value);
    translateRoles(draft.drawing_locale,draft.drawing_locale,old);
    update();
    changed();
  });
  update();
}

function initializeStampFields() {
  setupSignatures();
  byId("stamp-detail").addEventListener("toggle", scheduleDraw);
  new ResizeObserver(scheduleDraw).observe(byId("stamp-detail"));
  for (const key of Object.keys(state.fields)) {
    const field = byId(key);
    field.value = draft.fields[key];
    field.addEventListener("input", () => {
      draft.fields[key] = field.value;
      changed();
    });
  }
  initializeStampForm(formControls);
  byId("save-state").textContent = "Сохранено на этом компьютере";
}

function initializeFrameStamp() {
  if (!state.placementContents?.includes("frame_stamp")) return;
  const options = byId("frame-stamp-options");
  const fields = byId("frame-stamp-fields");
  options.hidden = false;
  if (state.nextSheetFromPrevious === true) {
    const inherit = byId("frame-inherit-previous");
    const storageKey = "cadstudio.nextSheetFromPrevious";
    byId("frame-inherit-options").hidden = false;
    try {
      inherit.checked = localStorage.getItem(storageKey) === "true";
    } catch {
      // The current selection remains available for this window.
    }
    inherit.addEventListener("change", () => {
      updateInheritance();
      try {
        localStorage.setItem(storageKey, String(inherit.checked));
      } catch {
        // The current selection remains available for this window.
      }
    });
    byId("inherit-signatures").addEventListener("change", updateInheritance);
  }
  initializeStampFields();
  byId("frame-with-stamp").addEventListener("change", () => {
    fields.hidden = !frameWithStamp();
    if (framePdfRetry) {
      framePdfRetry = undefined;
      message("");
    }
    buttons();
    scheduleDraw();
    if (!fields.hidden) options.scrollIntoView({block: "start"});
  });
}

function initializePaperFields() {
  paperControls();
  for (const key of ["format", "orientation", "multiple", "custom_width", "custom_height",
    "bottom_margin", "include_stamp"]) {
    const input = byId(key);
    if (input.type === "checkbox") input.checked = draft[key];
    else input.value = draft[key];
    input.addEventListener(input.type === "number" ? "input" : "change", () => {
      if (input.type === "checkbox") draft[key] = input.checked;
      else if (["multiple", "custom_width", "custom_height", "bottom_margin"].includes(key)) {
        if (input.type === "number") input.setAttribute("aria-invalid", String(!input.validity.valid));
        if (!input.checkValidity() || !input.value) {
          framePdfRetry = undefined;
          placementRetry = undefined;
          configuredPreview = true;
          buttons();
          scheduleDraw();
          return;
        }
        draft[key] = Number(input.value);
        if (window.studioLanguage.original(byId("message")) === sizeError && manualSizeFields.every(id => byId(id).validity.valid)) message("");
      } else draft[key] = input.value;
      if (key === "format") {
        if(draft.drawing_profile==="cn" && draft.standard==="iso")
          draft.bottom_margin=["A4","A3"].includes(draft.format)?5:10;
        paperControls();
      }
      if (!frameDialog || key !== "bottom_margin") configuredPreview = true;
      changed();
    });
  }
  wireStandardTabs();
  new ResizeObserver(scheduleDraw).observe(byId("preview").parentElement);
  byId("zoom-stamp").addEventListener("click", event => {
    zoomed = !zoomed;
    event.target.setAttribute("aria-pressed", String(zoomed));
    event.target.textContent = zoomed ? "Весь лист" : "Крупно";
    scheduleDraw();
  });
}

async function start() {
  const tool = query.get("tool");
  const openVisualTool = tool && Object.hasOwn(visualTools, tool);
  const openBookTool = compactMode && query.get("view") === "book";
  const openReleaseTool = compactMode && query.get("view") === "release";
  const initialCad = openVisualTool || openBookTool || openReleaseTool ? null : getCad();
  if (!nativeHost || frameDialog) {
    state = await api("/api/state");
    cadCancelAvailable = state.cadCancel === true;
    draft = structuredClone(state.stamp);
    const localized = initDrawing();
    if (dialogContent !== "frame") initializeStampFields();
    else initializeFrameStamp();
    if (dialogContent !== "stamp") initializePaperFields();
    if (localized) changed();
    if (dialogContent && !state.placementContents?.includes(dialogContent)) {
      message("Для вставки нужна обновлённая служба «Листы и штампы».", true);
    }
  } else {
    void api("/health").then(health => {
      cadCancelAvailable = health.cadCancel === true;
      buttons();
    }).catch(() => {});
  }
  document.addEventListener("click", event => {
    const button = event.target.closest("[data-cancel-cad]");
    if (button) void cancelCadCommand(button);
  });
  for (const tab of document.querySelectorAll(".tabs button")) {
    tab.addEventListener("click", () => {
      for (const button of document.querySelectorAll(".tabs button")) {
        button.setAttribute("aria-pressed", String(button === tab));
        byId(button.dataset.page).hidden = button !== tab;
      }
    });
  }
  byId("refresh-cad").addEventListener("click", () => {
    placementRetry = undefined;
    framePdfRetry = undefined;
    buttons();
    void getCad({report: true});
  });
  if (!compactMode) byId("pin-window").addEventListener("click", pinWindow);
  byId("open-book").addEventListener("click", openBookFromEditor);
  byId("open-release").addEventListener("click", () => openTool("release"));
  byId("close-book").addEventListener("click", () => byId("book-dialog").close());
  byId("refresh-book").addEventListener("click", () => refreshBook(bookSession));
  byId("book-dialog").addEventListener("close", () => {
    if (!byId("book-dialog").open) stopBookRequest();
  });
  byId("number-book").addEventListener("click", () => bookAction("renumber"));
  byId("insert-book").addEventListener("click", () => bookAction("insert"));
  byId("book-order").addEventListener("change", () => {
    if (book) showBook(book, new Set(Array.from(byId("book-rows").querySelectorAll('input:checked'), box => box.value)));
  });
  byId("book-kind").addEventListener("change", () => {
    if (book && bookSession) {
      showBook(book, bookSession.selected);
      updateBookButtons(bookSession);
    }
  });
  byId("book-rows").addEventListener("change", () => {
    bookSession.selected = new Set(Array.from(byId("book-rows").querySelectorAll("input:checked"), box => box.value));
    updateBookButtons(bookSession);
  });
  byId("read-stamp").addEventListener("click", readStamp);
  byId("open-commands").addEventListener("click", openCommands);
  byId("close-commands").addEventListener("click", () => byId("commands-dialog").close());
  byId("command-search").addEventListener("input", displayCommands);
  byId("capture-selection").addEventListener("click", captureSelection);
  byId("close-operation").addEventListener("click", () => byId("operation-dialog").close());
  byId("execute-operation").addEventListener("click", () => executeOperation(operation));
  byId("operation-dialog").addEventListener("close", () => {
    if (byId("operation-dialog").open) return;
    clearTimeout(measureTimer);
    operation = null;
    selectionOwner = null;
    selectionHandles = [];
  });
  byId("place-current").addEventListener("click", () => place("current"));
  byId("place-configured").addEventListener("click", () => place("configured"));
  byId("place-pdf").addEventListener("click", () => {
    if (framePdfRetry) void place(framePdfRetry.mode, {...framePdfRetry, pageSetup: "pdf"});
  });
  byId("place-new").addEventListener("click", () => place("new"));
  byId("fill-selected").addEventListener("click", () => place("selected"));
  if (dialogContent === "stamp" && state.geometries && window.mountHybridStamp) {
    window.hybridEditor = window.mountHybridStamp();
  } else if (!compactMode && state.geometries && window.mountHybridStamp) {
    const open = document.createElement("button");
    open.type = "button";
    open.className = "pin-button";
    open.textContent = "Редактор штампа";
    open.addEventListener("click", openStampEditor);
    byId("open-commands").before(open);
  }
  mountDrawingControls();
  window.addEventListener("beforeunload", event => {
    if (edits !== saved) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
  window.addEventListener("focus", () => {
    clearTimeout(cadFocusTimer);
    cadFocusTimer = setTimeout(() => {
      if (!busy && !canceling && !cadRequest && Date.now() - cadCheckedAt > 700) void getCad();
    }, 140);
  });
  buttons();
  scheduleDraw();
  if (compactMode) {
    byId("compact-back").addEventListener("click", () => showCompactEditor(false));
    byId("compact-search").addEventListener("input", displayCompactCommands);
    byId("compact-editor-tabs").addEventListener("click", event => {
      const tab = event.target.dataset.editorTab;
      if (tab) {
        showCompactTab(tab);
        replaceCompactRoute("frames", tab);
      }
    });
    byId("book-dialog").addEventListener("close", () => {
      if (frameDialog) return;
      if (dialogMode && nativeHost) {
        nativeHost.postMessage({action: "close-tool"});
        return;
      }
      if (new URLSearchParams(location.search).get("view") === "book") replaceCompactRoute();
      if (dialogMode) location.assign("/?compact=1");
    });
    byId("operation-dialog").addEventListener("close", () => {
      if (byId("operation-dialog").open) return;
      if (dialogMode && nativeHost) {
        nativeHost.postMessage({action: "close-tool"});
        return;
      }
      const current = new URLSearchParams(location.search);
      if (current.has("tool")) replaceCompactRoute(current.get("view"), current.get("tab"));
      if (dialogMode) location.assign("/?compact=1");
    });
    if (!dialogMode) void loadCompactCommands();
  }
  if (openVisualTool) await openOperation(tool);
  else if (openBookTool) await openBook();
  else if (openReleaseTool) await window.openRelease();
  else await initialCad;
  if (window.ductTools && !dialogMode) {
    if (!compactMode) {
      const vent = document.createElement("button");
      vent.type = "button";
      vent.className = "pin-button";
      vent.textContent = "Вентиляция";
      vent.onclick = () => runCommand({ductTool:"node"},vent);
      byId("open-commands").before(vent);
    }
    if (query.get("view") === "vent") {
      const available=window.ductTools.commands.some(item => item.ductTool===tool);
      await openUtility(available ? tool : "size");
    }
  }
}

function wireStandardTabs() {
  const list = byId("standard-tabs");
  const tabs = Array.from(list.querySelectorAll('[role="tab"]'));
  const sizesByStandard = new Map();
  list.hidden = false;
  byId("paper-options").setAttribute("role", "tabpanel");
  for (const tab of tabs) {
    tab.addEventListener("click", () => {
      if (draft.standard === tab.dataset.standard) return;
      if (window.studioLanguage.original(byId("message")) === sizeError) message("");
      sizesByStandard.set(draft.standard, {format: draft.format, multiple: draft.multiple, bottom_margin: draft.bottom_margin});
      draft.standard = tab.dataset.standard;
      if(draft.standard!=="manual") {
        const profile = draft.standard==="gost"?"ru":draft.standard==="ansi"?"us":
          ["iso","br","cn"].includes(draft.drawing_profile)?draft.drawing_profile:"iso";
        const previous=draft.form;
        if(profile!==draft.drawing_profile)draft.drawing_region=profile;
        useFamily(profile);
        translateRoles(draft.drawing_locale,draft.drawing_locale,previous);
        refreshDrawingControls();
        formControls();
      }
      Object.assign(draft, sizesByStandard.get(draft.standard));
      paperControls();
      configuredPreview = true;
      changed();
    });
  }
  list.addEventListener("keydown", event => {
    const active = tabs.indexOf(event.target);
    const next = {
      ArrowLeft: (active + tabs.length - 1) % tabs.length,
      ArrowRight: (active + 1) % tabs.length,
      Home: 0,
      End: tabs.length - 1,
    }[event.key];
    if (active === -1 || next === undefined) return;
    event.preventDefault();
    tabs[next].focus();
    tabs[next].click();
  });
}

if (compactMode) {
  document.body.classList.add("compact-mode");
  byId("brand-title").textContent = "Чертежи";
  byId("open-commands").hidden = true;
  byId("pin-window").hidden = true;
  byId("compact-search").disabled = true;
  byId("editor-title").textContent = "Форматки и штамп";
  byId("compact-editor-tabs").hidden = Boolean(dialogContent);
  showCompactTab(query.get("tab") === "stamp" ? "stamp" : "paper");
  showCompactEditor(query.get("view") === "frames", false);
}

if (dialogMode) {
  document.body.classList.add("tool-dialog-mode");
  document.body.classList.toggle("cad-tool-host",query.get("host")==="1");
  nativeHost?.addEventListener("message", receiveNativeMessage);
  if (frameDialog) {
    document.body.classList.add("frame-dialog-mode");
    const actions = byId("frame-dialog-actions");
    const formOptions = byId("stamp-form-options");
    formOptions.append(byId("form").parentElement);
    formOptions.hidden = false;
    if (dialogContent === "stamp") {
      document.body.classList.add("stamp-dialog-mode");
      byId("editor-title").textContent = "Штампы";
      byId("place-current").textContent = "Вставить или обновить штамп";
      byId("fill-selected").className = "secondary";
      actions.append(byId("fill-selected"), byId("place-current"));
    } else {
      byId("editor-title").textContent = "Форматки";
      byId("include_stamp").parentElement.hidden = true;
      byId("frame-stamp-fields").append(byId("stamp-editor"));
      byId("main-fields").prepend(...["object", "title", "stage", "number", "total"].map(key => byId(key).parentElement));
      byId("fill-selected").hidden = true;
      byId("zoom-stamp").hidden = true;
      byId("place-current").textContent = "Рамка по размеру листа";
      byId("place-configured").textContent = "Вставить выбранный формат";
      actions.append(byId("place-configured"), byId("place-new"), byId("place-current"), byId("place-pdf"));
    }
    actions.hidden = false;
    byId("close-frame-dialog").addEventListener("click", closeFrameDialog);
    nativeHost?.postMessage({action: "tool-bridge-ready"});
  }
}

start().catch(error => message(error.message, true));
