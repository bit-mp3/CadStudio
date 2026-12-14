"use strict";

// Sheet selection is local to this editor. Never reuse selections from the numbering dialog.
(() => {
  const fields = {
    code: "Обозначение", object: "Объект", section: "Здание или сооружение",
    organization: "Организация", stage: "Стадия",
  };
  const peopleKeys = ["role", "name", "signature", "date"];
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
          <div class="hs-required">Подписи <span id="hs-form"></span></div>
        </div>
        <div class="hs-note" id="hs-note"></div>
      </div>
      <div class="hs-actions">
        <div id="hs-status" role="status" aria-live="polite" aria-atomic="true"></div>
        <button id="hs-apply" type="button" disabled>Применить к листам</button>
      </div>
      <dialog id="hs-review" aria-labelledby="hs-question" aria-describedby="hs-warning">
        <h2 id="hs-question"></h2>
        <div id="hs-review-body"></div>
        <p id="hs-warning">Пустые ячейки заменят прежние значения. Названия и номера листов сохранятся.</p>
        <div class="hs-review-actions">
          <button type="button" id="hs-back" autofocus>Отмена</button>
          <button type="button" id="hs-confirm">Заменить</button>
        </div>
      </dialog>`;
    const list = byId("hs-list"), all = byId("hs-all"), apply = byId("hs-apply");
    const refresh = byId("hs-refresh"), close = byId("hs-close"), status = byId("hs-status");
    const review = byId("hs-review"), checkboxes = new Map(), extra = new Map();
    const overlay = matchMedia("(max-width: 780px)");
    let data, controller, planned;
    const externalBusy = () => busy || readingStamp || canceling;
    const stale = () => Boolean(data && cad?.document && cad.document !== data.target);
    const signatureSlots = form => state?.forms?.people?.[form] || [];
    const selected = () => (data?.rows || []).filter(r => checkboxes.get(r.handle)?.checked);
    const selectedFields = () => Array.from(extra).filter(([, box]) => box.checked).map(([key]) => key);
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
    for (const [key, title] of Object.entries(fields)) {
      const box = checkbox(byId("hs-fields"), title);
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
      const sourceKeys = state?.forms?.fields?.[draft?.form] || [];
      let limited = false;
      for (const [key, box] of extra) {
        const visible = sourceKeys.includes(key) && Boolean(sourceOK());
        const compatible = rows.every(row => row.bulkFields.includes(key));
        const value = clean(draft?.fields?.[key]);
        const reason = !compatible ? "Нет на всех выбранных листах" : !value ? "Поле не заполнено" : "";
        box.parentElement.hidden = !visible;
        if (!visible || reason) box.checked = false;
        box.disabled = !ready || !visible || Boolean(reason);
        box.parentElement.title = reason || value;
        if (visible && !compatible) limited = true;
      }
      const hint = byId("hs-note");
      if (stale()) hint.textContent = "Чертёж сменился. Обновите список листов.";
      else if (count > 500) hint.textContent = "За один раз можно обновить до 500 листов.";
      else if (!sourceOK()) hint.textContent = "Для подписей выберите форму 3, 4 или 5.";
      else if (limited) hint.textContent = "Доступны заполненные поля, общие для всех выбранных форм.";
      else hint.textContent = "Названия и номера листов сохранятся.";
      apply.disabled = !ready || !count || count > 500 || externalBusy();
      apply.textContent = writing ? "Запись в AutoCAD…" : count ? `Применить ${targetText(count)}` : "Применить к листам";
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
        if (!same) for (const box of extra.values()) box.checked = false;
        data = next;
        paintRows(keep);
        if (!data.rows.length) announce("В чертеже пока нет листов.");
        else if (!data.rows.some(r => typeof r.editable === "boolean")) announce("Для массовой записи нужен перезапуск службы «Листы и штампы».", true);
        else if (!data.rows.some(readable)) announce("Добавьте на лист штамп формы 3, 4 или 5.");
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

    function snapshot() {
      const rows = selected(), keys = selectedFields();
      if (!data || !rows.length || rows.length > 500 || !sourceOK() || stale() || externalBusy() || controller
          || rows.some(row => !readable(row) || keys.some(key => !row.bulkFields.includes(key)))) {
        throw new Error("Проверьте форму штампа и выбор листов.");
      }
      const populated = signatureSlots(draft.form).filter(i => peopleKeys.some(key => clean(draft.people?.[i]?.[key])));
      if (!Array.isArray(draft.people) || draft.people.length !== 6
          || rows.some(row => !populated.some(i => signatureSlots(row.form).includes(i)))) {
        throw new Error("Заполните хотя бы одну строку подписей, общую для выбранных форм.");
      }
      const request = {document: data.target, handles: rows.map(r => r.handle),
        stamp: JSON.parse(JSON.stringify(draft)), fields: keys};
      if (data.rows.some(r => r.stampHandle)) {
        if (rows.some(r => !r.stampHandle)) throw new Error("Обновите список штампов и выберите листы заново.");
        request.targets = Object.fromEntries(rows.map(r => [r.handle, {form: r.form, stampHandle: r.stampHandle}]));
      }
      return request;
    }

    function preview() {
      if (writing || review.open) return;
      try {
        planned = snapshot();
        const rows = selected(), stamp = planned.stamp;
        byId("hs-question").textContent = `Применить изменения ${targetText(rows.length)}?`;
        const body = byId("hs-review-body");
        body.replaceChildren(node("strong", data.drawing));
        const targets = node("ul");
        for (const row of rows) targets.append(node("li", `${row.layout} (форма ${row.form})`));
        body.append(targets, node("strong", "Подписи из текущего штампа"));
        const people = node("ol");
        for (const i of signatureSlots(stamp.form)) {
          if (!rows.some(row => signatureSlots(row.form).includes(i))) continue;
          const value = peopleKeys.map(key => clean(stamp.people[i][key])).filter(Boolean).join(", ");
          people.append(node("li", value || "Очистить строку"));
        }
        body.append(people);
        if (rows.some(row => (row.form === 5) !== (stamp.form === 5))) {
          body.append(node("p", "На листах с другой формой обновятся только общие строки подписей."));
        }
        for (const key of planned.fields) body.append(node("div", `${fields[key]}  ·  ${clean(stamp.fields[key])}`));
        review.showModal();
      } catch (error) {
        planned = undefined;
        announce(error.message, true);
      }
    }

    function setWriting(value) {
      writing = value;
      update();
      document.dispatchEvent(new CustomEvent("hybridbusy", {detail: {busy: value}}));
    }
    async function submit() {
      if (!review.open || !planned || writing) return;
      const request = planned;
      review.close();
      planned = undefined;
      setWriting(true);
      announce("Обновляем штампы…");
      try {
        await flush();
        if (JSON.stringify(request) !== JSON.stringify(snapshot())) {
          throw new Error("Параметры изменились. Проверьте их ещё раз.");
        }
        const result = await api("/api/book/people", request);
        const returned = new Set(result?.handles);
        if (result?.count !== request.handles.length || returned.size !== request.handles.length
            || !request.handles.every(handle => returned.has(handle))) {
          throw new Error("Нет подтверждения для всех листов. Проверьте штампы в AutoCAD.");
        }
        for (const box of checkboxes.values()) box.checked = false;
        for (const box of extra.values()) box.checked = false;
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
    byId("hs-confirm").addEventListener("click", submit);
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
