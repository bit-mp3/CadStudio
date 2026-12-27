"use strict";

// Sheet selection is local to this editor. Never reuse selections from the numbering dialog.
(() => {
  const fields = {
    code: "Обозначение", object: "Объект", section: "Здание или сооружение",
    organization: "Организация", stage: "Стадия",
  };
  const people = {role:"Должность", name:"Фамилия", signature:"Подпись", date:"Дата"};
  const singular = n => n % 10 === 1 && n % 100 !== 11;
  const targetText = n => `к ${n} ${singular(n) ? "листу" : "листам"}`;
  const clean = value => String(value ?? "").replaceAll("\\P", " ").trim();
  const node = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  };
  let writing = false;
  window.hybridSheetsBusy = () => writing;

  window.initHybridSheets = () => {
    const root = byId("hybrid"), side = byId("hs-side"), toggle = byId("hs-toggle");
    if (!root || !side || !toggle || side.dataset.initialized) return;
    side.dataset.initialized = "true";
    side.setAttribute("aria-label", "Обновление штампов на листах");
    toggle.setAttribute("aria-expanded", "false");
    // Static chrome only. All drawing names, labels and values use textContent.
    side.innerHTML = `
      <div class="hs-head">
        <strong>Листы чертежа</strong>
        <button id="hs-refresh" type="button" aria-label="Обновить список листов" title="Обновить список листов">
          <svg width="16" height="16" viewBox="0 0 20 20" aria-hidden="true"><path d="M17 3v5h-5M17 8a7 7 0 1 0-.3 5"/></svg>
        </button>
        <button id="hs-close" type="button" aria-label="Свернуть листы" title="Свернуть листы">
          <svg width="16" height="16" viewBox="0 0 20 20" aria-hidden="true"><path d="M5 5l10 10M5 15 15 5"/></svg>
        </button>
      </div>
      <div id="hs-drawing"></div>
      <div class="hs-body">
        <label class="hs-all"><input type="checkbox" id="hs-all">Все доступные <span id="hs-count"></span></label>
        <div id="hs-list" role="group" aria-label="Листы для обновления"></div>
        <div id="hs-fields" role="group" aria-labelledby="hs-fields-title">
          <strong id="hs-fields-title">Что заменить</strong>
          <div id="hs-columns"></div>
          <label class="hs-skip"><input type="checkbox" id="hs-skip" checked>Пропускать пустые значения</label>
          <strong class="hs-shared">Общие поля <span id="hs-form"></span></strong>
          <div id="hs-common"></div>
          <div class="hs-note" id="hs-note"></div>
        </div>
      </div>
      <div class="hs-actions">
        <div id="hs-status" role="status" aria-live="polite" aria-atomic="true"></div>
        <button id="hs-apply" type="button" disabled>Применить к листам</button>
      </div>
      <dialog id="hs-review" aria-labelledby="hs-question" aria-describedby="hs-warning">
        <h2 id="hs-question"></h2>
        <div id="hs-review-body" tabindex="0"></div>
        <label id="hs-warning" hidden><input type="checkbox" id="hs-allow-clear"><span>Подтверждаю очистку ячеек</span><strong id="hs-clears"></strong></label>
        <div class="hs-review-actions">
          <button type="button" id="hs-back" autofocus>Отмена</button>
          <button type="button" id="hs-confirm">Заменить</button>
        </div>
      </dialog>`;
    const list = byId("hs-list"), all = byId("hs-all"), apply = byId("hs-apply");
    const refresh = byId("hs-refresh"), close = byId("hs-close"), status = byId("hs-status");
    const review = byId("hs-review"), checkboxes = new Map(), extra = new Map();
    const columns = new Map(), skip = byId("hs-skip"), allowClear = byId("hs-allow-clear");
    const confirm = byId("hs-confirm");
    const overlay = matchMedia("(max-width: 780px)");
    let data, controller, planned;
    const externalBusy = () => busy || readingStamp || canceling;
    const stale = () => Boolean(data && cad?.document && cad.document !== data.target);
    const signatureSlots = form => state?.forms?.people?.[form] || [];
    const selected = () => (data?.rows || []).filter(r => checkboxes.get(r.handle)?.checked);
    const selectedFields = () => Array.from(extra).filter(([, box]) => box.checked).map(([key]) => key);
    const selectedColumns = () => Array.from(columns).filter(([, box]) => box.checked).map(([key]) => key);
    const announce = (text = "", error = false) => {
      status.classList.toggle("hs-error", error);
      status.textContent = text;
    };
    const label = row => {
      const title = clean(row.name);
      return (row.number ? `№ ${row.number}  ` : "") + (title || row.layout);
    };
    const readable = row => row.editable === true && [3, 4, 5, 7, 8].includes(row.form)
      && Array.isArray(row.bulkFields);
    const sourceOK = () => [3, 4, 5, 7, 8].includes(draft?.form) && signatureSlots(draft.form).length;
    function checkbox(parent, text) {
      const item = node("label"), box = node("input");
      box.type = "checkbox";
      item.append(box, node("span", text));
      parent.append(item);
      return box;
    }
    for (const [key, title] of Object.entries(people)) {
      const box = checkbox(byId("hs-columns"), title);
      box.value = key;
      box.checked = key === "name";
      columns.set(key, box);
    }
    for (const [key, title] of Object.entries(fields)) {
      const box = checkbox(byId("hs-common"), title);
      box.value = key;
      extra.set(key, box);
    }

    function paintRows(previous) {
      const fragment = document.createDocumentFragment();
      checkboxes.clear();
      for (const row of data?.rows || []) {
        const box = checkbox(fragment, "");
        const info = box.nextElementSibling;
        const line = label(row);
        const hint = readable(row) ? [clean(row.name) !== row.layout && row.layout, `Форма ${row.form}`]
          .filter(Boolean).join("  /  ") : row.reason || "Нет совместимого штампа";
        info.append(node("span", line), node("small", hint));
        box.parentElement.title = `${line}\n${hint}`;
        box.parentElement.classList.toggle("hs-unavailable", !readable(row));
        box.value = row.handle;
        box.checked = readable(row) && previous.has(row.handle);
        checkboxes.set(row.handle, box);
      }
      list.replaceChildren(fragment);
      const caption = data?.drawing || "";
      byId("hs-drawing").textContent = caption;
      byId("hs-drawing").title = caption;
    }

    function update() {
      const rows = selected();
      const lock = writing || Boolean(controller);
      const ready = Boolean(sourceOK()) && !stale() && !lock;
      const available = (data?.rows || []).filter(readable);
      const count = rows.length;
      toggle.disabled = close.disabled = writing;
      refresh.disabled = lock || externalBusy();
      all.disabled = !ready || !available.length;
      all.checked = count > 0 && count === available.length;
      all.indeterminate = count > 0 && count < available.length;
      byId("hs-count").textContent = `${count} / ${available.length}`;
      for (const row of data?.rows || []) checkboxes.get(row.handle).disabled = !ready || !readable(row);
      byId("hs-form").textContent = draft ? `Форма ${draft.form}` : "";
      for (const box of columns.values()) box.disabled = !ready;
      skip.disabled = !ready;
      const sourceKeys = state?.forms?.fields?.[draft?.form] || [];
      let limited = false;
      for (const [key, box] of extra) {
        const visible = sourceKeys.includes(key) && Boolean(sourceOK());
        const compatible = rows.every(row => row.bulkFields.includes(key));
        const value = clean(draft?.fields?.[key]);
        const reason = !compatible ? "Нет на всех выбранных листах" : !value && skip.checked ? "Поле не заполнено" : "";
        box.parentElement.hidden = !visible;
        if (!visible || reason) box.checked = false;
        box.disabled = !ready || !visible || Boolean(reason);
        box.parentElement.title = reason || value;
        if (visible && !compatible) limited = true;
      }
      const hint = byId("hs-note");
      if (stale()) hint.textContent = "Чертёж сменился. Обновите список листов.";
      else if (count > 500) hint.textContent = "За один раз можно обновить до 500 листов.";
      else if (!sourceOK()) hint.textContent = "Выберите форму 3, 4, 5, 7 или 8.";
      else if (!skip.checked) hint.textContent = "Пустые ячейки заменят прежние значения. Названия и номера листов сохранятся.";
      else if (limited) hint.textContent = "Доступны заполненные поля, общие для всех выбранных форм.";
      else hint.textContent = "Названия и номера листов сохранятся.";
      hint.classList.toggle("hs-alert", !skip.checked);
      apply.disabled = !ready || !count || count > 500 || externalBusy() || !(selectedColumns().length || selectedFields().length);
      apply.textContent = writing ? "Подождите…" : "Проверить изменения";
    }

    async function load() {
      if (writing || controller || side.hidden) return;
      const request = controller = new AbortController();
      announce("Загружаем листы…");
      list.setAttribute("aria-busy", "true");
      update();
      try {
        const next = await api("/api/book", undefined, request.signal);
        if (controller !== request) return;
        if (!next?.target || !Array.isArray(next.rows) || next.rows.some(r => !r?.handle)
            || new Set(next.rows.map(r => r.handle)).size !== next.rows.length) {
          throw new Error("Список листов неполный. Обновите его.");
        }
        const same = data?.target === next.target;
        const previous = new Map(same ? selected().map(r => [r.handle, r]) : []);
        const keep = new Set(next.rows.filter(r => {
          const old = previous.get(r.handle);
          return old && old.form === r.form && old.stampHandle === r.stampHandle;
        }).map(r => r.handle));
        if (!same) resetColumns();
        data = next;
        paintRows(keep);
        if (!data.rows.length) announce("В чертеже пока нет листов.");
        else if (!data.rows.some(r => typeof r.editable === "boolean")) announce("Для массовой записи нужен перезапуск службы «Листы и штампы».", true);
        else if (!data.rows.some(readable)) announce("Выберите форму 3, 4, 5, 7 или 8.");
        else announce();
      } catch (error) {
        if (controller !== request) return;
        data = undefined;
        paintRows(new Set());
        announce(error.code === "cad_busy" ? "Завершите команду в AutoCAD и обновите список." : error.message, true);
      } finally {
        if (controller === request) {
          controller = undefined;
          list.removeAttribute("aria-busy");
          update();
        }
      }
    }

    function resetColumns() {
      for (const box of extra.values()) box.checked = false;
      for (const [key, box] of columns) box.checked = key === "name";
      skip.checked = true;
    }
    function snapshot() {
      const rows = selected(), keys = selectedFields();
      if (!data || !rows.length || rows.length > 500 || !sourceOK() || stale() || externalBusy() || controller
          || rows.some(row => !readable(row) || keys.some(key => !row.bulkFields.includes(key)))) {
        throw new Error("Проверьте форму штампа и выбор листов.");
      }
      const chosen = selectedColumns();
      if (!chosen.length && !keys.length) throw new Error("Выберите графы для замены.");
      const request = {document: data.target, handles: rows.map(r => r.handle),
        stamp: JSON.parse(JSON.stringify(draft)), fields: keys, columns: chosen, skipEmpty: skip.checked};
      if (data.rows.some(r => r.stampHandle)) {
        if (rows.some(r => !r.stampHandle)) throw new Error("Обновите список штампов и выберите листы заново.");
        request.targets = Object.fromEntries(rows.map(r => [r.handle, {form: r.form, stampHandle: r.stampHandle}]));
      }
      return request;
    }

    // Keep literal drawing data separate from translatable interface strings.
    function literal(tag, text) {
      const item = node(tag, text);
      item.translate = false;
      item.dir = "auto";
      return item;
    }
    function comparison(sheet) {
      const table = node("table");
      table.append(literal("caption", sheet.layout));
      const head = table.createTHead().insertRow();
      for (const title of ["Графа", "Было", "Станет"]) head.append(node("th", title));
      const body = table.createTBody();
      for (const change of sheet.changes) {
        const tr = body.insertRow(), key = change.key;
        const label = node("th", people[key] || fields[key]);
        label.scope = "row";
        if (change.index != null) label.append(literal("small", ` № ${change.index + 1}`));
        tr.append(label, change.old ? literal("td", clean(change.old)) : node("td", "Пусто", "hs-empty"),
          change.new ? literal("td", clean(change.new)) : node("td", "Очистить", "hs-clear"));
      }
      return table;
    }
    async function preview() {
      if (writing || review.open || controller) return;
      setWriting(true);
      announce("Проверяем штампы…");
      try {
        await flush();
        const request = snapshot();
        const result = await api("/api/book/people/preview", request);
        if (JSON.stringify(request) !== JSON.stringify(snapshot())) throw new Error("Параметры изменились. Проверьте их ещё раз.");
        if (!result.review || result.sheets?.length !== request.handles.length
            || result.sheets.some((s, i) => s.handle !== request.handles[i] || !Array.isArray(s.changes))) {
          throw new Error("Список листов неполный. Обновите его.");
        }
        const changed = result.sheets.filter(s => s.changes.length);
        if (!changed.length) return announce("Нет изменений в выбранных графах.");
        const clears = changed.reduce((n, s) => n + s.changes.filter(c => !c.new).length, 0);
        planned = {request, review: result.review, clears};
        byId("hs-question").textContent = `Применить изменения ${targetText(changed.length)}?`;
        const body = byId("hs-review-body");
        body.replaceChildren(literal("strong", data.drawing));
        let next = 0;
        const more = node("button", "Показать ещё");
        more.type = "button";
        more.onclick = () => {
          const batch = changed.slice(next, next + 20);
          more.before(...batch.map(comparison));
          next += batch.length;
          more.hidden = next === changed.length;
        };
        body.append(more);
        more.onclick();
        byId("hs-warning").hidden = !clears;
        byId("hs-clears").textContent = String(clears);
        allowClear.checked = false;
        confirm.disabled = Boolean(clears);
        announce();
        review.showModal();
        body.scrollTop = 0;
      } catch (error) {
        planned = undefined;
        announce(error.message, true);
      } finally {
        setWriting(false);
      }
    }

    function setWriting(value) {
      writing = value;
      update();
      document.dispatchEvent(new CustomEvent("hybridbusy", {detail: {busy: value}}));
    }
    async function submit() {
      if (!review.open || !planned || writing) return;
      if (planned.clears && !allowClear.checked) return;
      const {request, review: digest} = planned;
      review.close();
      planned = undefined;
      setWriting(true);
      announce("Обновляем штампы…");
      try {
        await flush();
        if (JSON.stringify(request) !== JSON.stringify(snapshot())) {
          throw new Error("Параметры изменились. Проверьте их ещё раз.");
        }
        const result = await api("/api/book/people", {...request, review: digest});
        const returned = new Set(result?.handles);
        if (result?.count !== request.handles.length || returned.size !== request.handles.length
            || !request.handles.every(handle => returned.has(handle))) {
          throw new Error("Нет подтверждения для всех листов. Проверьте штампы в AutoCAD.");
        }
        for (const box of checkboxes.values()) box.checked = false;
        resetColumns();
        const changed = result.changed;
        if (changed === 0) announce("Все выбранные штампы уже совпадают. Запись не потребовалась.");
        else if (Number.isInteger(changed) && changed > 0 && changed <= result.count) {
          announce(`Обновлено штампов ${changed} из ${result.count}`);
        } else announce(`Обновлено или уже совпадало · ${result.count}`);
      } catch (error) {
        announce(error.code === "cad_busy" ? "Завершите команду в AutoCAD и повторите запись." : error.message, true);
      } finally {
        setWriting(false);
      }
    }

    function open(value, returnFocus = true) {
      if (writing || review.open) return;
      toggle.setAttribute("aria-expanded", String(value));
      root.classList.toggle("hs-open", value);
      side.hidden = !value;
      if (value) {
        close.focus({preventScroll: true});
        load();
      } else {
        controller?.abort();
        controller = undefined;
        list.removeAttribute("aria-busy");
        if (returnFocus) toggle.focus({preventScroll: true});
      }
    }
    toggle.addEventListener("click", () => open(side.hidden));
    close.addEventListener("click", () => open(false));
    refresh.addEventListener("click", load);
    all.addEventListener("change", () => {
      for (const box of checkboxes.values()) if (!box.disabled) box.checked = all.checked;
    });
    side.addEventListener("change", () => { announce(); update(); });
    apply.addEventListener("click", preview);
    byId("hs-back").addEventListener("click", () => review.close());
    confirm.addEventListener("click", submit);
    allowClear.addEventListener("change", () => { confirm.disabled = !allowClear.checked; });
    review.addEventListener("close", () => { planned = undefined; });
    document.addEventListener("hybridchange", () => {
      if (side.hidden || writing) return;
      update();
    });
    root.addEventListener("keydown", event => {
      if (event.key === "Escape" && !side.hidden && !review.open && !writing) {
        event.preventDefault();
        event.stopPropagation();
        open(false);
      }
    }, true);
    root.addEventListener("focusin", event => {
      if (overlay.matches && !side.hidden && !side.contains(event.target) && !toggle.contains(event.target)) {
        open(false, false);
      }
    });
  };
})();
