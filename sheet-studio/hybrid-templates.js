"use strict";

// Use the same library, row mapping and undo history as the stamp editor.
const hybridTemplates = (() => {
  let host, rail, dialog, form, preferred, quickKey;
  let keys;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function button(label, className, action) {
    const node = element("button", className, label);
    node.type = "button";
    node.addEventListener("click", action);
    return node;
  }

  function available() {
    return state?.forms?.people?.[draft?.form]?.length > 0;
  }

  function locked() {
    return busy || readingStamp || canceling || window.hybridSheetsBusy?.();
  }

  function matches(set) {
    return set.rows.every((row, i) => {
      const current = draft.people[signatureRows()[i]];
      if (!set.full && row.role) return current.role === row.role;
      return keys.every(key => current[key] === row[key]);
    });
  }

  function activeSet(sets) {
    return sets.find(set => set.title === preferred && matches(set))
      || sets.find(set => set.full && matches(set)) || sets.find(matches);
  }

  function announce(text) {
    signatureNotice(text);
    const info = byId("hy-info");
    if (info) info.textContent = text;
  }

  function apply(set) {
    if (!available() || form !== draft.form || locked()) return;
    const sets = signatureSets();
    const index = sets.findIndex(item => JSON.stringify(item) === JSON.stringify(set));
    if (index < 0) {
      open();
      return;
    }
    preferred = set.title;
    dialog.close();
    // The existing listener matches repeated roles, then calls replacePeople and peopleChanged.
    refreshSignatureSets(preferred);
    byId("signature-set").selectedIndex = index;
    if (!matches(set)) byId("apply-signatures").click();
    announce("Выбран набор «" + preferred + "».");
    refresh();
  }

  function undo() {
    if (!available() || form !== draft.form || locked() || undoPeople?.length !== signatureRows().length) return;
    dialog.close();
    preferred = undefined;
    replacePeople(undoPeople, "Предыдущие строки восстановлены.", false);
    refreshSignatureSets();
    announce("Предыдущие строки восстановлены.");
    refresh();
  }

  function init() {
    keys = Object.keys(peopleFields);
    const current = byId("hy-templates");
    if (!current) return;
    if (current !== host) {
      host = current;
      quickKey = undefined;
      rail = element("div", "hyt-rail");
      rail.setAttribute("role", "group");
      rail.setAttribute("aria-label", "Быстрые наборы подписей");
      const add = button("Свой", "hyt-add", save);
      add.title = "Сохранить текущие подписи как новый набор";
      add.setAttribute("aria-label", "Сохранить свой набор подписей");
      const more = button("", "hyt-more", open);
      more.title = "Все наборы подписей";
      more.setAttribute("aria-label", more.title);
      [more, add].forEach(node => node.setAttribute("aria-haspopup", "dialog"));
      host.replaceChildren(element("span", "hyt-label", "Быстрые наборы"), rail, add, more);
      if (!dialog) {
        dialog = element("dialog");
        dialog.id = "hy-template-dialog";
        dialog.setAttribute("aria-labelledby", "hyt-heading");
        document.body.append(dialog);
        window.addEventListener("storage", event => {
          if (event.key !== signatureStorage && event.key !== null) return;
          loadSignatureSets();
          if (available()) refreshSignatureSets();
          refresh();
        });
      }
    }
    refresh();
  }

  function refresh() {
    if (!host) return;
    if (form !== draft?.form) {
      if (dialog.open) dialog.close();
      form = draft?.form;
      preferred = undefined;
    }
    if (!available()) {
      rail.replaceChildren();
      quickKey = undefined;
      return;
    }
    const sets = signatureSets();
    const active = activeSet(sets);
    const recent = sets.slice(positionSets.length).at(-1);
    const quick = new Set([sets[0], sets[3], sets[4], recent, active].filter(Boolean));
    const identity = JSON.stringify([...quick]);
    if (quickKey !== identity) {
      quickKey = identity;
      rail.replaceChildren(...[...quick].map(set => {
        const node = button(set.title, "hyt-chip", () => apply(set));
        if (sets.indexOf(set) >= positionSets.length) node.dataset.personal = "";
        node.title = set.title + "\n" + (set.rows.map(row => row.role).filter(Boolean).join(" · ") || "Пустые строки");
        return node;
      }));
    }
    Array.from(rail.children).forEach(node => {
      const selected = window.studioLanguage.original(node) === active?.title;
      const reveal = selected && node.getAttribute("aria-pressed") !== "true";
      node.setAttribute("aria-pressed", String(selected));
      if (reveal && rail.clientWidth) {
        const delta = node.getBoundingClientRect().left - rail.getBoundingClientRect().left;
        if (delta < 0) rail.scrollLeft += delta;
        else if (delta + node.offsetWidth > rail.clientWidth) rail.scrollLeft += delta + node.offsetWidth - rail.clientWidth;
      }
    });
  }

  function show(title, content, actions, focus) {
    const heading = element("h2", "", title);
    heading.id = "hyt-heading";
    const close = button("×", "hyt-close", () => dialog.close());
    close.setAttribute("aria-label", "Закрыть");
    const header = element("div", "hyt-header");
    header.append(heading, close);
    const footer = element("div", "hyt-actions");
    footer.append(...actions);
    const error = element("p", "hyt-error");
    error.setAttribute("role", "alert");
    dialog.replaceChildren(header, ...content, error, footer);
    if (!dialog.open) dialog.showModal();
    focus.focus();
    return error;
  }

  // Read again before writing. Keep entries for the other form sizes and unknown versions untouched.
  function store(change, error, title, note) {
    try {
      const raw = JSON.parse(localStorage.getItem(signatureStorage) ?? "[]");
      if (!Array.isArray(raw)) throw new TypeError();
      const reason = change(raw);
      if (reason) {
        error.textContent = reason;
        return false;
      }
      localStorage.setItem(signatureStorage, JSON.stringify(raw));
    } catch {
      error.textContent = "Не удалось изменить библиотеку. Проверь доступ к локальному хранилищу.";
      return false;
    }
    loadSignatureSets();
    preferred = title;
    refreshSignatureSets(title);
    announce(note);
    dialog.close();
    refresh();
    return true;
  }

  function save() {
    if (!host || !available() || locked()) return;
    const name = element("input");
    name.type = "text";
    name.maxLength = 40;
    name.placeholder = "Например, Моя группа ОВ";
    const label = element("label", "", "Название набора");
    label.append(name);
    const full = element("input");
    full.type = "checkbox";
    full.checked = true;
    const detail = element("label", "hyt-check");
    detail.append(full, "Включить фамилии, подписи и даты");
    const note = element("p", "hyt-hint", "Набор сохранится на этом компьютере для форм с " + signatureRows().length + " строками.");
    const submit = button("Сохранить", "hyt-primary", () => {
      const title = name.value.trim();
      const rows = signatureRows().map(i => full.checked ? {...draft.people[i]} : emptyPerson(draft.people[i].role));
      if (!title || title.length > 40 || /[\x00-\x1f\x7f]/.test(title)) {
        error.textContent = "Укажи название до 40 символов.";
      } else if (rows.some(row => keys.some(key => typeof row[key] !== "string"
          || row[key].length > peopleFields[key][1] || /[\x00-\x1f\x7f]/.test(row[key])))) {
        error.textContent = "Проверь длину полей и убери переносы строк в подписях.";
        return;
      } else if (store(raw => {
        const same = other => typeof other === "string" && other.trim().toLowerCase() === title.toLowerCase();
        if (positionSets.some(([other]) => same(other))
            || raw.some(item => item?.rows?.length === rows.length && same(item.title))) {
          return "Набор с таким названием уже есть. Укажи другое.";
        }
        raw.push({title, full: full.checked, rows});
      }, error, title, "Сохранён набор «" + title + "».")) return;
      name.focus();
    });
    name.addEventListener("keydown", event => {
      if (event.key === "Enter" && !event.isComposing) {
        event.preventDefault();
        submit.click();
      }
    });
    const error = show("Сохранить набор", [label, detail, note],
      [button("Отмена", "", () => dialog.close()), submit], name);
  }

  function confirmRemoval(set) {
    const cancel = button("Отмена", "", open);
    const remove = button("Удалить", "hyt-danger", () => {
      if (store(raw => {
        const index = raw.findIndex(item => JSON.stringify(item) === JSON.stringify(set));
        if (index < 0) return "Набор уже изменён. Открой список заново.";
        raw.splice(index, 1);
      }, error, "", "Удалён набор «" + set.title + "».")) open();
    });
    const error = show("Удалить набор?", [
      element("p", "", "Набор «" + set.title + "» исчезнет из библиотеки. Подписи в штампе сохранятся.")
    ], [cancel, remove], cancel);
  }

  function open() {
    if (!host || !available() || locked()) return;
    loadSignatureSets();
    refresh();
    const sets = signatureSets();
    const active = activeSet(sets);
    const chooser = element("select");
    chooser.setAttribute("aria-label", "Набор подписей");
    sets.forEach((set, i) => chooser.add(new Option((i < positionSets.length ? "" : "Мои · ") + set.title, String(i))));
    for (const opt of Array.from(chooser.options).slice(positionSets.length)) opt.dataset.personal = "";
    chooser.selectedIndex = Math.max(0, sets.indexOf(active));
    const preview = element("div", "hyt-preview");
    const hint = element("p", "hyt-hint");
    const selected = () => sets[chooser.selectedIndex];
    const remove = button("Удалить", "hyt-remove", () => confirmRemoval(selected()));
    const restore = button("Вернуть", "", undo);
    restore.disabled = undoPeople?.length !== signatureRows().length;
    restore.title = "Вернуть предыдущие строки";
    const update = () => {
      const set = selected();
      remove.hidden = chooser.selectedIndex < positionSets.length;
      preview.replaceChildren(...set.rows.map((row, i) => {
        const line = element("div", "hyt-preview-line");
        line.append(element("span", "", String(i + 1)), element("strong", "", row.role || "·"),
          element("span", "", [row.name, row.signature, row.date].filter(Boolean).join(" · ")));
        return line;
      }));
      hint.textContent = set.full ? "Заменятся должности, фамилии, подписи и даты."
        : set.rows.some(row => row.role) ? "Для совпадающих должностей сохранятся фамилии, подписи и даты."
          : "Очистятся все видимые строки подписей. Действие можно отменить.";
    };
    chooser.addEventListener("change", update);
    update();
    show("Наборы подписей", [chooser, preview, hint],
      [remove, restore, button("Сохранить свой", "", save), button("Применить", "hyt-primary", () => apply(selected()))], chooser);
  }

  return {init, refresh, open, save, undo};
})();

function initHybridTemplates() { hybridTemplates.init(); }
function refreshHybridTemplates() { hybridTemplates.refresh(); }
function openHybridTemplates() { hybridTemplates.open(); }
function saveHybridTemplate() { hybridTemplates.save(); }
function undoHybridTemplate() { hybridTemplates.undo(); }
