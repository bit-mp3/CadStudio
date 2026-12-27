"use strict";

window.openRoomArea = function openRoomArea() {
  const root = document.getElementById("room-root");
  if (!root || root.querySelector("#room-read")) return;
  root.innerHTML = `
    <header>
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
           stroke-width="1.6" stroke-linejoin="round" aria-hidden="true">
        <path d="M3 3h18v11h-7v7H3zM6 6h12v5h-7v7H6z"/>
      </svg>
      <h1>Площадь комнаты</h1><span id="room-drawing"></span>
      <button id="room-close" aria-label="Закрыть окно">×</button>
    </header>
    <div id="room-body">
      <fieldset id="room-options" aria-label="Расчёт и подпись">
        <div class="room-controls">
          <label>Выделено в модели
            <select id="room-mode">
              <option value="inside">Внутренний контур</option>
              <option value="axes">Оси стен</option>
              <option hidden disabled value="pair">Оба контура</option>
            </select>
          </label>
          <label id="room-width-label">Толщина стен, мм
            <input id="room-thickness" placeholder="Например, 200…" inputmode="decimal" autocomplete="off"
                   aria-describedby="room-guide" maxlength="12">
          </label>
          <p id="room-pair-info" hidden>Обмер двух контуров</p>
        </div>
        <div id="room-width-options">
          <label class="room-check"><input type="checkbox" id="room-heat">Теплопотери</label>
          <label class="room-check"><input type="checkbox" id="room-vary">По стенам</label>
          <span id="room-guide">От грани стены до оси берётся половина толщины.</span>
        </div>
        <div id="room-edges" hidden></div>
        <div id="room-faces" hidden>
          <span id="room-facade-note">Наружные стены</span>
          <div id="room-facades" role="group" aria-labelledby="room-facade-note"></div>
          <small id="room-rule"></small>
          <button type="button" class="secondary" id="room-heating" disabled>Теплопотери и радиаторы</button>
        </div>
        <p id="room-scale" hidden>В DWG единицы не заданы. Размеры считаются в мм.</p>
        <div id="room-canvas">
          <svg id="room-preview" role="img" aria-label="Контуры комнаты и место подписи" hidden></svg>
          <p id="room-empty">Выдели в модели границу комнаты, четыре оси или два вложенных контура.</p>
          <div class="room-results">
            <div><span class="room-key">В чистоте</span>
              <strong id="room-inside"></strong><small id="room-inside-source"></small></div>
            <div><span class="room-key">По осям</span>
              <strong id="room-axes"></strong><small id="room-axes-source"></small></div>
            <div id="room-thermal-card" hidden><span class="room-key">Теплопотери</span>
              <strong id="room-thermal"></strong><small id="room-thermal-source"></small></div>
          </div>
        </div>
        <div class="room-labels">
          <label>Подпись
            <select id="room-target">
              <option value="inside">В чистоте</option>
              <option value="axes">По осям</option>
              <option value="both">Обе площади</option>
              <option value="thermal" hidden disabled>Теплопотери</option>
              <option value="heatPair" hidden disabled>В чистоте + теплопотери</option>
            </select>
          </label>
          <label>Высота, мм<input id="room-height" inputmode="decimal" autocomplete="off" value="125" maxlength="10"></label>
          <label>Знаков<select id="room-digits"><option>0</option><option>1</option><option selected>2</option><option>3</option></select></label>
        </div>
        <div class="room-checks">
          <label class="room-check"><input type="checkbox" id="room-underline" checked>Подчеркнуть</label>
          <label class="room-check"><input type="checkbox" id="room-units" checked>Добавить м²</label>
        </div>
      </fieldset>
    </div>
    <p id="room-status" role="status" aria-live="polite" aria-atomic="true"></p>
    <footer>
      <button id="room-cancel">Снять команду</button>
      <button class="secondary" id="room-read">Считать контур</button>
      <button class="primary" id="room-insert" disabled>Поставить</button>
    </footer>`;

  const el = key => document.getElementById("room-" + key);
  window.studioNano?.mount(el("body"),()=>read());
  for (const field of root.querySelectorAll("input,select")) {
    field.name = field.id;
    field.autocomplete = "off";
  }
  const svg = el("preview");
  const prompt = "Выдели границу комнаты, четыре оси или оба контура. Если в плане есть чистовые границы, можно выбрать номер комнаты.";
  let base, ready, timer, serial = 0, busy = false, placed = false, calculating = false;
  let activeEdge = -1;
  const status = window.roomStatus = (message, error = false) => {
    el("status").classList.toggle("room-error", error);
    el("status").textContent = message;
  };
  function sync() {
    el("insert").disabled = busy || placed || !ready;
    el("heating").disabled = busy || placed || !ready || ready.mode==="pair";
    for (const id of ["cancel", "read", "close"]) el(id).disabled = busy;
    el("options").disabled = busy || placed || !base;
    el("canvas").setAttribute("aria-busy", String(busy || calculating));
  }
  function clear(message) {
    svg.replaceChildren();
    svg.setAttribute("hidden", "");
    el("empty").hidden = false;
    el("empty").textContent = message;
    for (const key of ["inside", "axes","thermal"]) {
      el(key).textContent = "Нет данных";
      el(key + "-source").textContent = "";
    }
  }
  function draw(name, attrs, value) {
    const node = document.createElementNS(svg.namespaceURI, name);
    Object.entries(attrs).forEach(([key, v]) => node.setAttribute(key, v));
    if (value !== undefined) node.textContent = value;
    svg.append(node);
    return node;
  }
  function highlight(index) {
    activeEdge = index;
    svg.querySelector("#room-edge")?.remove();
    if (!base || index < 0 || !(el("vary").checked||el("heat").checked)) return;
    const ring = base.rings[0], a = ring[index], b = ring[(index+1)%ring.length];
    draw("line", {id:"room-edge", x1:a[0], y1:-a[1], x2:b[0], y2:-b[1],
                  stroke:"#fff", "stroke-width":4, "vector-effect":"non-scaling-stroke"});
  }
  function render(shape) {
    svg.replaceChildren();
    svg.removeAttribute("hidden");
    el("empty").hidden = true;
    const paths = [...shape.insidePath, ...shape.axesPath];
    const xs = paths.map(p => p[0]), ys = paths.map(p => -p[1]);
    const x = Math.min(...xs), y = Math.min(...ys);
    const w = Math.max(...xs)-x, h = Math.max(...ys)-y;
    const pad = .075*Math.max(w,h);
    svg.setAttribute("viewBox", [x-pad, y-pad, w+2*pad, h+2*pad].join(" "));
    for (const key of ["inside","axes","thermal"]) {
      const path = shape[key+"Path"]||[];
      const measured = shape.mode === "pair" || shape.mode === key;
      el(key).textContent = shape[key] != null ? shape[key].toLocaleString("ru-RU", {
        minimumFractionDigits:+el("digits").value, maximumFractionDigits:+el("digits").value
      }) + " м²" : "Нет данных";
      el(key+"-source").textContent = !path.length ? (shape.thermal && key==="axes"?"Сложная геометрия":"Нужна толщина стен") :
        key==="thermal" ? "По методичке" : measured ? "По контуру DWG" : "Расчёт по толщине";
      if (path.length) draw("polygon", {
        points:path.map(([px,py]) => px+","+-py).join(" "),
        class:"room-"+key, "vector-effect":"non-scaling-stroke"
      });
    }
    if(el("heat").checked){
      const ring=base.rings[0];
      const selected=new Set(facades());
      ring.forEach(([ax,ay],i)=>{
        const [bx,by]=ring[(i+1)%ring.length], mx=(ax+bx)/2, my=-(ay+by)/2;
        if(selected.has(i))draw("line",{x1:ax,y1:-ay,x2:bx,y2:-by,stroke:"#ffb54d",
          "stroke-width":4,"vector-effect":"non-scaling-stroke"});
        const size=Math.max(w,h)*.039;
        const marker=draw("circle",{cx:mx,cy:my,r:size*.83,fill:selected.has(i)?"#954100":"#334861",
          "data-wall":i+1});
        marker.onclick=()=>el("facades").children[i]?.click();
        draw("text",{x:mx,y:my,"font-size":size,"text-anchor":"middle",
          "dominant-baseline":"central","pointer-events":"none"},i+1);
      });
    }
    const [px,py] = shape.point;
    shape.rows.forEach((text, i) => {
      const yy = -py + (i-(shape.rows.length-1)/2)*shape.height*1.85;
      draw("text", {x:px,y:yy,"font-size":shape.height, "text-anchor":"middle",
        "dominant-baseline":"central", "text-decoration":shape.underline && !i ? "underline" : "none"}, text);
    });
    highlight(activeEdge);
  }
  function number(input, name, min, max) {
    const value = input.value.trim().replace(",",".");
    if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(value) || +value < min || +value > max) {
      input.setAttribute("aria-invalid","true");
      input.setAttribute("aria-errormessage","room-status");
      throw Error(name+" должна быть от "+min.toLocaleString("ru-RU")+" до "+max.toLocaleString("ru-RU")+" мм.");
    }
    return +value;
  }
  function facades(){
    return Array.from(el("facades").querySelectorAll('[aria-pressed=true]'),b=>+b.dataset.edge);
  }
  function faceFields(){
    if(el("facades").childElementCount)return;
    base.rings[0].forEach((a,i)=>{
      const b=base.rings[0][(i+1)%base.rings[0].length];
      const button=document.createElement("button");
      button.type="button";button.dataset.edge=i;
      button.textContent=String(i+1);
      button.title="Стена "+(i+1)+", "+Math.round(Math.hypot(b[0]-a[0],b[1]-a[1]))+" мм";
      button.setAttribute("aria-label",button.title+", наружная");
      button.setAttribute("aria-pressed","false");
      button.onfocus=button.onmouseenter=()=>highlight(i);
      button.onblur=button.onmouseleave=()=>highlight(-1);
      button.onclick=()=>{
        button.setAttribute("aria-pressed",button.getAttribute("aria-pressed")!=="true");
        highlight(-1);
        update();
      };
      el("facades").append(button);
    });
  }
  function fields() {
    const mode = el("mode").value, single = mode !== "pair";
    const heat=single && el("heat").checked;
    el("faces").hidden=el("thermal-card").hidden=!heat;
    if(heat)faceFields();
    const exterior=heat?facades():undefined;
    if(heat)el("rule").textContent=exterior.length
      ?"Выбрано наружных стен: "+exterior.length+". У них берём внутреннюю грань, у остальных ось."
      :"Нажми номер на схеме или выше. Пока все стены считаются внутренними.";
    for(const option of el("target").options){
      if(["thermal","heatPair"].includes(option.value))option.hidden=option.disabled=!heat;
    }
    if(!heat&&el("target").selectedOptions[0]?.hidden)el("target").value="inside";
    const varying = single && el("vary").checked;
    el("width-options").hidden = !single;
    el("pair-info").hidden = single;
    el("width-label").hidden = !single;
    el("edges").hidden = !varying;
    el("thickness").disabled = varying;
    el("guide").textContent = varying ? "Выбери поле, чтобы подсветить стену на плане." :
      "От грани стены до оси берётся половина толщины.";
    root.querySelectorAll("[aria-invalid]").forEach(node => node.removeAttribute("aria-invalid"));
    let thickness = 0;
    if (varying) {
      thickness = Array.from(el("edges").querySelectorAll("input"),
        (input, i) => number(input, "Толщина стены "+(i+1), 0.1, 100000));
    } else if (single && el("thickness").value.trim()) {
      thickness = number(el("thickness"), "Толщина стены", 0.1, 100000);
    }
    if(heat&&!thickness)throw Error("Укажи толщину стен в мм и отметь наружные стены.");
    for (const option of el("target").options) option.disabled = option.hidden || (single && !thickness && !heat && option.value !== mode);
    if (el("target").selectedOptions[0]?.disabled) el("target").value = mode;
    return {base,mode,thickness,exterior,height:number(el("height"),"Высота текста",0.1,10000),
      digits:+el("digits").value,target:el("target").value,
      units:el("units").checked,underline:el("underline").checked};
  }
  function invalidate() {
    clearTimeout(timer);
    ready = null;
    calculating = false;
    return ++serial;
  }
  function update() {
    if (!base || placed || busy) return;
    const ticket = invalidate();
    calculating = true;
    sync();
    function error(e) {
      if (serial!==ticket) return;
      status(e.message,true);
      // Retain the source edge highlight while the user fills the other walls.
      const mode = el("mode").value;
      if (mode!=="pair") render({mode,rows:[],point:[0,0],
        insidePath:mode==="inside" ? base.rings[0] : [],
        axesPath:mode==="axes" ? base.rings[0] : []});
      else clear("Проверь параметры расчёта.");
      calculating = false;
      sync();
    }
    let raw;
    try { raw = fields(); } catch (e) { error(e); return; }
    status("Пересчёт площади…");
    timer = setTimeout(async () => {
      try {
        const shape = await window.api("/api/room/preview",raw);
        if (ticket!==serial) return;
        if (!shape?.digest || shape.geometry!==base.geometry) throw Error("Считай границу повторно.");
        render(shape);
        if (!shape.rows.length) throw Error("Для второй площади укажи толщину стены или выдели оба контура.");
        ready = {...raw,document:base.document,digest:shape.digest};
        calculating = false;
        status(base.boundaryHandle ? "Контур найден по подписи комнаты. Сохрани выделение до вставки." :
          "Подпись внутри комнаты на текущем слое. Сохрани выделение до вставки.");
        sync();
      } catch (e) { error(e); }
    }, 90);
  }
  function edgeFields() {
    const edges = el("edges");
    if (edges.childElementCount || !base) return;
    base.rings[0].forEach((_, i) => {
      const label = document.createElement("label");
      label.textContent = "Стена "+(i+1)+", мм";
      const input = document.createElement("input");
      input.inputMode = "decimal";
      input.name = "room-edge-" + (i+1);
      input.autocomplete = "off";
      input.maxLength = 12;
      input.value = el("thickness").value;
      input.onfocus = () => highlight(i);
      input.onblur = () => highlight(-1);
      label.append(input);
      edges.append(label);
    });
  }
  async function read() {
    if (busy) return;
    invalidate();
    busy = true;
    placed = false;
    base = null;
    activeEdge = -1;
    el("edges").replaceChildren();
    el("facades").replaceChildren();
    el("heat").checked=false;
    el("faces").hidden=el("thermal-card").hidden=true;
    el("edges").hidden = true;
    el("vary").checked = false;
    el("scale").hidden = true;
    el("pair-info").hidden = true;
    el("width-label").hidden = el("width-options").hidden = false;
    el("mode").value = el("target").value = "inside";
    el("thickness").value = "";
    el("drawing").textContent = "";
    sync();
    clear("Читаю контур…");
    status("Проверяю выделение в модели.");
    try {
      const cad = await window.api("/api/cad");
      el("drawing").textContent = el("drawing").title = cad.drawing || "";
      const data = await window.api("/api/room/read",{document:cad.document});
      if (!data?.rings?.length || !data.geometry || cad.document!==data.document)
        throw Error("Проверь выделение в модели.");
      base = data;
      const pair = base.rings.length===2;
      el("mode").disabled = pair;
      el("mode").querySelector('[value="pair"]').hidden = !pair;
      el("mode").value = pair ? "pair" : base.suggestedMode==="axes" ? "axes" : "inside";
      el("target").value = pair ? "inside" : el("mode").value;
      el("scale").hidden = base.units!==0;
    } catch (e) {
      clear(prompt);
      status(e.message, true);
    } finally { busy = false; sync(); }
    update();
  }
  async function insert() {
    if (busy || placed || !ready) return;
    const request = ready;
    invalidate();
    busy = true;
    sync();
    status("Проверяю исходную границу и ставлю подпись…");
    try {
      const result = await window.api("/api/room/insert",request);
      if (!result.created) throw Error("Не удалось подтвердить вставку. Проверь чертёж.");
      placed = true;
      status("Подпись поставлена. Для следующей комнаты выдели границу и нажми «Считать контур».");
    } catch (e) { status(e.message,true); }
    finally { busy = false; sync(); }
  }
  el("heating").onclick = async () => {
    if (busy || placed || !ready || ready.mode==="pair") return;
    busy=true;
    sync();
    try { await window.api("/api/window/utility",{tool:"heat",last:ready}); }
    catch(e){status(e.message,true);}
    finally {busy=false; sync();}
  };
  el("options").oninput = e => {
    if (e.target===el("vary") && el("vary").checked) edgeFields();
    if (e.target===el("heat")) el("target").value=el("heat").checked?"thermal":el("mode").value;
    if (e.target===el("mode") && !el("heat").checked && el("target").value!=="both") el("target").value = el("mode").value;
    update();
  };
  el("cancel").onclick = async () => {
    if (busy) return;
    invalidate();
    busy = true;
    sync();
    status("Снимаю команду AutoCAD…");
    try {
      await window.cancelCadCommand(el("cancel"));
      if (window.studioLanguage.original(el("status"))==="Снимаю команду AutoCAD…")
        status("Выдели границу и нажми «Считать контур».");
    } catch (e) { status(e.message,true); }
    finally { busy = false; sync(); }
  };
  el("read").onclick = read;
  el("insert").onclick = insert;
  el("close").onclick = () => { if (!busy) { invalidate(); window.closeUtility(); } };
  if(window.studioNano){
    const reset=()=>{
      if(!root.isConnected){
        window.removeEventListener("cad-selection-change",reset);
        return;
      }
      if(busy)return;
      invalidate();base=null;placed=false;
      sync();clear(prompt);status(prompt);
    };
    window.addEventListener("cad-selection-change",reset);
    reset();
  }else read();
};
