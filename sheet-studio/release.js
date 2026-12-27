"use strict";

window.openRelease = async function openRelease() {
  await window.studioLanguage?.initialized;
  if (document.getElementById("release-dialog")) return;
  const dialog = document.createElement("dialog");
  dialog.id = "release-dialog";
  dialog.setAttribute("aria-labelledby", "rel-title");
  dialog.innerHTML = [
    '<div class="rel-head"><div><h2 id="rel-title">Выпуск комплекта</h2><p id="rel-file" translate="no"></p></div>',
    '<button type="button" class="secondary" id="rel-refresh">Обновить</button>',
    '<button type="button" class="secondary" id="rel-close">Закрыть</button></div>',
    '<div id="rel-content"><div class="rel-tools">',
    '<label>Чертежи<select id="rel-scope"><option value="active">Текущий DWG</option><option value="all">Все открытые DWG</option></select></label>',
    '<label>Порядок<select id="rel-sort"><option value="layout">По вкладкам</option><option value="number">По номеру</option>',
    '<option value="name">По названию</option><option value="paper">По формату</option></select></label>',
    '<label class="rel-check"><input id="rel-problems" type="checkbox">Только с замечаниями</label>',
    '<strong id="rel-count"></strong></div>',
    '<div id="rel-scroll" tabindex="0" role="region" aria-label="Листы комплекта"><table class="rel-sheets"><thead><tr>',
    '<th scope="col"><input id="rel-all" type="checkbox" aria-label="Выбрать видимые листы"></th>',
    '<th scope="col">Лист</th><th scope="col">Наименование</th><th scope="col">Формат</th><th scope="col">Проверка</th>',
    '</tr></thead><tbody id="rel-rows"></tbody></table><p id="rel-empty" hidden>Нет подходящих листов</p></div>',
    '<div class="rel-modes" role="group" aria-label="Действия с комплектом">',
    '<button type="button" data-mode="print" aria-pressed="true">Печать в PDF</button>',
    '<button type="button" data-mode="excel" aria-pressed="false">Excel</button>',
    '<button type="button" data-mode="register" aria-pressed="false">Ведомость</button></div>',
    '<div class="rel-options" id="rel-print"><div class="rel-options-row">',
    '<select aria-label="Формат выпуска" id="rel-format"><option value="pdf">Один PDF с закладками</option>',
    '<option value="zip">Отдельные PDF в ZIP</option></select>',
    '<label class="rel-check"><input id="rel-changed" type="checkbox">Только изменённые</label>',
    '<button type="button" class="primary" id="rel-create">Подготовить PDF</button></div>',
    '<p id="rel-print-tip">Используются настройки печати каждого листа. До 100 листов и 96 МБ.</p></div>',
    '<div class="rel-options" id="rel-excel" hidden><div class="rel-options-row">',
    '<button type="button" class="secondary" id="rel-export">Скачать XLSX</button>',
    '<label class="rel-check"><input id="rel-skip" type="checkbox" checked>Пропускать пустые</label>',
    '<input type="file" id="rel-file-picker" aria-label="Открыть книгу" accept=".xlsx" hidden>',
    '<button type="button" class="primary" id="rel-import">Сравнить с Excel</button></div>',
    '<p>Только активный DWG. В книге редактируйте голубые ячейки. Перед записью появится список изменений.</p></div>',
    '<div class="rel-options" id="rel-register" hidden><div class="rel-options-row">',
    '<strong id="rel-location" translate="no"></strong><button type="button" class="primary" id="rel-plan">Проверить ведомость</button></div>',
    '<p>Все листы со штампами активного DWG в порядке вкладок. Примечания сохраняются по привязке к листу.</p></div></div>',
    '<div id="rel-review" hidden><h3 id="rel-heading" tabindex="-1"></h3><div id="rel-diff" role="region" aria-label="Изменения" tabindex="0"></div>',
    '<label class="rel-check" id="rel-clear-label" hidden><input id="rel-clear" type="checkbox">Подтверждаю очистку ячеек</label>',
    '<div class="rel-actions"><button type="button" class="secondary" id="rel-back">Назад</button>',
    '<button type="button" class="primary" id="rel-apply">Применить</button></div></div>',
    '<footer><p id="rel-result" role="status" aria-live="polite"></p>',
    '<button type="button" class="secondary" id="rel-stop" hidden>Остановить</button>',
    '<button type="button" class="secondary" id="rel-repeat" hidden>Скачать снова</button>',
    '<button type="button" class="primary" id="rel-accept" hidden>Отметить как выпущенные</button></footer>'
  ].join("");
  document.body.append(dialog);
  const el = key => dialog.querySelector("#rel-" + key);
  const tr = value => window.studioLanguage?.translate(value) || value;
  const request = (action, data) => api("/api/release/" + action, data);
  let current, rows = [], visible = [], selected = new Set(), busy = false, mode = "print";
  let plan, receipt, lastFocus, timer, job;
  const node = (tag, text, fixed=false) => {
    const value = document.createElement(tag);
    if (fixed) value.setAttribute("translate","no");
    if (text !== undefined) value.textContent = text;
    return value;
  };
  function say(message, error=false) {
    el("result").textContent = message;
    el("result").classList.toggle("rel-error", error);
  }
  function selectedRows() {
    return visible.filter(r => selected.has(r.id));
  }
  function base(list=selectedRows()) {
    return {all:el("scope").value === "all", document:current.document, layoutTarget:current.layoutTarget,
      sheets:list.map(({id,revision}) => ({id,revision}))};
  }
  function controls() {
    const marked = visible.filter(r => selected.has(r.id)).length;
    el("all").checked = !!marked && marked === visible.length;
    el("all").indeterminate = !!marked && marked < visible.length;
    const picked = selectedRows();
    const errors = picked.filter(r => r.errors.length).length;
    el("count").textContent = tr("Выбрано") + " " + picked.length + " / " + visible.length + (errors ? " · " + tr("С ошибками") + " " + errors : "");
    const waiting = !current || !picked.length;
    for (const item of dialog.querySelectorAll("button,select,input")) item.disabled = busy;
    el("stop").disabled = false;
    el("all").disabled = busy || !visible.length;
    el("create").disabled = busy || waiting || picked.some(r => !r.pdf) || picked.length > 100;
    const blockedExcel = busy || waiting || picked.some(r => r.document !== current?.document) || picked.length > 500;
    el("export").disabled = el("import").disabled = blockedExcel;
    el("plan").disabled = busy || !current;
    el("apply").disabled = busy || !plan || (!el("clear-label").hidden && !el("clear").checked);
    el("accept").hidden = el("repeat").hidden = !receipt;
    el("print-tip").textContent = picked.some(r => !r.pdf)
      ? "Снимите отметки с листов без PDF-плоттера или настройте их в AutoCAD."
      : el("changed").checked ? "Все выбранные листы пройдут печать. В файл попадут только изменения с подтверждённого выпуска."
      : "Используются настройки печати каждого листа. До 100 листов и 96 МБ.";
  }
  function sort() {
    const key = el("sort").value;
    const value = r => key === "number" ? r.fields.number : key === "paper" ? r.paper : r.fields.title || r.layout;
    rows = current?.rows.slice() || [];
    if (key !== "layout") {
      const collator = new Intl.Collator(undefined, {numeric:true, sensitivity:"base"});
      rows.sort((a,b) => !value(a) - !value(b) || collator.compare(value(a) || "",value(b) || ""));
    }
    visible = rows.filter(r => !el("problems").checked || r.errors.length || r.notes.length);
    el("empty").hidden = visible.length > 0;
    el("rows").replaceChildren(...visible.map(row => {
      const line = node("tr");
      const check = node("input");
      check.type = "checkbox";
      check.checked = selected.has(row.id);
      check.setAttribute("aria-label", row.drawing + " / " + row.layout);
      check.onchange = () => {
        if (check.checked) selected.add(row.id);
        else selected.delete(row.id);
        controls();
      };
      const box = node("td");
      box.append(check);
      const title = node("td");
      const link = node("button", row.fields.title || row.layout,true);
      link.type = "button";
      link.title = tr("Перейти на лист") + " · " + row.layout;
      link.onclick = () => run(async () => {
        await request("locate",base([row]));
        await load();
        say(tr("Текущий лист") + " · " + row.layout);
      });
      const sub = node("small", [row.drawing, row.layout, row.fields.code, row.fields.stage].filter(Boolean).join(" · "), true);
      title.append(link, sub);
      const review = node("td");
      for (const warning of [...row.errors,...row.notes]) {
        const note = node("span", warning);
        note.className = row.errors.includes(warning) ? "rel-error" : "rel-warning";
        review.append(note);
      }
      if (!review.childElementCount) review.append(node("span","Проверено"));
      const paper = node("td",row.paper || "?",true);
      if (row.width) paper.title = row.width + " × " + row.height + " mm · " + row.plotter;
      line.append(box, node("td",row.fields.number || "?",true), title, paper, review);
      return line;
    }));
    controls();
  }
  async function load(reset=false) {
    const data = await request("list", {all:el("scope").value === "all"});
    if (reset || !current || data.document !== current.document) {
      selected = new Set(data.rows.map(row => row.id));
    } else {
      selected = new Set(data.rows.filter(r => selected.has(r.id)).map(r => r.id));
    }
    current = data;
    el("file").textContent = data.drawing + " · " + data.layout;
    el("location").textContent = data.drawing + " / " + data.layout;
    sort();
    say(data.rows.length ? "Для перехода на лист нажмите на его название." : "Нет подходящих листов");
  }
  async function run(task, label="Проверяем листы…") {
    if (busy) return;
    busy = true;
    controls();
    say(label);
    try { await task(); }
    catch (error) { say(error.message,true); }
    finally { busy = false; controls(); }
  }
  function review(title, headers, lines, pending) {
    lastFocus = document.activeElement;
    plan = pending;
    const table = node("table");
    const head = table.createTHead().insertRow();
    for (const key of headers) {
      const th = node("th",key);
      th.scope = "col";
      head.append(th);
    }
    const body = table.createTBody();
    for (const line of lines) {
      const row = body.insertRow();
      for (const value of line) row.append(node("td",value || "·",true));
    }
    el("diff").replaceChildren(table);
    el("heading").textContent = title;
    el("content").hidden = true;
    el("review").hidden = false;
    el("clear").checked = false;
    el("clear-label").hidden = !pending?.clear;
    el("apply").hidden = !pending;
    el("apply").textContent = pending?.button || "Применить";
    el("heading").focus();
    say(pending?.note || "Изменений нет.");
  }
  function back() {
    plan = undefined;
    el("diff").replaceChildren();
    el("content").hidden = false;
    el("review").hidden = true;
    say("");
    controls();
    if (!busy) lastFocus?.focus();
  }
  async function binary(action, data) {
    const response = await fetch("/api/release/" + action,{method:"POST",
      headers:{"Content-Type":"application/json","X-Local-Token":localKey},body:JSON.stringify(data)});
    if (!response.ok) throw Error((await response.json()).error || tr("Действие не завершилось."));
    return {file:await response.blob(), count:Number(response.headers.get("X-Sheet-Count"))};
  }
  function download(blob, name) {
    const anchor = node("a");
    const url = URL.createObjectURL(blob);
    anchor.href = url;
    anchor.download = name;
    dialog.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  async function print() {
    const mode = el("format").value;
    const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2,"0")).join("");
    job = id;
    el("stop").hidden = false;
    const poll = async () => {
      try {
        const info = await request("progress",{job:id});
        if (job === id && !info.idle) {
          say(info.cancelled ? "Завершаем текущий лист…" : tr("Печать") + " " + Math.min(info.done+1,info.count) + " / " + info.count + "  " + info.layout);
        }
      } catch {}
      if (job === id) timer = setTimeout(poll,750);
    };
    timer = setTimeout(poll,500);
    try {
      const output = await binary("print",{...base(),mode,job:id,confirm:true,changed:el("changed").checked});
      if (!output.count) return say("После последнего выпуска изменений нет.");
      receipt = {...output,job:id,name:"CadStudio." + mode};
      download(output.file,receipt.name);
      say(tr("Листов") + " " + output.count + ". " + tr("Проверьте скачанный файл и подтвердите выпуск."));
    } finally {
      clearTimeout(timer);
      job = undefined;
      el("stop").hidden = true;
    }
  }
  el("stop").onclick = async () => {
    try { if (job) await request("cancel",{job}); }
    catch (error) { say(error.message,true); }
  };
  el("repeat").onclick = () => download(receipt.file,receipt.name);
  el("accept").onclick = () => run(async () => {
    const {count} = await request("accept",{job:receipt.job});
    receipt = undefined;
    say(tr("Выпущено листов") + " " + count);
  });
  el("create").onclick = () => {
    if (receipt && !window.confirm(tr("Предыдущий выпуск не подтверждён. Продолжить без сохранения отметки?"))) return;
    const picked = selectedRows();
    receipt = undefined;
    review(tr("Печать в PDF") + " · " + picked.length, ["Чертёж","Лист","Наименование","Формат","Проверка"],
      picked.map(r => [r.drawing,r.fields.number,r.fields.title || r.layout,r.paper,[...r.errors,...r.notes].map(t=>tr(t)).join(", ")]),
      {action:"print",button:"Начать печать",note:window.studioNano?
        "Не переключайте листы. Чтобы не открывать каждую страницу, в свойствах PDF-принтера nanoCAD выберите «После печати» и «Ничего не делать».":
        "Во время печати не переключайте листы и чертежи в AutoCAD."});
    controls();
  };
  el("export").onclick = () => run(async () => {
    download((await binary("export",base())).file,"CadStudio.xlsx");
    say("Книга подготовлена. Сохраните изменения в XLSX и выберите сравнение.");
  });
  el("import").onclick = () => el("file-picker").click();
  el("file-picker").onchange = () => {
    const file = el("file-picker").files[0];
    el("file-picker").value = "";
    if (!file) return;
    void run(async () => {
      if (!/\.xlsx$/i.test(file.name) || file.size > 2500000) throw Error("Выберите XLSX размером до 2,5 МБ.");
      const encoded = await new Promise((resolve,reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(",")[1]);
        reader.onerror = () => reject(Error(tr("Не удалось прочитать файл.")));
        reader.readAsDataURL(file);
      });
      const raw = {...base(),file:encoded,skipEmpty:el("skip").checked};
      const {changes,review:signature} = await request("preview",raw);
      if (!changes.length) return say("Изменений нет.");
      review("Excel · " + tr("Изменения") + " " + changes.length, ["Лист","Поле","Было","Стало"],
        changes.map(c => [c.layout,tr(c.field),c.old,c.new]),{action:"import",raw:{...raw,review:signature},
          note:"Изменения будут внесены в активный чертёж одной группой отмены.",
          button:"Применить к штампам",clear:changes.some(c=>!c.new.trim())});
    });
  };
  el("plan").onclick = () => run(async () => {
    const raw = base([]);
    const result = await request("register-preview",raw);
    const before = new Map(result.previous.map(r => [r.handle,r]));
    const lines = result.rows.map(r => [r.number,r.name,before.get(r.handle)?.name || "",r.note]);
    const now = new Set(result.rows.map(r => r.handle));
    for (const r of result.previous) if (!now.has(r.handle)) lines.push(["",tr("Удаление строки"),r.name,r.note]);
    review(tr("Ведомость") + " · " + current.layout,["Лист","Наименование","Было","Примечание"],lines,
      result.changed ? {action:"register",raw:{...raw,review:result.review},
        note:result.table ? "Связанная таблица будет создана заново на прежнем месте. Оформление будет стандартным." : "Таблица будет добавлена над штампом на текущем листе.",
        button:result.table ? "Обновить ведомость" : "Вставить ведомость"} : null);
  });
  el("clear").onchange = controls;
  el("back").onclick = back;
  el("apply").onclick = () => run(async () => {
    const next = plan;
    if (next.action === "print") {
      back();
      return print();
    }
    await request(next.action,{...next.raw,clear:el("clear").checked,confirm:true});
    back();
    await load();
    say("Готово. Проверьте результат в AutoCAD перед сохранением DWG.");
  },"Выполняем операцию…");
  el("all").onchange = () => {
    for (const r of visible) el("all").checked ? selected.add(r.id) : selected.delete(r.id);
    sort();
  };
  el("scope").onchange = () => {
    current = undefined;
    sort();
    void run(()=>load(true));
  };
  el("refresh").onclick = () => { back(); void run(()=>load()); };
  el("sort").onchange = el("problems").onchange = sort;
  el("changed").onchange = controls;
  for (const button of dialog.querySelectorAll("[data-mode]")) {
    button.onclick = () => {
      mode = button.dataset.mode;
      for (const option of dialog.querySelectorAll("[data-mode]")) {
        const active = option.dataset.mode === mode;
        option.setAttribute("aria-pressed",String(active));
        el(option.dataset.mode).hidden = !active;
      }
    };
  }
  function close() {
    if (busy) return;
    if (!el("review").hidden) return back();
    if (window.releaseCanClose()) dialog.close();
  }
  window.releaseCanClose = () => {
    if (busy) {
      say("Дождись завершения текущего действия в AutoCAD.",true);
      return false;
    }
    return !receipt || window.confirm(tr("Предыдущий выпуск не подтверждён. Продолжить без сохранения отметки?"));
  };
  el("close").onclick = close;
  dialog.oncancel = event => { event.preventDefault(); close(); };
  dialog.onclose = () => {
    delete window.releaseCanClose;
    dialog.remove();
    if (nativeHost && dialogMode) nativeHost.postMessage({action:"close-tool"});
    else if (dialogMode) location.assign("/?compact=1");
  };
  dialog.showModal();
  if (dialogMode && nativeHost) nativeHost.postMessage({action:"tool-bridge-ready"});
  await run(()=>load(true));
};
