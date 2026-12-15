"use strict";

window.mountHybridStamp = function mountHybridStamp() {
  const layouts = state.geometries;
  const root = document.createElement("section");
  root.id = "hybrid";
  root.setAttribute("aria-label", "Редактор штампа");
  const glyphs = {
    table:"M3 4h18v16H3z M3 9h18M3 14h18M9 9v11M16 14v6",
    folder:"M2 6q0-2 2-2h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z M2 10h20",
    add:"M3 4h18v8H3z M12 14v8M8 18h8",
    swap:"M4 8h15l-4-4M20 16H5l4 4",
    trash:"M4 6h16M7 6l1 14h8l1-14M9 6V3h6v3M10 10v6m4-6v6",
    up:"M12 20V4m-7 7 7-7 7 7",down:"M12 4v16m-7-7 7 7 7-7",
    team:"M15 20v-1a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v1M12 7.5a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0M16 4a3.5 3.5 0 0 1 0 7m1 3q5 1 5 6",
    date:"M3 6h18v15H3zM7 3v6m10-6v6M3 11h18M7 15h2m4 0h2m-8 3h2",
    fit:"M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6",
    layers:"M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
    undo:"M9 5 3 11l6 6M4 11h10q7 0 7 8", redo:"M15 5l6 6-6 6M20 11H10q-7 0-7 8",
    save:"M3 3h14l4 4v14H3zM8 3v6h8V3M7 21v-8h10v8",
    close:"M6 6l12 12M6 18 18 6", check:"M4 12l5 5L20 6",minus:"M5 12h14",plus:"M5 12h14M12 5v14",
    stamp:"M5 16v-3h4V9a4 4 0 1 1 6 0v4h4v3M3 16h18v4H3z",
    edit:"M4 16 17 3l4 4L8 20l-5 1zM14 6l4 4",
    stop:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M6 6l12 12",
    read:"M3 5h9M3 10h8M3 15h6M17 3v16m-5-5 5 5 5-5",
    select:"M4 8V4h4m8 0h4v4M4 16v4h4M10 10l10 3-4 2 3 4-2 2-3-4-2 4z",
    grid:"M3 3h18v18H3zM9 3v18m6-18v18M3 9h18M3 15h18",
    refresh:"M4 10a8 8 0 0 1 14-4l2 3m0-6v6h-6M20 14a8 8 0 0 1-14 4l-2-3m0 6v-6h6",
    book:"M2 4h8l2 2 2-2h8v15h-8l-2 2-2-2H2zM12 6v15",
    vent:"M3 8h11a3 3 0 1 0-3-3M2 12h17a2.5 2.5 0 1 0-2.5-2.5M4 16h10a3 3 0 1 1-3 3",
    eye:"M2 12q10-16 20 0-10 16-20 0M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    help:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2l-2 2v1m0 3v.2"
  };
  const icon = key => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + glyphs[key] + '"/></svg>';
  const small = (id, glyph, hint) => '<button type="button" class="hy-icon" id="hy-' + id + '" title="' + hint + '" aria-label="' + hint + '">' + icon(glyph) + '</button>';
  root.innerHTML = [
    '<div class="hy-head"><span class="hy-mark">' + icon("stamp") + '</span><strong>Редактор штампа</strong><span id="hy-drawing"></span>',
    small("undo","undo","Отменить правку"),small("redo","redo","Повторить правку"),small("save","save","Сохранить на компьютере"),small("help","help","Как редактировать штамп"),
    '</div><div class="hy-nav"><nav aria-label="Разделы штампа">',
    ...["Данные листа","Подписи","Изменения","Оформление"].map((t,i) => '<button type="button" data-hytab="' + i + '">' + t + '</button>'),
    '</nav><button type="button" id="hs-toggle" aria-controls="hs-side" aria-expanded="false">' + icon("layers") + 'Листы</button></div>',
    '<div class="hy-ribbon" role="group" aria-label="Инструменты штампа"></div>',
    '<div id="hy-templates"></div>',
    '<div class="hy-work"><aside id="hs-side" hidden></aside><div class="hy-main">',
    '<div class="hy-line"><span id="hy-address"></span><label for="hy-value" id="hy-field"></label><input id="hy-value" type="text" autocomplete="off" spellcheck="false"><datalist id="hy-hints"></datalist>',
    small("accept","check","Подтвердить ввод"),small("revert","close","Вернуть значение ячейки"),
    '</div><div class="hy-scroll"><div class="hy-board"><div id="hy-grid" role="group" aria-label="Ячейки штампа"></div></div></div>',
    '<div class="hy-caption"><span id="hy-caption"></span>',small("minus","minus","Уменьшить"),
    '<input aria-label="Масштаб предпросмотра" id="hy-zoom" type="range" min="75" max="200" step="5" value="100">',
    small("plus","plus","Увеличить"),'<button id="hy-reset" type="button" title="Подогнать по ширине">100 %</button></div>',
    '<div id="hy-lines"></div></div></div>',
    '<div class="hy-status"><span id="hy-info" role="status"></span></div>',
    '<div class="hy-foot"></div>',
    '<dialog id="hy-dialog" aria-labelledby="hy-dialog-title"><header><h2 id="hy-dialog-title"></h2>',small("dismiss","close","Закрыть окно"),'</header><div id="hy-body"></div></dialog>'
  ].join("");
  document.body.append(root);
  const el = key => byId("hy-" + key);
  const find = sel => root.querySelector(sel);
  const ribbon = find(".hy-ribbon");
  const tabs = Array.from(root.querySelectorAll("[data-hytab]"));
  const body = el("body");
  const modal = el("dialog");
  const grid = el("grid");
  const wrap = find(".hy-scroll");
  let bar = el("value");
  const multiline = c => ["object","section","title","organization","material"].includes(c.key);
  const foot = find(".hy-foot");
  const last = [];
  const future = [];
  let page = signatureRows().length ? 1 : 0;
  let previous = structuredClone(draft);
  let snapshotKey, baseline, selected, inline, currentForm, scale = 100;
  let cells = [], typing = false, drawing = false, suppress = false, showTable = true;
  let lastDocument, lastCad, lastPaper, lastFocus, batch = false;
  const indices = () => signatureRows();
  const data = () => layouts[draft.form];
  const locked = () => busy || readingStamp || canceling || batch;
  const txt = (node, text) => {if (window.studioLanguage.original(node) !== text) node.textContent = text;};
  const make = (name,cls,value) => {
    const node = document.createElement(name);
    if (cls) node.className = cls;
    if (value !== undefined) node.textContent = value;
    return node;
  };
  const action = (name, run, cls="") => {
    const button = make("button", cls, name);
    button.type = "button";
    button.addEventListener("click", run);
    return button;
  };
  const hint = text => txt(el("info"), text);
  const moved = (id, title, glyph, parent=foot) => {
    const node = byId(id);
    node.className = "hy-native";
    node.title = title;
    node.setAttribute("aria-label",title);
    node.innerHTML = icon(glyph) + "<span>" + title + "</span>";
    parent.append(node);
    return node;
  };
  moved("close-frame-dialog","Закрыть","close",find(".hy-head"));
  moved("cancel-frame-command","Снять команду","stop");
  moved("read-stamp","Считать с листа","read");
  moved("fill-selected","Заполнить выделенный","select");
  moved("place-current","Вставить штамп","stamp");
  byId("place-current").title = "Вставить или обновить штамп на текущем листе";
  find(".hy-status").append(byId("save-state"));
  foot.before(byId("message"));
  const geometryCells = () => data().cells.map(cell => {
    let source = cell.source;
    if (!source && !cell.key && draft.form===3 && cell.c<6) {
      if (cell.r < 4) source = ["revisions",cell.r,cell.c];
      if (cell.r >= 5) source = ["people",cell.r-5,({0:"role",2:"name",4:"signature",5:"date"})[cell.c]];
    }
    const [area,row,key] = source || (cell.key ? ["fields",null,cell.key] : []);
    const section = area==="people" ? 1 : area==="revisions" ? 2 : 0;
    const label = area==="fields" ? state.forms.fieldLabels[draft.form]?.[key] || state.fields[key][0] :
      area==="people" ? peopleFields[key][0] : area==="revisions" ? revisionLabels[key] : "";
    const limit = area==="fields" ? state.fields[key][1] : area==="people" ? peopleFields[key][1] : revisionLimit;
    return {...cell,area,row,key,section,label,limit,id:String.fromCharCode(65 + cell.c) + (cell.r + 1)};
  }).sort((a,b) => a.r-b.r || a.c-b.c);
  const target = cell => cell.area==="fields" ? draft.fields : draft[cell.area][cell.row];
  const value = cell => cell?.area ? target(cell)[cell.key] : cell ? fixedDrawingText(cell) : "";
  const fullName = c => window.studioLanguage.translate(c.label) +
    (c.row==null ? "" : " · " + (c.area==="people" ? indices().indexOf(c.row)+1 : c.row+1));
  const cellBy = (area,row,key) => cells.find(c => c.area===area && c.row===row && c.key===key);
  const initial = () => cells.find(c => c.area && c.section===page) || cells.find(c => c.area==="fields");
  const rowOf = () => page===1 ? indices().indexOf(selected?.row) : selected?.row;
  const rowCount = () => page===1 ? indices().length : state.forms.revisions[draft.form];
  const rowData = i => page===1 ? draft.people[indices()[i]] : draft.revisions[i];
  const rowFilled = i => Object.values(rowData(i)).some(s => s.trim());
  const emptyRow = () => Array.from({length:rowCount()},(_,i)=>i).find(i=>!rowFilled(i));
  function putRow(i,row) {
    if(page===1) draft.people[indices()[i]]=row;
    else draft.revisions[i]=row;
  }
  function finish(commit=true) {
    if (inline) {const node=inline; inline=null; node.remove();}
    snapshotKey = undefined;
    if(commit&&selected) baseline=value(selected);
  }
  function write(cell, v, groupKey) {
    if (locked() || !cell?.area || value(cell)===v) return;
    if (/[^\S\r\n ]/u.test(v)) v = v.replace(/\t/g," ");
    target(cell)[cell.key] = v.slice(0,cell.limit);
    if(cell.area==="fields") byId(cell.key).value=target(cell)[cell.key];
    if(cell.area==="people") {
      undoPeople=undefined;
      byId("undo-signatures").disabled=true;
    }
    typing = groupKey || false;
    if(cell.area==="people") peopleChanged(); else changed();
    typing = false;
  }
  function refreshHistory() {
    el("undo").disabled = !last.length || locked();
    el("redo").disabled = !future.length || locked();
  }
  function track() {
    if (!drawing) {
      if (!suppress && (!typing || snapshotKey!==typing)) {
        last.push(previous);
        if(last.length>60) last.shift();
      }
      if(!suppress) future.length=0;
      snapshotKey = typing || undefined;
      previous = structuredClone(draft);
      refreshHistory();
    }
    if(!typing) {
      finish();
      drawAll();
    } else {
      paintCells();
      updateRibbon();
      window.refreshHybridTemplates?.();
    }
    document.dispatchEvent(new Event("hybridchange"));
  }
  function restore(from,to) {
    if(!from.length || locked())return;
    const active=document.activeElement;
    const inRow=active.classList.contains("hy-entry");
    const inBar=active===bar;
    const inCell=active===inline || active===selected?.node;
    finish();
    to.push(structuredClone(draft));
    draft=from.pop();
    refreshDrawingControls();
    byId("form").value=String(draft.form);
    for(const k of Object.keys(state.fields)) byId(k).value=draft.fields[k];
    formControls();
    suppress=true;
    changed();
    suppress=false;
    if(inRow || inBar || inCell) {
      const field=inRow && selected.editor?.isConnected ? selected.editor : inBar ? bar : selected.node;
      field.focus();
      field.select?.();
    }
    hint("Изменения в редакторе. Чертёж не изменён.");
  }
  function changeScale(n) {
    scale = Math.max(75,Math.min(200,n));
    el("zoom").value=String(scale);
    txt(el("reset"),scale+" %");
    grid.style.width=scale+"%";
    el("minus").disabled=scale<=75;
    el("plus").disabled=scale>=200;
    if(scale===100)wrap.scrollTo(0,0);
    else selected?.node?.scrollIntoView({block:"nearest",inline:"nearest"});
  }
  function choose(cell, focus=false) {
    if(!cell?.area || locked()) return;
    if (selected !== cell) finish();
    selected=cell;
    if (page!==cell.section) {page=cell.section; buildRibbon();renderLines();}
    baseline=value(cell);
    refreshSelection();
    if(focus) {bar.focus(); bar.select();}
  }
  const roles = () => [...new Set([...positionSets.flatMap(s=>s[1]).map(s=>drawingTerm(s)), ...draft.people.map(r=>r.role)].filter(Boolean))];
  function refreshSelection() {
    if(!selected)return;
    const c=selected;
    for(const cell of cells) if(cell.area){
      cell.node.classList.toggle("picked",cell===c);
      cell.node.tabIndex=cell===c?0:-1;
      cell.node.setAttribute("aria-pressed",String(cell===c));
    }
    for(const tr of el("lines").querySelectorAll("[data-hyrow]"))tr.classList.toggle("picked",Number(tr.dataset.hyrow)===c.row);
    txt(el("address"), c.id);
    txt(el("field"),c.label);
    el("field").title=fullName(c);
    if (multiline(c)!==(bar.tagName==="TEXTAREA")) {
      const next=make(multiline(c)?"textarea":"input");
      next.id=bar.id;
      next.spellcheck=false;
      next.autocomplete="off";
      next.oninput=bar.oninput;
      next.onkeydown=bar.onkeydown;
      bar.replaceWith(next);
      bar=next;
    }
    bar.maxLength=c.limit;
    bar.value=value(c);
    bar.placeholder=window.studioLanguage.translate(c.label);
    bar.setAttribute("aria-label",fullName(c));
    if(c.key==="role"){
      el("hints").replaceChildren(...roles().map(s=>new Option(s,s)));
      bar.setAttribute("list","hy-hints");
    } else bar.removeAttribute("list");
    updateRibbon();
  }
  function editInline(c) {
    if(!c.area || locked()) return;
    finish();choose(c);
    const input=make(multiline(c)?"textarea":"input","hy-inline");
    input.value=value(c);input.maxLength=c.limit;
    input.setAttribute("aria-label",fullName(c));
    if(c.key==="role")input.setAttribute("list","hy-hints");
    const parent=grid.getBoundingClientRect(), box=c.node.getBoundingClientRect();
    const w=Math.min(parent.width, Math.max(box.width, c.area==="fields"?170:110));
    input.style.width=w+"px";
    input.style.height=Math.max(box.height,29)+"px";
    input.style.left=Math.min(box.left-parent.left,parent.width-w)+"px";
    input.style.top=Math.min(box.top-parent.top,parent.height-Math.max(box.height,29))+"px";
    inline=input;
    grid.append(input);
    input.addEventListener("input",()=>write(c,input.value,c.id));
    input.addEventListener("blur",()=>{if(inline===input)finish(false);});
    input.addEventListener("keydown",editorKey);
    input.focus();input.select();
  }
  function step(direction, inGrid=false) {
    const choices=cells.filter(c=>c.area && c.section===selected.section);
    const next=choices[(choices.indexOf(selected)+direction+choices.length)%choices.length];
    finish();
    choose(next);
    if(inGrid)next.node.focus();else editInline(next);
  }
  function editorKey(e) {
    if(e.isComposing)return;
    if(e.key==="F2" && e.target!==inline) {e.preventDefault();editInline(selected);return;}
    if(e.key==="Escape") {e.preventDefault();revert();}
    if(e.key==="Enter" && !e.shiftKey) {e.preventDefault();finish();selected.node.focus();}
    if(e.key==="Tab" && e.target===inline){e.preventDefault();step(e.shiftKey?-1:1);}
  }
  function revert() {
    const old=baseline;
    finish();
    write(selected,old);
    refreshSelection();
    selected.node.focus();
  }
  function makeGrid() {
    const geom=data(), sum=a=>a.reduce((s,n)=>s+n,0);
    cells=geometryCells();
    grid.replaceChildren();
    wrap.style.setProperty("--cs-stamp-ratio",String(sum(geom.widths)/sum(geom.heights)));
    grid.style.aspectRatio=sum(geom.widths)+" / "+sum(geom.heights);
    grid.style.gridTemplateColumns=geom.widths.map(n=>n+"fr").join(" ");
    grid.style.gridTemplateRows=geom.heights.map(n=>n+"fr").join(" ");
    for(const c of cells) {
      const node=make(c.area?"button":"span","hy-cell");
      node.style.gridArea=[c.r+1,c.c+1,c.r2+2,c.c2+2].join(" / ");
      node.classList.toggle("hy-tall",c.r2>c.r);
      if(c.area){
        node.type="button";
        node.addEventListener("click",()=>choose(c,true));
        node.addEventListener("dblclick",()=>editInline(c));
        node.addEventListener("keydown",e=>{
          if(e.key==="Enter"||e.key==="F2"){e.preventDefault();editInline(c);}
          if(["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key)){
            e.preventDefault();
            const dx=e.key==="ArrowLeft"?-1:e.key==="ArrowRight"?1:0;
            const dy=e.key==="ArrowUp"?-1:e.key==="ArrowDown"?1:0;
            const candidates=cells.filter(k=>k.area && (dx ? (dx>0?k.c>c.c2:k.c2<c.c) && k.r<=c.r2&&k.r2>=c.r :
              (dy>0?k.r>c.r2:k.r2<c.r) && k.c<=c.c2&&k.c2>=c.c));
            const move=(dx||dy)>0?candidates[0]:candidates.at(-1);
            if(move){choose(move);move.node.focus();}
          }
        });
      }
      node.append(make("span"));
      grid.append(node);c.node=node;
    }
    currentForm=draft.form;
  }
  document.addEventListener("studio-language",paintCells);
  function paintCells(){
    for(const c of cells) {
      const v=value(c), node=c.node;
      const title=c.area?fullName(c):"";
      const placeholder=!v && c.area==="fields" && !["stage","number","total"].includes(c.key);
      const display=drawingPrefix(c)+(placeholder?drawingTerm(c.label):v);
      node.style.fontFamily=drawingFont(display);
      node.classList.toggle("cs-lettering",/GOST|ISOCPEUR/.test(node.style.fontFamily));
      txt(node.firstChild,display);
      node.classList.toggle("blank",placeholder);
      node.title=title+(v&&title?" · ":"")+v;
      if(c.area)node.setAttribute("aria-label",c.id+" "+node.title);
      if(c.editor && document.activeElement!==c.editor && c.editor.value!==v)c.editor.value=v;
    }
    if (selected && document.activeElement!==bar && bar.value!==value(selected))bar.value=value(selected);
  }


  function renderLines() {
    const rows=el("lines");
    rows.replaceChildren();
    rows.hidden=!showTable||page===3;
    if(rows.hidden)return;
    const label=make("div","hy-columns");
    rows.append(label);
    for(const c of cells)c.editor=undefined;
    function control(c){
      const input=make(multiline(c)?"textarea":"input","hy-entry");
      input.maxLength=c.limit;input.value=value(c);
      input.autocomplete="off";
      input.setAttribute("aria-label",fullName(c));
      if(c.key==="role")input.setAttribute("list","hy-hints");
      input.addEventListener("focus",()=>{choose(c);input.select();});
      input.addEventListener("input",()=>write(c,input.value,c.id));
      input.addEventListener("keydown",editorKey);
      c.editor=input;
      return input;
    }
    if(page===0){
      const properties=make("div","hy-properties");
      for(const c of cells.filter(k=>k.area==="fields")){
        const field=make("label","",c.label);
        field.append(control(c));properties.append(field);
      }
      rows.replaceChildren(properties);
    }else{
      const dataKeys=page===1?Object.keys(peopleFields):revisionLabels.map((_,i)=>i);
      const columnLabels=page===1?Object.values(peopleFields).map(k=>k[0]):revisionLabels;
      for(const title of ["№",...columnLabels,""])label.append(make("span","",title));
      for(let i=0;i<rowCount();i++){
        const row=page===1?indices()[i]:i;
        const line=make("div","hy-columns");
        line.dataset.hyrow=String(row);
        line.append(make("span","",String(i+1)));
        for(const key of dataKeys)line.append(control(cellBy(page===1?"people":"revisions",row,key)));
        const del=action("",()=>{choose(cellBy(page===1?"people":"revisions",row,dataKeys[0]));removeRow();},"hy-icon");
        del.innerHTML=icon("trash");del.title="Очистить строку "+(i+1);del.setAttribute("aria-label",del.title);
        line.append(del);rows.append(line);
      }
    }
    rows.dataset.section=String(page);
  }
  function selectRow(i,focus=true){
    const c=page===1?cellBy("people",indices()[i],"role"):cellBy("revisions",i,0);
    choose(c,focus);
    if(c.editor)c.editor.scrollIntoView({block:"nearest",inline:"nearest"});
  }
  function mutateRows(fn,index){
    finish();
    fn();
    if(page===1){undoPeople=undefined;peopleChanged();}else changed();
    selectRow(index,false);
  }
  function moveRow(by){
    const i=rowOf(), j=i+by;
    if(!Number.isInteger(i)||j<0||j>=rowCount())return;
    mutateRows(()=>{const a=rowData(i);putRow(i,rowData(j));putRow(j,a);},j);
  }
  function removeRow(){
    const i=rowOf();
    if(!Number.isInteger(i)||!rowFilled(i))return;
    mutateRows(()=>putRow(i,page===1?emptyPerson():Array(6).fill("")),i);
    hint("Строка очищена. Чтобы вернуть, нажми Ctrl+Z.");
  }
  function setPage(next){
    finish();
    page=next===1&&!indices().length?0:next;
    if(page!==3 && selected?.section!==page)selected=initial();
    baseline=value(selected);
    buildRibbon();renderLines();refreshSelection();paintCells();
  }
  function openDialog(title) {
    finish();
    lastFocus=document.activeElement;
    txt(el("dialog-title"),title);
    body.replaceChildren();
    modal.showModal();
  }
  function formList(){
    openDialog("Форма основной надписи");
    for(const [key,title] of Object.entries(state.forms.labels)){
      const opt=action(title,()=>{
        modal.close();
        if(Number(key)===draft.form)return;
        byId("form").value=key;
        byId("form").dispatchEvent(new Event("change"));
      },"hy-option");
      opt.setAttribute("aria-pressed",String(Number(key)===draft.form));
      opt.prepend(Object.assign(make("span"),{innerHTML:icon("table")}));
      body.append(opt);
    }
    body.querySelector('[aria-pressed="true"]')?.focus();
  }
  function peopleList(){
    const names = new Map();
    for(const p of [...draft.people,...savedSignatures.flatMap(s=>s.rows)]) {
      if(p.name.trim()&&!names.has(p.name))names.set(p.name,p);
    }
    const i=rowOf();
    openDialog("Сотрудники");
    const label=make("label","","Фамилия для строки "+(i+1));
    const input=make("input");
    input.maxLength=peopleFields.name[1];input.value=rowData(i).name;input.autocomplete="off";
    label.append(input);
    const apply=action("Подставить фамилию",()=>{
      const v=input.value.trim();
      if(!v){input.focus();return;}
      modal.close();
      const c=cellBy("people",indices()[i],"name");
      choose(c);write(c,v);
    },"hy-ok");
    input.onkeydown=e=>{if(e.key==="Enter"&&!e.isComposing){e.preventDefault();apply.click();}};
    body.append(label,apply);
    if(names.size)body.append(make("p","hy-muted","Из штампа и сохранённых наборов"));
    for(const name of names.keys())body.append(action(name,()=>{input.value=name;apply.click();},"hy-option"));
    input.focus();input.select();
  }
  function fillDate(){
    const i=rowOf(), date=new Date();
    const c=page===1?cellBy("people",indices()[i],"date"):cellBy("revisions",i,5);
    choose(c);write(c,String(date.getMonth()+1).padStart(2,"0")+"."+String(date.getFullYear()).slice(-2));
  }
  function tool(id,symbol,title,run,tip){
    const b=action("",run,"hy-tool");
    b.id="hy-action-"+id;
    b.innerHTML=icon(symbol);
    b.append(make("span","",title));
    b.title=tip||title;
    b.setAttribute("aria-label",tip||title);
    ribbon.append(b);
  }
  function buildRibbon() {
    tabs.forEach((b,i)=>b.setAttribute("aria-pressed",String(i===page)));
    tabs[1].hidden=!indices().length;
    el("templates").hidden=!indices().length;
    root.dataset.hypage=String(page);
    const gap=()=>ribbon.append(make("span","hy-separator"));
    ribbon.replaceChildren();
    tool("form","table","Форма "+draft.form,formList,"Выбрать форму штампа");
    if (page===1)tool("sets","folder","Шаблоны",openHybridTemplates);
    gap();
    if(page===1||page===2){
      tool("add","add","Добавить",()=>{const i=emptyRow();if(i!=null)selectRow(i);},"Перейти к пустой строке");
      tool("replace","swap","Заменить",()=>{bar.focus();bar.select();},"Заменить значение ячейки");
      tool("remove","trash","Убрать",removeRow,"Очистить выбранную строку");
      gap();
      tool("up","up","Вверх",()=>moveRow(-1),"Переместить строку вверх");
      tool("down","down","Вниз",()=>moveRow(1),"Переместить строку вниз");
      gap();
      if(page===1)tool("team","team","Сотрудники",peopleList);
      tool("date","date","Дата",fillDate,"Подставить текущий месяц и год");
    }else if(page===0){
      tool("read","read","Считать",readStamp,"Считать штамп с листа");
      tool("refresh","refresh","Обновить",()=>getCad({report:true}),"Обновить данные листа");
      tool("edit","edit","Изменить",()=>editInline(selected),"Изменить ячейку");
      gap();
      tool("book","book","Ведомость",openBookFromEditor,"Открыть ведомость листов");
      if(indices().length)tool("sets","folder","Шаблоны",()=>{setPage(1);openHybridTemplates();});
    }else{
      tool("grid","grid","Сетка",()=>{root.classList.toggle("hy-solid");updateRibbon();},"Показать или скрыть точки фона");
      tool("hints","eye","Подсказки",()=>{root.classList.toggle("hy-no-hints");updateRibbon();},"Подсказки в незаполненных ячейках");
      tool("zoom","plus","Крупнее",()=>changeScale(scale+20));
      tool("normal","fit","По ширине",()=>changeScale(100));
      if(window.ductTools)tool("vent","vent","Вентиляция",()=>window.ductTools.open());
    }
    if(page!==3){
      gap();
      tool("rows","grid","Строки",()=>{showTable=root.classList.contains("hy-enlarge")||!showTable;root.classList.remove("hy-enlarge");renderLines();refreshSelection();},"Показать или скрыть поля под штампом");
      tool("fit","fit","Крупно",()=>{
        root.classList.toggle("hy-enlarge");changeScale(100);updateRibbon();
      },"Развернуть или свернуть штамп");
    }
    updateRibbon();
  }
  function updateRibbon(){
    const button = key=>el("action-"+key);
    const available=(key,enable)=>{if(button(key))button(key).disabled=!enable;};
    if(page===1||page===2){
      const i=rowOf();
      available("up",i>0);available("down",i<rowCount()-1);
      available("remove",Number.isInteger(i)&&rowFilled(i));
      available("add",emptyRow()!=null);
      if(button("add"))button("add").title=emptyRow()==null?"Все строки формы заполнены":"Перейти к пустой строке";
    }
    button("rows")?.setAttribute("aria-pressed",String(showTable&&!root.classList.contains("hy-enlarge")));
    button("fit")?.setAttribute("aria-pressed",String(root.classList.contains("hy-enlarge")));
    button("grid")?.setAttribute("aria-pressed",String(!root.classList.contains("hy-solid")));
    button("hints")?.setAttribute("aria-pressed",String(!root.classList.contains("hy-no-hints")));
    available("read",!byId("read-stamp").disabled);
  }
  function drawAll() {
    drawing=true;
    const newForm=draft.form!==currentForm;
    if(newForm){
      makeGrid();
      if(!indices().length&&page===1)page=0;
      selected=initial();
      changeScale(100);
      buildRibbon();
    }
    renderLines();
    paintCells();refreshSelection();
    baseline=value(selected);
    txt(el("caption"),state.forms.labels[draft.form]+" · "+drawingWidth()+" × "+data().heights.reduce((s,n)=>s+n,0)+" мм");
    refreshHybridTemplates();
    drawing=false;
  }
  function sync(){
    const disabled=locked();
    for(const item of [ribbon,find(".hy-main"),el("templates"),find(".hy-nav nav")])item.inert=disabled;
    for(const id of ["place-current","fill-selected","read-stamp","close-frame-dialog","cancel-frame-command"]){
      if(batch)byId(id).disabled=true;
    }
    byId("close-frame-dialog").disabled=disabled;
    el("save").disabled=disabled;
    const name=cad?cad.drawing+"  /  "+(cad.model?"Модель":cad.layout):"Нет подключения к AutoCAD";
    txt(el("drawing"),name);el("drawing").title=name;
    const paper=[cad?.width,cad?.height,hasPaper(cad),cadFailure].join("/");
    if(lastDocument!==cad?.document || lastCad!==name || lastPaper!==paper){
      lastDocument=cad?.document;lastCad=name;lastPaper=paper;
      hint(!cad?cadFailure||"Открой чертёж в AutoCAD":cad.model?"Для вставки переключись на лист":!hasPaper(cad)?"Настрой бумагу через «Форматки»":"Двойной щелчок или F2 для правки в ячейке");
      if(page===3)buildRibbon();
      document.dispatchEvent(new Event("hybridchange"));
    }
    updateRibbon();
    refreshHistory();
  }
  function save() {
    finish();flush().then(()=>hint("Черновик сохранён на компьютере."),e=>message(e.message,true));
  }
  el("accept").onclick=()=>{finish();selected.node.focus();};
  el("revert").onclick=revert;
  bar.oninput=()=>write(selected,bar.value,selected.id);
  bar.onkeydown=editorKey;
  el("undo").onclick=()=>restore(last,future);
  el("redo").onclick=()=>restore(future,last);
  el("save").onclick=save;
  el("minus").onclick=()=>changeScale(scale-10);
  el("plus").onclick=()=>changeScale(scale+10);
  el("reset").onclick=()=>changeScale(100);
  el("zoom").oninput=e=>changeScale(Number(e.target.value));
  el("dismiss").onclick=()=>modal.close();
  modal.addEventListener("close",()=>{if(document.activeElement===document.body)lastFocus?.focus();});
  el("help").onclick=()=>{
    openDialog("Как заполнить штамп");
    for(const text of [
      "Щелчок по ячейке открывает её значение над штампом. Двойной щелчок или F2 включает ввод прямо в ячейке.",
      "Enter подтверждает ввод, Shift+Enter переносит текст названия на новую строку. Esc возвращает исходное значение, Ctrl+Z отменяет правку в редакторе.",
      "В разделе «Подписи» можно поменять строки местами или сохранить свой набор. Дата подставляется в формате ММ.ГГ.",
      "Для массового изменения открой «Листы». Перед записью проверь список листов и общие поля.",
      "Изменения автоматически сохраняются в черновике. Для записи в DWG нажми «Вставить штамп» или подтверди массовую правку."
    ])body.append(make("p","",text));
  };
  tabs.forEach((tab,i)=>tab.onclick=()=>setPage(i));
  root.addEventListener("keydown",e=>{
    if(modal.open || e.isComposing || e.target.closest("dialog,#hs-side"))return;
    const key=e.code;
    if((e.ctrlKey||e.metaKey)&&["KeyZ","KeyY","KeyS"].includes(key)){
      e.preventDefault();
      if(key==="KeyS")save();
      else if(key==="KeyY"||e.shiftKey)restore(future,last);
      else restore(last,future);
    }
  });
  document.addEventListener("hybridbusy",()=>{batch=window.hybridSheetsBusy?.()===true;buttons();});
  document.body.classList.add("hy-active");
  initHybridTemplates();
  initHybridSheets();
  drawAll();sync();
  return {changed:track,sync};
};

