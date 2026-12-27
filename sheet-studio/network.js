"use strict";

window.networkCanClose = () => true;
window.openNetwork = async function openNetwork(source) {
  const panel = document.getElementById("network-root");
  const tr = text => window.studioLanguage?.translate(text) || text;
  const by = key => document.getElementById("net-"+key);
  const apiCall = (action,body) => api("/api/network/"+action,body);
  const number = (v,places=2) => v == null ? "·" : Number(v).toLocaleString(document.documentElement.lang||"ru",{maximumFractionDigits:places});
  const create = (tag,text,css) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (css) node.className = css;
    return node;
  };
  const entry = (key,title,initial="") => '<label><span>'+title+'</span><input id="net-'+key+'" autocomplete="off" inputmode="decimal" value="'+initial+'"></label>';
  const shapes = '<option value="auto">Автоподбор Ø</option><option value="round">Круглое</option><option value="rect">Прямоугольное</option>';
  const button = (key,text,css="secondary") => '<button class="'+css+'" type="button" id="net-'+key+'">'+text+'</button>';
  const title = "Аэродинамика и спецификация";
  panel.innerHTML = [
    '<div class="net-head"><div><h1>'+title+'</h1><p id="net-source" translate="no"></p></div>',
    '<div class="net-tools">',button("capture","Считать DWG","primary"),button("demo","Пример"),button("load","Открыть"),button("copy","Сохранить копию"),
    '<input type="file" id="net-file" aria-label="Открыть сеть" accept=".json" hidden>',button("close","Закрыть"),'</div></div>',
    '<div class="net-main"><aside aria-label="Исходные данные"><fieldset id="net-form">',
    '<legend>Параметры сети</legend><label>Система<input id="net-system" maxlength="48" autocomplete="off" translate="no"></label>',
    '<label id="net-groups" hidden>Сеть<select id="net-component"></select></label>',
    '<label>Точка подключения<select id="net-root" translate="no"></select></label>',
    '<div id="net-medium-fields"><div class="net-pair">',entry("flow","На выход, м³/ч"),entry("limit","Предел, м/с"),'</div>',
    '<label>Сечение по умолчанию<select id="net-shape">'+shapes+'</select></label>',
    '<div class="net-pair" id="net-manual">',entry("width","Ø или A, мм"),entry("height","B, мм"),'</div>',
    '<details id="net-physics"><summary>Свойства воздуха и канала</summary>',
    entry("density","Плотность, кг/м³"),entry("viscosity","Вязкость, мкПа·с"),entry("roughness","Шероховатость, мм"),'</details></div>',
    '<button id="net-solve" type="submit" class="secondary">Пересчитать</button>',
    '<p class="net-hint" id="net-hint">Укажите узел подключения и расходы на выходах. Для изменения сечения и местных потерь выберите участок на схеме.</p>',
    '</fieldset><details id="net-method"><summary>Как считается</summary><p>Длины по осям в модели. Скорость по площади живого сечения. Потери по Дарси и Вейсбаху, коэффициент трения по Коулбруку. Для прямоугольника используется гидравлический диаметр. Местные потери по скорости на данном участке.</p>',
    '<p>По умолчанию учтён один план. Фасонные части не вычитаются из длины. Вертикальные опуски, стояк и этажи схемы автоматически не добавляются.</p></details></aside>',
    '<section class="net-work" aria-label="Результаты"><div id="net-stats"></div>',
    '<div class="net-image"><div class="net-legend"><span>Расчётная ветвь</span><span id="net-path"></span></div>',
    '<svg id="net-map" role="group" aria-label="Сеть и расчётная ветвь"></svg></div>',
    '<div class="net-tabs" role="group" aria-label="Таблицы сети">',
    '<button data-tab="segments" aria-pressed="true" type="button">Участки</button><button data-tab="ends" aria-pressed="false" type="button">Окончания</button>',
    '<button data-tab="spec" aria-pressed="false" type="button">Спецификация</button></div>',
    '<div id="net-list" tabindex="0" role="region" aria-label="Расчёт сети"></div><div id="net-notes"></div>',
    '</section></div><footer><p id="net-status" role="status" aria-live="polite"></p><div class="net-tools">',
    button("report","Расчёт XLSX"),button("spec","Спецификация XLSX"),button("insert","Вставить в DWG","primary"),'</div></footer>',
    '<dialog id="net-edit" aria-labelledby="net-edit-title"><form id="net-editor">',
    '<h2 id="net-edit-title">Участок</h2><p id="net-segment" translate="no"></p>',
    '<label>Сечение<select id="net-custom"><option value="common">Как в сети</option>'+shapes+'</select></label>',
    '<div class="net-pair" id="net-dim">',entry("d","Ø или A, мм"),entry("h","B, мм"),'</div>',
    entry("zeta","Сумма местных сопротивлений Σζ"),'<small>Коэффициенты относятся к скорости на этом участке. Ноль означает осознанное исключение местных потерь.</small>',
    '<p id="net-edit-error" role="alert"></p><div class="net-tools">',button("discard","Отмена"),'<button class="primary" type="submit">Применить</button></div></form></dialog>',
    '<dialog id="net-placement" aria-labelledby="net-insert-title"><h2 id="net-insert-title">Спецификация в DWG</h2>',
    '<p>Вставка в модель на текущем слое. Укажите левый верхний угол таблицы в AutoCAD. Esc отменяет вставку.</p>',
    entry("scale","Множитель размера таблицы", "1"),'<div class="net-tools">',button("cancel-insert","Отмена"),button("place","Выбрать точку","primary"),'</div></dialog>'
  ].join("");
  const inputNames=["system","flow","limit","density","viscosity","roughness"];
  const defaults={medium:"air",system:"В1",component:0,flow:120,limit:4,density:"1,2",viscosity:"18,1",roughness:"0,1",
    size:{shape:"auto",width:160,height:100},flows:{},devices:{},zeta:{},sizes:{}};
  let session, settings=structuredClone(defaults), result, tab="segments", selected=null;
  let useExampleLabel=false;
  let revision=0, dirty=false, busy=false, loading=false, delay, serial=0, sending, conflict=false;
  const display = (msg,bad=false) => {
    by("status").textContent=msg;
    by("status").classList.toggle("net-bad",bad);
  };
  const sync = () => {
    const bad=!session||!result||dirty||busy||loading;
    window.modelTools?.sync(bad||conflict||window.studioNano?.stale(session),busy||loading);
    for(const k of ["copy","report","spec","insert"])by(k).disabled=bad;
    by("insert").disabled=bad||!session?.bound||conflict||!!window.studioNano?.stale(session);
    by("insert").title=session?.bound?"":tr("Для вставки считайте оси в DWG.");
    for(const k of ["demo","load","capture","close"])by(k).disabled=busy||loading;
    by("form").disabled=busy||loading||!session;
    by("list").inert=by("map").inert=busy||loading;
    for(const button of panel.querySelectorAll("[data-tab]"))button.disabled=busy||loading;
    panel.classList.toggle("net-stale",dirty);
    panel.setAttribute("aria-busy",String(loading||busy));
  };
  if(window.studioNano)window.addEventListener("cad-selection-change",sync);
  function showDimensions(shape,box,h) {
    by(box).hidden=shape!=="rect"&&shape!=="round";
    by(h).parentElement.hidden=shape!=="rect";
  }
  function fill() {
    for(const k of inputNames)by(k).value=settings[k];
    if(useExampleLabel)by("system").value=tr(settings.system);
    by("shape").value=settings.size.shape;
    by("width").value=settings.size.width??160;
    by("height").value=settings.size.height??100;
    showDimensions(settings.size.shape,"manual","height");
  }
  function getForm() {
    for(const k of inputNames){
      if(k==="system" && useExampleLabel)continue;
      settings[k]=by(k).value;
    }
    settings.size={shape:by("shape").value,width:by("width").value,height:by("height").value};
  }
  function graph() {
    const map=by("map");
    map.replaceChildren();
    const svg=(tag,attrs,parent=map,text)=>{
      const item=document.createElementNS("http://www.w3.org/2000/svg",tag);
      for(const [k,v] of Object.entries(attrs))item.setAttribute(k,v);
      if(text!==undefined)item.textContent=text;
      parent.append(item);
      return item;
    };
    const area=map.getBoundingClientRect();
    const w=Math.max(200,area.width), h=Math.max(160,area.height);
    map.setAttribute("viewBox",[0,0,w,h].join(" "));
    const vertices=result.topology.nodes;
    const spread=vertices.some(n=>n.xyz[2]!==vertices[0].xyz[2]);
    const raw=vertices.map(({id,xyz:[x,y,z]})=>[id,spread?x+.32*y:x,spread?y*.55+z:y]);
    const xs=raw.map(p=>p[1]),ys=raw.map(p=>p[2]);
    const left=Math.min(...xs),bottom=Math.min(...ys);
    const dx=Math.max(...xs)-left,dy=Math.max(...ys)-bottom;
    const scale=Math.min((w-85)/Math.max(dx,.001),(h-55)/Math.max(dy,.001));
    const pos=new Map(raw.map(([id,x,y])=>[id,[(w-dx*scale)/2+(x-left)*scale,(h+dy*scale)/2-(y-bottom)*scale]]));
    const compact=vertices.length>32;
    for(const r of result.segments) {
      const [x1,y1]=pos.get(r.start),[x2,y2]=pos.get(r.end);
      const group=svg("g",{class:"net-link"+(r.critical?" is-main":"")+(r.over?" is-over":""),
        role:"button","aria-label":tr("Участок")+" "+r.index+" · "+r.id+" · "+r.size,tabindex:0});
      svg("title",{},group,r.id+" · "+r.size+" · "+number(r.flow)+" "+tr("м³/ч"));
      svg("line",{x1,y1,x2,y2,class:"net-hit"},group);
      svg("line",{x1,y1,x2,y2,class:"net-trace"},group);
      if(!compact&&Math.hypot(x2-x1,y2-y1)>36){
        const x=(x1+x2)/2,y=(y1+y2)/2;
        svg("circle",{cx:x,cy:y,r:10,class:"net-index"},group);
        svg("text",{x,y:y+4,"text-anchor":"middle"},group,r.index);
      }
      group.onclick=()=>openEdge(r);
      group.onkeydown=e=>{
        if(e.key==="Enter"||e.key===" "){e.preventDefault();openEdge(r);}
      };
    }
    for(const {id,degree} of vertices) {
      const [x,y]=pos.get(id), root=id===result.topology.root;
      svg("circle",{cx:x,cy:y,r:root?6:degree===1?4:3,class:root?"net-feed":"net-node"});
      if(!compact||root||degree===1)svg("text",{x:x+(x>w*.65?-9:9),y:y-8,"text-anchor":x>w*.65?"end":"start",class:"net-name"},map,id);
    }
    by("path").textContent=result.topology.root+" → "+result.critical;
  }
  function openEdge(row) {
    if(dirty||busy||loading)return;
    selected=row;
    by("edit-title").textContent=tr("Участок")+" "+row.index;
    by("segment").textContent=[row.id,row.size,number(row.length,3)+" "+tr("м"),number(row.flow)+" "+tr("м³/ч")].join(" · ");
    const size=settings.sizes[row.id];
    by("custom").value=size?.shape||"common";
    by("d").value=size?.width||settings.size.width||160;
    by("h").value=size?.height||settings.size.height||100;
    by("zeta").value=settings.zeta[row.id]??"";
    showDimensions(by("custom").value,"dim","h");
    by("edit-error").textContent="";
    by("edit").showModal();
  }
  by("custom").onchange=()=>showDimensions(by("custom").value,"dim","h");
  by("discard").onclick=()=>by("edit").close();
  by("editor").onsubmit=async e=>{
    e.preventDefault();
    if(busy||loading||!selected)return;
    const next=structuredClone(settings), id=selected.id, shape=by("custom").value;
    if(shape==="common")delete next.sizes[id];
    else next.sizes[id]={shape,width:by("d").value,height:by("h").value};
    const z=by("zeta").value.trim();
    if(!z)delete next.zeta[id];
    else next.zeta[id]=z;
    const submit=e.target.querySelector("[type=submit]");
    submit.disabled=true;
    try {
      await apiCall("solve",{token:session.token,settings:next,rev:revision,save:false});
      if(!by("edit").open)return;
      settings=next;
      by("edit").close();
      changed(0);
    } catch (error) { by("edit-error").textContent=error.message; }
    finally { submit.disabled=false; }
  };
  function stats() {
    const list=[["Расход",number(result.flow,1),"м³/ч"],["Потери",number(result.pressure,1),"Па"],
      ["По оси",number(result.length,2),"м"],["Поверхность",number(result.surface,2),"м²"]];
    by("stats").replaceChildren(...list.map(([name,value,unit])=>{
      const cell=create("div");
      cell.append(create("span",name),create("strong",value),create("small",unit));
      return cell;
    }));
    by("notes").replaceChildren(...result.warnings.map(value=>create("p",value)));
    by("notes").hidden=!result.warnings.length;
  }
  function table() {
    const target=by("list");
    const scroll=target.scrollTop;
    const grid=create("table");
    const header=grid.createTHead().insertRow();
    const model={
      segments:["№","Узлы","Сечение, мм","Длина, м","м³/ч","м/с","Σζ","Па/м","Па"],
      ends:["Узел","Расход, м³/ч","Устройство, Па","Путь, Па","Невязка, Па"],
      spec:["Поз.","Наименование","Размер, мм","Ед.","Количество","Площадь, м²"]
    };
    for(const name of model[tab]){
      const cell=create("th",name);
      cell.scope="col";
      header.append(cell);
    }
    const body=grid.createTBody();
    for(const [index,row] of result[tab].entries()){
      const line=body.insertRow();
      const add=(value,css="")=>{
        const cell=line.insertCell();
        cell.className=css;
        if(typeof value==="string"||typeof value==="number")cell.textContent=value;
        else cell.append(value);
        return cell;
      };
      if(tab==="segments"){
        line.classList.toggle("net-critical",row.critical);
        const selector=create("button",row.size,"net-select");
        selector.type="button";
        selector.setAttribute("aria-label",tr("Участок")+" "+row.index+" · "+row.size);
        selector.onclick=()=>openEdge(row);
        add(row.index);add(row.start+" → "+row.end);add(selector);
        add(number(row.length,3));add(number(row.flow,2));add(number(row.velocity),row.over?"net-bad":"");
        add(number(row.zeta));add(number(row.rate,3));add(number(row.loss));
      }else if(tab==="ends"){
        add(row.id);
        for(const [field,title] of [["flows","Расход, м³/ч"],["devices","Устройство, Па"]]){
          const input=create("input");
          input.dataset.key=field+"-"+row.id;
          input.setAttribute("aria-label",row.id+" "+tr(title));
          input.inputMode="decimal";
          input.placeholder=String(field==="flows"?settings.flow:0);
          input.value=settings[field][row.id]??"";
          input.oninput=()=>{
            if(input.value.trim())settings[field][row.id]=input.value;
            else delete settings[field][row.id];
            changed();
          };
          add(input);
        }
        add(number(row.pressure));add(number(row.balance));
        line.classList.toggle("net-critical",row.id===result.critical);
      }else{
        add(index+1);add(row.name);add(row.size);add(row.unit);add(number(row.quantity,3));add(number(row.surface,3));
      }
    }
    const focused=target.contains(document.activeElement)?document.activeElement:null;
    const cursor=focused?.selectionStart;
    const key=focused?.dataset.key;
    target.replaceChildren(grid);
    target.scrollTop=scroll;
    if(key){
      const input=Array.from(target.querySelectorAll("input")).find(e=>e.dataset.key===key);
      if(input){input.focus({preventScroll:true});if(cursor!=null)input.setSelectionRange(cursor,cursor);}
    }
  }
  function redraw() {
    const t=result.topology;
    by("groups").hidden=t.components.length<2;
    by("component").replaceChildren(...t.components.map((_,i)=>new Option(String(i+1)+" / "+t.components.length,String(i))));
    by("component").value=String(t.component);
    by("root").dir="ltr";
    by("root").replaceChildren(...t.nodes.map(n=>new Option(n.id+" · "+n.xyz.map(c=>number(c,1)).join(" / "),n.id)));
    by("root").value=t.root;
    by("root").disabled=t.fixedRoot;
    graph();
    stats();
    table();
  }
  function notice() {
    if(conflict)return display("Сеть изменена в другом окне. Сохраните свою копию и перечитайте оси.",true);
    if(session.bound)return display(revision?tr("Сохранено")+" · "+revision:"Расчёт привязан к выбранным осям.");
    display(session.origin==="manual"?"Локальная копия. Сохраните изменения в файл.":"Учебный пример. Для расчёта своего проекта выделите оси и нажмите «Считать DWG».");
  }
  function changed(wait=380) {
    dirty=true;
    if(session&&!session.bound)unsaved=true;
    serial++;
    clearTimeout(delay);
    display("Пересчёт…");
    showDimensions(by("shape").value,"manual","height");
    sync();
    delay=setTimeout(()=>void calculate(),wait);
  }
  async function calculate() {
    clearTimeout(delay);
    if(!session||!dirty)return true;
    while(sending){
      const before=serial;
      await sending;
      if(before!==serial)return false;
      if(!dirty)return true;
    }
    const ticket=serial;
    const raw={token:session.token,settings:structuredClone(settings),rev:revision,save:session.bound&&!conflict};
    sending=(async()=>{
      try{
        let data;
        try{data=await apiCall("solve",raw);}
        catch(error){
          if(error.code!=="conflict")throw error;
          conflict=true;
          data=await apiCall("solve",{...raw,save:false});
        }
        revision=data.rev;
        if(ticket!==serial)return false;
        result=data.result;
        dirty=false;
        redraw();
        notice();
        return true;
      }catch(error){
        if(ticket===serial)display(error.message,true);
        return false;
      }finally{sync();}
    })();
    try{return await sending;}finally{sending=null;}
  }
  async function changeView(node,desired) {
    if(busy||loading||!result)return;
    loading=true;
    sync();
    const rootChange=node===by("root");
    try {
      if(dirty&&!(await calculate()))return;
      const previous=settings;
      let next=structuredClone(settings);
      if(rootChange){
      // Changing the root only invalidates a demand on the new root itself.
      if((settings.flows[desired]!=null||settings.devices[desired]!=null)
          && !window.confirm(tr("Выбранное окончание станет точкой подключения. Убрать его расход и сопротивление?"))){
        return;
      }
        next.root=desired;
        delete next.flows[desired]; delete next.devices[desired];
      }else{
        const active=Number(desired);
        const {parts={},...current}=settings;
        const updated={...parts,[settings.component]:current};
        next={...structuredClone(defaults),...updated[active],component:active,parts:updated};
        delete next.parts[active];
      }
      const priorUnsaved=unsaved;
      settings=next;
      changed(0);
      if(!(await calculate())){
        settings=previous;
        dirty=false;
        unsaved=priorUnsaved;
      }else fill();
    } finally {
      by("root").value=result.topology.root;
      by("component").value=String(result.topology.component);
      loading=false;
      sync();
    }
  }
  by("form").oninput=e=>{
    if(e.target===by("root")||e.target===by("component"))return void changeView(e.target,e.target.value);
    if(e.target===by("system"))useExampleLabel=false;
    getForm();
    changed();
  };
  by("solve").onclick=()=>{getForm();changed(0);};
  by("form").onkeydown=e=>{
    if(e.key==="Enter"&&e.target.tagName==="INPUT"){e.preventDefault();getForm();changed(0);}
  };
  for(const item of panel.querySelectorAll("[data-tab]")){
    item.onclick=()=>{
      tab=item.dataset.tab;
      for(const btn of panel.querySelectorAll("[data-tab]"))btn.setAttribute("aria-pressed",String(btn===item));
      if(result)table();
    };
  }
  let unsaved=false;
  async function leave() {
    if(busy||loading)return false;
    if(dirty&&!(await calculate())){
      if(loading||busy||sending)return false;
      return window.confirm(tr("Не удалось сохранить расчёт. Отказаться от последних изменений?"));
    }
    return !conflict&&!unsaved || window.confirm(tr("Сменить сеть без сохранения локальной копии?"));
  }
  async function open(body) {
    if(session&&!(await leave()))return;
    if(loading||busy)return;
    loading=true;
    sync();
    display("Чтение сети…");
    try {
      if(body.origin==="selection")body.document=(await api("/api/cad")).document;
      const data=await apiCall("open",body);
      session=data;
      result=data.result;
      settings={...structuredClone(defaults),...data.settings};
      useExampleLabel=data.origin==="example" && settings.system===defaults.system;
      revision=data.rev;
      dirty=conflict=unsaved=false;
      serial++;
      fill();
      by("source").textContent=data.bound?data.drawing+" · "+tr("Выделение DWG"):
        tr(data.origin==="manual"?"Локальная копия":"Учебный пример");
      redraw();
      notice();
    }catch(error){display(error.message,true);}
    finally{loading=false;sync();}
  }
  document.addEventListener("studio-language",()=>{
    if(useExampleLabel)by("system").value=tr(settings.system);
    if(session?.origin==="example")by("source").textContent=tr("Учебный пример");
    if(result&&!loading&&!busy&&!dirty)redraw();
  });
  by("capture").onclick=()=>open({origin:"selection"});
  by("demo").onclick=()=>open({origin:"example"});
  by("load").onclick=()=>by("file").click();
  by("file").onchange=async()=>{
    const file=by("file").files[0];
    by("file").value="";
    if(!file)return;
    try{
      if(file.size>380000)throw Error(tr("Слишком большой файл."));
      await open({origin:"manual",model:JSON.parse(await file.text())});
    }catch{display("Откройте JSON сети CadStudio.",true);}
  };
  function save(blob,name) {
    const a=create("a");
    a.href=URL.createObjectURL(blob);
    a.download=name;
    panel.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }
  async function send(action,kind) {
    if(busy||loading||dirty||!result)return;
    busy=true;sync();
    const raw={token:session.token,settings,digest:result.digest,kind,rev:revision};
    try {
      if(action==="copy"){
        const data=await apiCall("copy",raw);
        save(new Blob([JSON.stringify(data)],{type:"application/json"}),"CadStudio-Network.json");
        // Keep the close confirmation: the file picker can be cancelled.
      }else if(action==="xlsx"){
        const response=await fetch("/api/network/xlsx",{method:"POST",
          headers:{"X-Local-Token":localKey,"Content-Type":"application/json"},body:JSON.stringify(raw)});
        if(!response.ok)throw Error((await response.json()).error);
        save(await response.blob(),kind==="spec"?"CadStudio-Spec.xlsx":"CadStudio-Calculation.xlsx");
      }else{
        display("Укажите точку в модели AutoCAD. Esc отменяет вставку.");
        const data=await apiCall("insert",{...raw,confirm:true,scale:by("scale").value});
        display(tr("Вставлено строк")+" "+data.count);
        return;
      }
      display("Файл подготовлен.");
    }catch(error){
      if(error.code==="conflict")conflict=true;
      display(error.message,true);
    }
    finally{busy=false;sync();}
  }
  by("copy").onclick=()=>send("copy");
  by("report").onclick=()=>send("xlsx","report");
  by("spec").onclick=()=>send("xlsx","spec");
  by("insert").onclick=()=>by("placement").showModal();
  by("cancel-insert").onclick=()=>by("placement").close();
  by("place").onclick=()=>{by("placement").close();void send("insert");};
  window.networkCanClose=leave;
  by("close").onclick=async()=>{if(await leave())window.closeUtility();};
  let resize;
  new ResizeObserver(()=>{
    clearTimeout(resize);resize=setTimeout(()=>{if(result)graph();},100);
  }).observe(by("map"));
  window.modelTools?.mount("air",open,()=>({token:session.token,settings,rev:revision,digest:result.digest}),display);
  const last=source?.last;
  if(last?.origin==="example")await open(last);
  else if(last?.paths)await open({origin:"selection",last});
  else await open({origin:"example"});
};
