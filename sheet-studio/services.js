"use strict";

window.networkCanClose=()=>true;

window.openNetwork=async function openServices(){
  const medium=new URLSearchParams(location.search).get("tool");
  const water=medium==="water";
  const name=water?"Водоснабжение":"Канализация";
  const panel=document.getElementById("network-root");
  const by=k=>document.getElementById("net-"+k);
  const tr=value=>window.studioLanguage?.translate(value)||value;
  const {terminalName}=window.studioLanguage;
  const call=(action,body)=>api("/api/network/"+action,body);
  const clone=structuredClone;
  const el=(tag,value,css)=>{
    const node=document.createElement(tag);
    if(value!=null)node.textContent=value;
    if(css)node.className=css;
    return node;
  };
  const fmt=(value,digits=3)=>value==null?"·":Number(value).toLocaleString(document.documentElement.lang||"ru",{maximumFractionDigits:digits});
  const field=(k,label,max=0)=>'<label><span id="label-'+k+'">'+label+'</span><input id="net-'+k+
    '" translate="no" autocomplete="off" '+(max?'maxlength="'+max+'"':'inputmode="decimal" maxlength="24"')+'></label>';
  const select=(k,label,options="")=>'<label><span>'+label+'</span><select id="net-'+k+'">'+options+'</select></label>';
  const btn=(k,value,css="secondary")=>'<button type="button" class="'+css+'" id="net-'+k+'">'+value+'</button>';
  const pair=(a,b)=>'<div class="net-pair">'+a+b+'</div>';
  const tabs=items=>items.map(([id,text],i)=>'<button type="button" data-tab="'+id+'" aria-pressed="'+(i===0)+'">'+text+'</button>').join("");
  const inputNames=["system","tag","riser","flow","series","material","originZ","projection","drawScale",
    ...(water?["limit","supply","free","equipment","reserve","density","viscosity","roughness"]:
    ["mode","slope","depth","minimum","manning"])];
  const mainParams=water?[
    pair(field("flow","На точку, л/с"),field("limit","Предел, м/с")),
    pair(field("supply","На вводе, м"),field("free","У прибора, м")),
    pair(field("equipment","Оборудование, м"),field("reserve","Запас, %")),
    '<details><summary>Вода и трубы</summary>',field("originZ","Смещение Z, м"),
    field("density","Плотность, кг/м³"),field("viscosity","Вязкость, мПа·с"),field("roughness","Шероховатость, мм")
  ]:[
    select("mode","Режим",'<option value="design">Рассчитать отметки</option><option value="check">Проверить 3D-оси</option>'),
    pair(field("originZ","Лоток выпуска, м"),field("slope","Уклон, м/м")),
    pair(field("flow","На точку, л/с"),field("depth","Предел h/D")),
    pair(field("minimum","Мин. скорость, м/с"),field("manning","Маннинг n")),
    '<details><summary>Трубы</summary>'
  ];
  panel.classList.add("services");
  panel.innerHTML=[
    '<div class="net-head"><div><h1>'+name+'</h1><p id="net-source" translate="no"></p></div><div class="net-tools">',
    btn("capture","Считать DWG","primary"),btn("demo","Пример"),btn("load","Открыть"),btn("copy","Сохранить копию"),
    '<input type="file" id="net-file" aria-label="Открыть сеть" hidden accept=".json">',btn("close","Закрыть"),'</div></div>',
    '<div class="net-main"><aside aria-label="Исходные данные"><fieldset id="net-form"><legend>Параметры сети</legend>',
    pair(select("system","Система"),field("tag","Обозначение",28)),
    '<label id="net-groups" hidden>Сеть<select id="net-component"></select></label>',
    select("root",water?"Точка подключения":"Выпуск"),field("riser","Стояк",24),
    ...mainParams,field("series","Ряд внутренних Ø, мм",500),field("material","Материал",40),
    '<small>Разделите диаметры пробелами. Укажите фактические внутренние размеры.</small></details>',
    '<details><summary>Оформление</summary>',field("drawScale","Масштаб оформления 1 к"),
    select("projection","Проекция",'<option value="right">Вправо</option><option value="left">Влево</option>'),'</details>',
    pair(btn("solve","Пересчитать"),btn("reset","Вернуть ввод")),
    '<p class="net-hint">Укажите расчётные расходы у приборов. Щёлкните участок на схеме для изменения диаметра.</p></fieldset>',
    '<details><summary>Как считается</summary><p>На участках суммируются введённые нагрузки. Одновременность использования приборов задаётся в расчётных расходах.</p>',
    water?'<p>Потери по Дарси и Вейсбаху. Вязкость в мПа·с. В1 и Т3 учитывают подъём от ввода до точки. Для Т4 задайте перепад на ветви и потери остального контура.</p>':
    '<p>По плану отметки лотков возрастают от выпуска. В 3D программа читает отметки осей и вычитает половину диаметра. Для равномерного самотёка используется формула Маннинга. Стояки проверяйте отдельно.</p>',
    '<p>Примеры и диаметры служат для предварительного расчёта. Уточните данные до выпуска.</p></details></aside>',
    '<section class="net-work" aria-label="Результаты"><div id="net-stats"></div>',
    '<div class="net-image"><div class="svc-bar"><div role="group" aria-label="Проекция">',
    btn("plan","План","svc-mode"),btn("axon","Аксонометрия","svc-mode"),'</div>',
    '<span id="net-legend"></span>',btn("expand","Чертёж ↗","svc-mode"),'</div>',
    '<svg role="group" id="net-map" aria-label="Сеть и расчётная ветвь"></svg></div>',
    '<div class="net-tabs" role="group" aria-label="Таблицы сети">',
    tabs([["segments","Участки"],["ends","Приборы"],["spec","Спецификация"],...(water?[["pump","Насосы"]]:[]),["issues","Проверки"]]),
    '</div><div id="net-list" tabindex="0" role="region" aria-label="Расчёт сети"></div>',
    '<div id="net-notes"></div></section></div>',
    '<footer><p id="net-status" role="status" aria-live="polite"></p><div class="net-tools">',
    btn("report","Расчёт XLSX"),btn("spec","Спецификация XLSX"),btn("insert","Вставить в DWG","primary"),'</div></footer>',
    '<dialog id="net-edit" aria-labelledby="net-edit-title"><form id="net-editor">',
    '<h2 id="net-edit-title"></h2><p id="net-subtitle" translate="no"></p><div id="net-editor-body"></div>',
    '<p id="net-edit-error" role="alert"></p><div class="net-tools">',btn("discard","Отмена"),'<button type="submit" class="primary">Применить</button></div></form></dialog>',
    '<dialog id="net-placement" aria-labelledby="net-ins-title"><h2 id="net-ins-title">Вставить в DWG</h2>',
    select("kind","Что добавить",'<option value="plan">План с приборами</option><option value="axon">Аксонометрия</option><option value="markers">Приборы и стояк на осях</option><option value="axes">3D-оси по расчёту</option><option value="spec">Спецификация</option>'),
    '<p id="net-instruction"></p><p id="net-place-warning" class="net-bad"></p><div class="net-tools">',
    btn("cancel-insert","Отмена"),btn("place","Выбрать точку","primary"),'</div></dialog>',
    '<dialog id="net-large" aria-labelledby="net-view-title"><div class="net-tools"><h2 id="net-view-title">Предпросмотр</h2>',
    btn("minus","Уменьшить масштаб"),btn("plus","Увеличить масштаб"),btn("fit","Целиком"),btn("done","Закрыть","primary"),'</div>',
    '<div id="net-paper" tabindex="0" role="region" aria-label="Чертёж"><svg role="img" aria-label="Схема"></svg></div></dialog>',
    '<dialog id="net-curve" aria-labelledby="net-curve-name"><h2 id="net-curve-name" translate="no"></h2>',
    '<p id="net-curve-info"></p><svg role="img" viewBox="0 0 530 300" aria-label="Характеристика насоса"></svg>',
    '<p id="net-curve-note"></p><p id="net-curve-source" translate="no"></p>',
    '<div class="net-tools">',btn("curve-copy","Скачать точки TXT"),btn("curve-close","Закрыть","primary"),'</div></dialog>'
  ].join("");
  let session,settings,revision,views,result,busy=false,dirty=false,unsaved=false,conflict=false;
  let delay,active="segments",view="plan",zoom=1,editor;
  const buttons=()=>Array.from(panel.querySelectorAll("button[data-tab]"));
  const status=(msg,err=false)=>{
    by("status").textContent=msg;
    by("status").classList.toggle("net-bad",err);
  };
  function sync(){
    const stale=busy||!session||dirty;
    window.modelTools?.sync(stale||conflict||window.studioNano?.stale(session),busy);
    for(const k of ["demo","capture","load","close"])by(k).disabled=busy;
    for(const k of ["copy","report","spec","expand","plan","axon"])by(k).disabled=stale;
    by("reset").disabled=!dirty;
    by("insert").disabled=stale||!session?.bound||conflict||!!window.studioNano?.stale(session);
    by("insert").title=session?.bound?"":tr("Для вставки считайте оси в DWG.");
    by("form").disabled=busy||!session;
    by("list").inert=by("map").inert=stale;
    for(const button of buttons())button.disabled=stale;
    panel.classList.toggle("net-stale",dirty);
    panel.setAttribute("aria-busy",String(busy));
  }
  if(window.studioNano)window.addEventListener("cad-selection-change",sync);
  function reportState(){
    if(conflict)return status("Сеть изменена в другом окне. Сохраните свою копию и перечитайте оси.",true);
    if(session.bound&&session.markers&&session.restored)return status("Восстановлен расчёт по осям. Сверьте приборы и расходы с блоками в модели.");
    if(session.bound)return status(revision?tr("Сохранено")+" · "+revision:"Расчёт привязан к выбранным осям.");
    status(session.origin==="manual"?"Локальная копия. Сохраните изменения в файл.":"Учебный пример. Для расчёта своего проекта выделите оси и нажмите «Считать DWG».");
  }
  const opts=(k,options,value)=>{
    by(k).replaceChildren(...options.map(([id,label])=>new Option(label,id)));
    by(k).value=value;
  };
  function hints(){
    if(water){
      const ret=by("system").value==="Т4";
      by("supply").disabled=ret;
      document.getElementById("label-free").textContent=ret?"Перепад, м":"У прибора, м";
    }else{
      document.getElementById("label-originZ").textContent=by("mode").value==="check"?"Смещение Z, м":"Лоток выпуска, м";
      document.getElementById("label-slope").textContent=by("mode").value==="check"?"Мин. уклон, м/м":"Уклон, м/м";
    }
  }
  function fill(){
    const t=result.topology;
    opts("system",session.systems.map(k=>[k,tr(k)]),result.code);
    by("groups").hidden=t.components.length<2;
    opts("component",t.components.map((_,i)=>[String(i),(i+1)+" / "+t.components.length]),String(t.component));
    by("root").dir="ltr";
    opts("root",t.nodes.map(p=>[p.id,p.id+" · "+p.xyz.map(c=>fmt(c,1)).join(" / ")]),t.root);
    const values={...session.defaults,...settings,system:result.code};
    if(!water)values.mode=result.design.mode;
    for(const key of inputNames)by(key).value=values[key]??"";
    hints();
  }
  function readForm(){
    const next=clone(settings);
    for(const key of inputNames)next[key]=by(key).value;
    return next;
  }
  function decimal(key,min,max,optional=false){
    const node=by(key);
    if(!node||node.disabled)return;
    const value=node.value.trim().replace(",",".");
    const valid=(optional&&!value)||(/^[+-]?(?:\d{1,12}(?:\.\d{0,12})?|\.\d{1,12})$/.test(value)&&
      Number(value)>=min&&Number(value)<=max);
    node.setAttribute("aria-invalid",String(!valid));
    if(!valid){
      const title=document.getElementById("label-"+key).textContent;
      throw Error(title+" · "+fmt(min,6)+" … "+fmt(max,6));
    }
  }
  function validateFields(){
    const ranges={originZ:[-10000,10000],flow:[.0001,5000],drawScale:[.1,1000],
      limit:[.01,30],free:[0,2000],supply:[0,2000],equipment:[0,2000],reserve:[0,100],density:[100,2000],
      roughness:[0,50],viscosity:[.01,1000],slope:[.00001,1],depth:[.05,.9],minimum:[0,15],manning:[.001,.25]};
    for(const [key,limits] of Object.entries(ranges))decimal(key,...limits);
  }
  function saveFile(blob,name){
    const a=el("a");
    a.href=URL.createObjectURL(blob);a.download=name;
    panel.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }
  function payload(){
    return {token:session.token,rev:revision,settings,digest:result.digest};
  }
  async function commit(candidate,dialog=false){
    if(busy||!session)return false;
    clearTimeout(delay);
    const focus=document.activeElement;
    const cursor=focus?.tagName==="INPUT"?[focus.selectionStart,focus.selectionEnd]:null;
    busy=true;sync();status("Пересчёт…");
    try{
      const data={...payload(),settings:candidate,save:session.bound&&!conflict};
      let update;
      try{update=await call("solve",data);}
      catch(error){
        if(error.code!=="conflict")throw error;
        conflict=true;
        update=await call("solve",{...data,save:false});
      }
      settings=candidate;
      result=update.result;revision=update.rev;views=update.views;
      dirty=false;unsaved=!session.bound||conflict;
      render();reportState();
      return true;
    }catch(error){
      if(dialog){by("edit-error").textContent=error.message;reportState();}
      else status(error.message,true);
      return false;
    }finally{
      busy=false;sync();
      if(!dialog&&cursor&&document.activeElement===document.body&&focus.isConnected){
        focus.focus({preventScroll:true});focus.setSelectionRange(...cursor);
      }
    }
  }
  async function flush(){
    if(!dirty)return !busy;
    try{validateFields();}catch(error){status(error.message,true);sync();return false;}
    return commit(readForm());
  }
  async function leave(){
    if(busy||by("edit").open||by("placement").open)return false;
    if(dirty&&!(await flush())){
      if(busy)return false;
      if(!window.confirm(tr("Не удалось сохранить расчёт. Отказаться от последних изменений?")))return false;
    }
    return !unsaved||window.confirm(tr("Сменить сеть без сохранения локальной копии?"));
  }
  window.networkCanClose=leave;
  async function open(body){
    if(busy||session&&!(await leave()))return;
    if(busy)return;
    clearTimeout(delay);
    busy=true;sync();status("Чтение сети…");
    try{
      if(body.origin==="selection")body.document=(await api("/api/cad")).document;
      const data=await call("open",{...body,medium});
      session=data;result=data.result;views=data.views;settings=data.settings;revision=data.rev;
      dirty=unsaved=conflict=false;
      active="segments";
      by("source").textContent=data.bound?data.drawing+" · "+tr("Выделение DWG"):
        tr(data.origin==="manual"?"Локальная копия":"Учебный пример");
      fill();render();reportState();
    }catch(error){status(error.message,true);}
    finally{busy=false;sync();}
  }
  by("capture").onclick=()=>open({origin:"selection"});
  by("demo").onclick=()=>open({origin:"example"});
  by("close").onclick=async()=>{if(await leave())window.closeUtility();};
  by("load").onclick=()=>by("file").click();
  by("file").onchange=async e=>{
    const file=e.target.files[0];e.target.value="";
    if(!file)return;
    try{
      if(file.size>380000)return status("Слишком большой файл.",true);
      await open({origin:"manual",model:JSON.parse(await file.text())});
    }catch{status("Откройте JSON сети CadStudio.",true);}
  };
  by("solve").onclick=()=>{dirty=true;void flush();};
  by("reset").onclick=()=>{
    clearTimeout(delay);dirty=false;fill();sync();reportState();
    for(const input of by("form").querySelectorAll("[aria-invalid]"))input.removeAttribute("aria-invalid");
  };
  by("form").onkeydown=e=>{
    if(e.key==="Enter"&&e.target.tagName==="INPUT"){e.preventDefault();void flush();}
  };
  by("form").oninput=async e=>{
    const target=e.target;
    if(busy||!session)return;
    clearTimeout(delay);
    if([by("system"),by("root"),by("component"),by("mode")].includes(target)){
      const value=target.value;
      target.value=target===by("system")?result.code:target===by("root")?result.topology.root:
        target===by("component")?String(result.topology.component):result.design.mode;
      if(!(await flush()))return;
      let next=clone(settings);
      if(target===by("component")){
        const {parts={},...previous}=next;
        const id=Number(value);
        const saved={...parts,[result.topology.component]:previous};
        next={...(saved[id]||{medium,component:id}),parts:saved};
        delete next.parts[id];
      }else if(target===by("root")){
        if(next.fixtures?.[value]&&!window.confirm(tr("Выбранное окончание станет точкой подключения. Убрать его расход и сопротивление?")))return;
        if(next.fixtures)delete next.fixtures[value];
        next.root=value;
      }else if(target===by("system")){
        if(!window.confirm(tr("Сменить систему? Типы подключений, напоры и каталог насосов будут сброшены. Расходы сохранятся.")))return;
        next.system=value;
        for(const v of Object.values(next.fixtures||{})){
          v.kind="point";delete v.name;delete v.free;
        }
        if(water){
          next.free=value==="Т4"?0:10;next.supply=0;next.catalog="";
        }
      }else{
        next.origins??={};
        next.origins[result.design.mode]=next.originZ??result.design.originZ;
        next.mode=value;
        next.originZ=next.origins[value]??0;
      }
      await commit(next);
      fill();
      return;
    }
    dirty=true;hints();sync();status("Пересчёт…");
    delay=setTimeout(()=>void flush(),550);
  };

  function modal(title,subtitle,html,apply){
    if(dirty||busy)return;
    editor=apply;
    by("edit-title").textContent=title;
    by("subtitle").textContent=subtitle;
    by("editor-body").innerHTML=html;
    by("edit-error").textContent="";
    by("edit").showModal();
  }
  by("discard").onclick=()=>by("edit").close();
  by("edit").oncancel=e=>{if(busy)e.preventDefault();};
  by("editor").onsubmit=async e=>{
    e.preventDefault();
    if(busy||!editor)return;
    const candidate=clone(settings);
    const submit=e.target.querySelector("[type=submit]");
    submit.disabled=by("discard").disabled=true;
    try{
      editor(candidate);
      by("editor-body").inert=true;
      if(await commit(candidate,true))by("edit").close();
    }catch(error){by("edit-error").textContent=error.message;}
    finally{
      by("editor-body").inert=false;
      submit.disabled=by("discard").disabled=false;
    }
  };
  function editPipe(row){
    if(dirty||busy)return;
    const current=settings.pipes?.[row.id]||{};
    const secondary=water?"zeta":"slope";
    modal(tr("Участок")+" "+row.index,row.id+" · "+fmt(row.length)+" "+tr("м")+" · "+row.size,
      field("diameter","Внутренний Ø, мм")+'<small>Оставьте диаметр пустым для автоподбора.</small>'+
      (water?field("zeta","Сумма местных сопротивлений Σζ"):
       row.vertical?'<p>Пропускную способность стояка следует проверить отдельно.</p>':
       field("slope-override",result.design.mode==="check"?"Мин. уклон, м/м":"Уклон, м/м"))+
      '<p id="net-row-details"></p>',next=>{
        decimal("diameter",3,3000,true);
        if(water)decimal("zeta",0,10000,true);
        else decimal("slope-override",.00001,1,true);
        const override={};
        const d=by("diameter").value.trim();
        const value=by(water?"zeta":"slope-override")?.value.trim();
        if(d)override.d=d;
        if(value)override[secondary]=value;
        next.pipes??={};
        if(Object.keys(override).length)next.pipes[row.id]=override;
        else delete next.pipes[row.id];
      });
    by("diameter").value=current.d??"";
    by("diameter").placeholder=String(row.diameter);
    const other=by(water?"zeta":"slope-override");
    if(other)other.value=current[secondary]??"";
    by("row-details").textContent=(water?"Re "+fmt(row.re,0)+" · λ "+fmt(row.friction,5)+" · "+fmt(row.loss)+" Па":
       "h/D "+fmt(row.depth)+" · Q "+fmt(row.capacity)+" л/с")+(row.issues.length?" · "+row.issues.join(". "):"");
  }
  function editFixture(row){
    if(dirty||busy)return;
    const current=settings.fixtures?.[row.id]||{};
    const map={"В1":["rain","drain","circ"],"Т3":["wc","rain","drain","circ"],"К1":["tap","circ"]};
    const allowed=Object.entries(session.fixtures).filter(([id])=>{
      if(result.code==="Т4")return ["point","circ","custom"].includes(id);
      if(result.code==="К2")return ["point","rain","drain","custom"].includes(id);
      return !map[result.code].includes(id);
    });
    modal(tr("Приборы")+" · "+row.id,systemCaption()+" · "+fmt(row.z)+" "+tr("м"),
      select("device","Тип прибора")+field("device-name","Наименование",40)+
      pair(field("count","Количество"),field("unit-flow","На один, л/с"))+
      (water?field("device-head",result.code==="Т4"?"Перепад, м":"У прибора, м"):"")+
      '<p>Пустые поля расхода и напора используют параметры сети.</p>',next=>{
        decimal("count",1,10000);
        decimal("unit-flow",.0001,5000,true);
        if(water)decimal("device-head",0,2000,true);
        const device={kind:by("device").value,count:by("count").value};
        if(device.kind==="custom")device.name=by("device-name").value;
        if(by("unit-flow").value.trim())device.flow=by("unit-flow").value;
        if(water&&by("device-head").value.trim())device.free=by("device-head").value;
        next.fixtures??={};next.fixtures[row.id]=device;
      });
    opts("device",allowed.map(([id,text])=>[id,tr(text)]),row.kind);
    const custom=()=>{by("device-name").parentElement.hidden=by("device").value!=="custom";};
    by("device").onchange=custom;custom();
    by("device-name").value=current.name||"";
    by("count").value=row.count;
    by("unit-flow").value=current.flow??"";
    by("unit-flow").placeholder=String(settings.flow??session.defaults.flow);
    if(water){
      by("device-head").value=current.free??"";
      by("device-head").placeholder=String(settings.free??session.defaults.free);
    }
  }
  function editCatalog(){
    modal(tr("Каталог насосов"),"Q, м³/ч · H, м",
      '<label>Точки из каталога<textarea translate="no" id="net-curves" rows="9" maxlength="24000" spellcheck="false"></textarea></label>'+
      '<p>Одна строка на точку. Марка, Q в м³/ч и H в метрах через точку с запятой или табуляцию. Можно вставить три столбца из Excel.</p>'+
      '<label>Файл CSV или TSV<input id="net-csv" type="file" accept=".csv,.tsv,.txt"></label>'+
      btn("clear-catalog","Сбросить каталог"),next=>{next.catalog=by("curves").value;});
    by("curves").placeholder="Модель;Q;H\n…";
    by("curves").value=settings.catalog||"";
    by("clear-catalog").onclick=()=>{by("curves").value="";};
    by("csv").onchange=async e=>{
      const file=e.target.files[0],area=by("curves");
      if(!file)return;
      if(file.size>96000)return by("edit-error").textContent=tr("Слишком большой файл.");
      try{
        const data=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
        if(data.length>24000)throw Error();
        area.value=data;
      }catch{by("edit-error").textContent="Проверьте размер и кодировку UTF-8.";}
    };
  }
  function stats(){
    const values=water?[
      ["Расход",result.flow,"л/с"],["Доп. напор",result.head,"м"],["Требуется",result.required,"м"],["Длина",result.length,"м"]]:
    [["Расход",result.flow,"л/с"],["Лоток выпуска",result.outlet,"м"],["Стояк",result.vertical,"м"],["Длина",result.length,"м"]];
    by("stats").replaceChildren(...values.map(([k,v,unit])=>{
      const box=el("div");box.append(el("span",k),el("strong",fmt(v)),el("small",unit));return box;
    }));
    const i=result.segments.filter(row=>row.issues.length).length;
    by("legend").textContent=water?tr("Расчётная ветвь")+" · "+result.critical:
      tr("Проверьте участки")+" · "+i;
    const warnings=result.warnings;
    by("notes").hidden=!warnings.length;
    if(warnings.length){
      const note=el("button",tr(warnings[0])+(warnings.length>1?"  +"+(warnings.length-1):""));
      note.type="button";note.onclick=()=>setTab("issues");by("notes").replaceChildren(note);
    }
  }
  function action(value,fn,title){
    const button=el("button",value,"net-select");
    button.type="button";button.onclick=fn;
    if(title)button.setAttribute("aria-label",title);
    return button;
  }
  function table(){
    const target=by("list"),pos=target.scrollTop,horizontal=target.scrollLeft;
    const grid=el("table"),head=grid.createTHead().insertRow(),body=grid.createTBody();
    const columns=names=>{for(const title of names){const cell=el("th",title);cell.scope="col";head.append(cell);}};
    const add=(values,css)=>{
      const line=body.insertRow();line.className=css||"";
      for(const value of values){
        const cell=line.insertCell();
        if(value instanceof Node)cell.append(value);
        else cell.textContent=value??"·";
      }
    };
    target.replaceChildren();
    if(active==="segments"){
      columns(["№","Поток","D вн., мм","Длина, м","л/с",...(water?
        ["м/с","Σζ","Потери, м","От ввода, м","Па/м"]:["Уклон","Лоток нач.","Лоток кон.","h/D","м/с","Q макс., л/с"])]);
      for(const row of result.segments){
        const button=action(row.size,()=>editPipe(row),tr("Участок")+" "+row.index+" · "+row.size);
        const dir=(result.reverse?[row.end,row.start]:[row.start,row.end]).join(" → ");
        const badge=row.issues.length?el("span","! "+row.index,"net-bad"):row.index;
        add([badge,dir,button,fmt(row.length),fmt(row.flow),...(water?
          [fmt(row.velocity),fmt(row.zeta),fmt(row.headLoss,4),fmt(row.accumulated),fmt(row.rate,1)]:
          [row.vertical?tr("Стояк"):fmt(row.slope,5),fmt(row.invertIn),fmt(row.invertOut),fmt(row.depth),fmt(row.velocity),fmt(row.capacity)])],
          row.blocked?"svc-block":row.critical?"net-critical":"");
      }
    }else if(active==="ends"){
      columns(["Узел","Прибор","Кол-во","На один, л/с","Итого, л/с",water?"Z, м":"Лоток, м",
        ...(water?["Потери, м","Требуется, м","Невязка, м"]:["Путь от выпуска"])]);
      for(const r of result.ends){
        const name=terminalName(r);
        const button=action(name,()=>editFixture(r),r.id+" · "+name);
        button.setAttribute("translate","no");
        add([r.id,button,
          r.count,fmt(r.unitFlow),fmt(r.flow),fmt(r.z),...(water?[fmt(r.loss),fmt(r.required),fmt(r.balance)]:[r.path.join(", ")])],
          r.blocked?"svc-block":r.id===result.critical?"net-critical":"");
      }
    }else if(active==="spec"){
      columns(["Поз.","Наименование","Размер, мм","Ед.","Количество"]);
      const personal=new Set(result.ends.filter(t=>t.kind==="custom").map(t=>t.name));
      result.spec.forEach((v,i)=>{
        const name=el("span",v.name);
        if(v.unit==="м"||(!v.size&&personal.has(v.name)))name.setAttribute("translate","no");
        add([i+1,name,v.size,v.unit,fmt(v.quantity)]);
      });
    }else if(active==="pump"){
      const p=result.pump;
      const top=el("div",null,"svc-caption");
      const info=el("strong",duty(p));
      const catalog=action(tr("Каталог насосов"),editCatalog);catalog.id="net-catalog";
      top.append(info,catalog);
      if(p.source){
        const source=el("span","Pedrollo 2-5CR · 50 Hz · "+tr("Чистая вода"));
        source.title=p.source;top.append(source);
      }
      target.append(top);
      if(!p.items.length)target.append(el("p","Добавьте характеристики производителя для этой системы.","svc-caption"));
      else{
        const state={enough:"Напор достаточен",low:"Напора недостаточно",outside:"Вне диапазона",off:"Повышение не требуется"};
        columns(["№","Модель","H, м","Разница, м","Проверка по Q и H"]);
        p.items.forEach((item,i)=>add([i+1,action(item.name,()=>plot(item)),fmt(item.head),fmt(item.margin),state[item.status]],!i&&item.status==="enough"?"net-critical":""));
      }
    }else{
      const notes=el("div",null,"svc-review");
      for(const warning of result.warnings)notes.append(el("p",warning));
      for(const row of result.segments){
        if(!row.issues.length&&(!water||row.zeta!=null))continue;
        const text=[...row.issues];
        if(water&&row.zeta==null)text.push("Не задана сумма Σζ");
        const line=el("div");
        line.append(action(row.id,()=>editPipe(row)),el("span",text.join(" · ")));
        notes.append(line);
      }
      if(!notes.children.length)notes.append(el("p","Предупреждений по введённым данным нет."));
      target.append(notes);
      return;
    }
    target.append(grid);
    if(active==="pump")target.append(el("p","Сверьте режим, фактическую кривую, температуру, давление и условия всасывания. Сравнение по Q и H предварительное.","svc-caption"));
    target.scrollTop=pos;target.scrollLeft=horizontal;
  }
  function setTab(key){
    if(dirty||busy)return;
    active=key;
    by("list").scrollTop=by("list").scrollLeft=0;
    for(const button of buttons())button.setAttribute("aria-pressed",String(key===button.dataset.tab));
    table();
  }
  for(const button of buttons())button.onclick=()=>setTab(button.dataset.tab);

  const svg=(tag,attrs,text)=>{
    const node=document.createElementNS("http://www.w3.org/2000/svg",tag);
    for(const [k,v] of Object.entries(attrs))node.setAttribute(k,String(v));
    if(text!=null)node.textContent=text;
    return node;
  };
  function plot(item){
    const graph=by("curve").querySelector("svg"),p=result.pump,rows=item.curve;
    by("curve-name").textContent=item.name;
    by("curve-info").textContent=tr("Требуемая точка")+" · "+duty(p);
    by("curve-note").textContent=item.status==="outside"?tr("Вне диапазона"):
      tr("Напор насоса")+" "+fmt(item.head)+" "+tr("м")+" · ΔH "+fmt(item.margin)+" "+tr("м");
    by("curve-source").textContent=p.source||tr("Каталог пользователя");
    const upper=v=>{
      const step=10**Math.floor(Math.log10(v/5));
      return 5*step*[1,1.5,2,2.5,3,4,5,6,8,10].find(k=>5*step*k>=v);
    };
    const xmax=upper(Math.max(p.flow,...rows.map(v=>v[0]),.001)*1.03);
    const ymax=upper(Math.max(p.required,...rows.map(v=>v[1]),.01)*1.04);
    const x=q=>60+440*q/xmax,y=h=>251-221*h/ymax;
    graph.replaceChildren();
    const add=(name,attrs,text)=>graph.append(svg(name,attrs,text));
    for(let i=0;i<=5;i++){
      const q=xmax*i/5,h=ymax*i/5;
      add("path",{d:"M "+x(q)+" 30 V 251 M 60 "+y(h)+" H 500",stroke:"#dce4ef",fill:"none"});
      add("text",{x:x(q),y:270,"text-anchor":"middle"},fmt(q,2));
      add("text",{x:51,y:y(h)+4,"text-anchor":"end"},fmt(h,2));
    }
    add("text",{x:60,y:17},"H, м");
    add("text",{x:500,y:292,"text-anchor":"end"},"Q, м³/ч");
    add("polyline",{points:rows.map(([q,h])=>x(q)+","+y(h)).join(" "),fill:"none",stroke:"#1859a5","stroke-width":2.5});
    for(const [q,h] of rows)add("circle",{cx:x(q),cy:y(h),r:3.3,fill:"#1859a5"});
    add("path",{d:"M 60 "+y(p.required)+" H "+x(p.flow)+" V 251",fill:"none",stroke:"#9b4922","stroke-width":1.5,"stroke-dasharray":"5 3"});
    add("circle",{cx:x(p.flow),cy:y(p.required),r:5,stroke:"#a74c26","stroke-width":2.5,fill:"white"});
    if(item.head!=null){
      add("line",{x1:x(p.flow),x2:x(p.flow),y1:y(p.required),y2:y(item.head),stroke:"#a74c26","stroke-width":1.6});
      add("circle",{cx:x(p.flow),cy:y(item.head),r:4.7,fill:"#1859a5",stroke:"white"});
    }
    by("curve-copy").onclick=()=>{
      const text=rows.map(([q,h])=>[item.name,q,h].join(";")).join("\n");
      saveFile(new Blob(["\ufeff"+text],{type:"text/plain;charset=utf-8"}),"CadStudio-QH.txt");
    };
    by("curve").showModal();
  }
  by("curve-close").onclick=()=>by("curve").close();
  function activation(group,desc,fn){
    group.setAttribute("role","button");group.setAttribute("tabindex","0");
    group.setAttribute("aria-label",desc);
    group.append(svg("title",{},desc));group.onclick=fn;
    group.onkeydown=e=>{
      if([" ","Enter"].includes(e.key)){e.preventDefault();fn();}
    };
  }
  function graph(){
    if(!result)return;
    const target=by("map"),width=Math.max(200,target.clientWidth),height=Math.max(126,target.clientHeight);
    target.setAttribute("viewBox","0 0 "+width+" "+height);target.replaceChildren();
    by("plan").setAttribute("aria-pressed",String(view==="plan"));
    by("axon").setAttribute("aria-pressed",String(view==="axon"));
    const spans=new Map();
    for(const item of views[view].entities){
      if(item.edge&&!spans.has(item.edge)&&item.shape!=="text"&&item.style!=="leader")spans.set(item.edge,item);
    }
    const coords=Array.from(spans.values()).flatMap(item=>[item.a,item.b||item.a]);
    const extents=[0,1].map(i=>[Math.min(...coords.map(p=>p[i])),Math.max(...coords.map(p=>p[i]))]);
    const ratio=(p,i)=>{const [a,b]=extents[i];return a===b ? .5 : (p[i]-a)/(b-a);};
    const xy=p=>[41+ratio(p,0)*(width-82),24+(1-ratio(p,1))*(height-48)];
    const nodes=new Map(),labels=[],occupied=[];
    const ends=new Map(result.ends.map(t=>[t.id,t]));
    for(const row of result.segments){
      const shape=spans.get(row.id);
      if(!shape)continue;
      const [x,y]=xy(shape.a),[x2,y2]=xy(shape.b||shape.a);
      nodes.set(row.start,[x,y]);nodes.set(row.end,[x2,y2]);
      const distance=Math.hypot(x2-x,y2-y),angle=Math.atan2(y2-y,x2-x)*180/Math.PI+(result.reverse?180:0);
      const group=svg("g",{class:"net-link"+(row.critical?" is-main":"")+(row.issues.length?" is-over":"")+(row.blocked?" svc-alert":"")});
      const desc=tr("Участок")+" "+row.index+" · "+row.id+" · "+row.size+" · "+fmt(row.flow)+" "+tr("л/с");
      activation(group,desc,()=>editPipe(row));
      if(distance>1){
        group.append(svg("line",{x1:x,y1:y,x2,y2,class:"net-hit"}),svg("line",{x1:x,y1:y,x2,y2,class:"net-trace"}));
        if(distance>54)group.append(svg("path",{d:"M -6 -4 L 1 0 L -6 4",fill:"none",class:"net-trace svc-arrow",
          transform:"translate("+(x*.27+x2*.73)+" "+(y*.27+y2*.73)+") rotate("+angle+")"}));
      }else group.append(svg("circle",{cx:x,cy:y,r:12,fill:"none",class:"net-trace"}));
      const cx=(x+x2)/2,cy=(y+y2)/2;
      if(distance>26||row.vertical){
        const compact=distance<92||width<490;
        const text=compact?String(row.index):row.index+" · "+row.size;
        const size=compact?22:Math.max(58,text.length*6+12);
        const off=distance<1?32:0;
        const left=Math.max(size/2+2,Math.min(width-size/2-2,cx+off));
        const top=Math.max(12,Math.min(height-12,cy+(distance<1?15:0)));
        if(!occupied.some(([a,b,d])=>Math.abs(a-left)<(d+size)/2&&Math.abs(b-top)<21)){
          occupied.push([left,top,size]);
          const badge=svg("g",{transform:"translate("+left+" "+top+")"});
          badge.append(svg("rect",{x:-size/2,y:-10,width:size,height:20,rx:5,class:"net-index"}),
            svg("text",{x:0,y:4,"text-anchor":"middle"},text));
          labels.push([group,badge]);
        }
      }
      target.append(group);
    }
    for(const [group,badge] of labels)group.append(badge);
    const seen=[];
    for(const [id,[x,y]] of nodes){
      const root=id===result.topology.root,terminal=ends.get(id);
      if(seen.some(([a,b])=>Math.hypot(a-x,b-y)<4)&&!terminal)continue;
      seen.push([x,y]);
      const g=svg("g",{class:"svc-dot",transform:"translate("+x+" "+y+")"});
      if(root||terminal)g.setAttribute("translate","no");
      if(terminal){
        activation(g,id+" · "+terminalName(terminal),()=>editFixture(terminal));
        g.append(svg("circle",{r:14,fill:"transparent"}));
      }
      if(terminal||root)g.append(svg("circle",{r:6,class:root?"net-feed":"net-node"}));
      else g.append(svg("circle",{r:3,class:"net-node"}));
      if(root||terminal||width>540&&nodes.size<18){
        const side=x>width*.74?-1:1;
        const text=(root||terminal)&&width>620&&nodes.size<=13?
          id+" · "+(root?result.riser:terminalName(terminal)):id;
        const dy=y>height*.62?18:-11;
        g.append(svg("text",{x:side*8,y:dy,class:"net-name","text-anchor":side<0?"end":"start"},text));
      }
      target.append(g);
    }
  }
  function duty(p){
    return "Q "+fmt(p.flow)+" "+tr("м³/ч")+" · H "+fmt(p.required)+" "+tr("м");
  }
  function systemCaption(){
    return tr(result.code)+result.system.slice(result.code.length);
  }
  function fullDrawing(){
    const scene=views[view],paper=by("paper"),container=paper.querySelector("svg");
    const [x,y,a,b]=scene.box,pad=scene.height*1.6;
    container.setAttribute("translate","no");
    container.replaceChildren();
    container.setAttribute("viewBox",[x-pad,-b-pad,a-x+2*pad,b-y+2*pad].join(" "));
    for(const item of scene.entities){
      const [x,y]=item.a;
      if(item.shape==="line")container.append(svg("line",{x1:x,y1:-y,x2:item.b[0],y2:-item.b[1]}));
      else if(item.shape==="circle")container.append(svg("circle",{cx:x,cy:-y,r:item.radius}));
      else {
        const label=svg("text",{x,y:-y,"font-size":item.height*1.14},item.value);
        // Keep the sign with the elevation after an Arabic or Urdu fixture name.
        const level=!water&&item.value.match(/([+-]\d+\.\d{3})$/);
        if(level&&document.documentElement.dir==="rtl"){
          label.textContent=item.value.slice(0,level.index);
          label.append(svg("tspan",{direction:"ltr","unicode-bidi":"isolate"},level[1]));
        }
        container.append(label);
      }
    }
    by("view-title").textContent=systemCaption()+" · "+tr(view==="plan"?"План":"Аксонометрия");
    const resize=()=>{
      container.style.width=container.style.height=zoom*100+"%";
      by("minus").disabled=zoom<=1;by("plus").disabled=zoom>=8;
    };
    by("fit").onclick=()=>{zoom=1;resize();};
    by("minus").onclick=()=>{zoom=Math.max(1,zoom/1.5);resize();};
    by("plus").onclick=()=>{zoom=Math.min(8,zoom*1.5);resize();};
    by("fit").onclick();by("large").showModal();
  }
  by("expand").onclick=fullDrawing;
  by("done").onclick=()=>by("large").close();
  for(const key of ["plan","axon"])by(key).onclick=()=>{view=key;graph();};
  let timer;
  new ResizeObserver(()=>{clearTimeout(timer);timer=setTimeout(graph,70);}).observe(by("map"));
  function render(){
    for(const button of buttons())button.setAttribute("aria-pressed",String(active===button.dataset.tab));
    stats();table();graph();
    requestAnimationFrame(graph);
  }
  function instruction(){
    const kind=by("kind").value,placed=["axes","markers"].includes(kind);
    by("place").textContent=placed?"Добавить в модель":"Выбрать точку";
    by("instruction").textContent=kind==="axes"?
      !water&&(result.design.mode==="design"||result.design.invert)?
      "Будут добавлены связанные 3D-линии по отметкам лотков. Для повторной проверки выделите эти линии отдельно от обычных осей.":
      "Новые отрезки будут добавлены по координатам расчёта на текущем слое. При совпадении с исходными осями появятся дубли.":
      kind==="markers"?"Блоки появятся в точках исходных осей. На группу одинаковых приборов ставится один символ.":
      kind==="spec"?"Вставка таблицы в модель. Укажите левый верхний угол. Esc отменяет вставку.":
      "Укажите положение корневого узла в модели. Esc отменяет вставку.";
    by("place-warning").textContent=result.warnings.length?
      tr("Проверьте предупреждения перед выпуском.")+" "+result.warnings.length:"";
  }
  by("kind").onchange=instruction;
  by("insert").onclick=()=>{
    by("kind").value=view;
    by("kind").querySelector('[value="axes"]').textContent=!water&&(result.design.mode==="design"||result.design.invert)?
      "Линии лотков 3D":"3D-оси по расчёту";
    by("kind").querySelector('[value="markers"]').disabled=session.markers;
    instruction();by("placement").showModal();
  };
  by("cancel-insert").onclick=()=>by("placement").close();
  by("place").onclick=()=>{by("placement").close();void send("insert",by("kind").value);};
  async function send(action,kind){
    if(busy||dirty||!result)return;
    busy=true;sync();
    const data={...payload(),kind};
    try{
      if(action==="copy"){
        const model=await call("copy",data);
        saveFile(new Blob([JSON.stringify(model)],{type:"application/json"}),"CadStudio-"+medium+".json");
        // A browser download can still be cancelled in the native save dialog.
      }else if(action==="xlsx"){
        const response=await fetch("/api/network/xlsx",{method:"POST",
          headers:{"X-Local-Token":localKey,"Content-Type":"application/json"},body:JSON.stringify(data)});
        if(!response.ok)throw Error((await response.json()).error);
        saveFile(await response.blob(),"CadStudio-"+medium+"-"+kind+".xlsx");
      }else{
        status(["axes","markers"].includes(kind)?"Создание объектов…":"Укажите точку в модели AutoCAD. Esc отменяет вставку.");
        const info=await call("insert",{...data,confirm:true});
        status(tr(kind==="spec"?"Вставлено строк":"Добавлено объектов")+" "+info.count);
        return;
      }
      status("Файл подготовлен.");
    }catch(error){
      if(error.code==="conflict")conflict=true;
      status(error.message,true);
    }finally{busy=false;sync();}
  }
  by("copy").onclick=()=>send("copy");
  by("report").onclick=()=>send("xlsx","report");
  by("spec").onclick=()=>send("xlsx","spec");
  window.modelTools?.mount(medium,open,payload,status);
  await open({origin:"example"});
};
