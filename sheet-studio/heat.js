"use strict";

window.networkCanClose=()=>true;
window.openNetwork=async function openHeating(handoff={}){
  const panel=document.getElementById("network-root");
  const by=key=>document.getElementById("net-"+key);
  const tr=text=>window.studioLanguage?.translate(text)||text;
  const call=(action,body)=>api("/api/network/"+action,body);
  const fmt=(n,d=2)=>n==null?"·":Number(n).toLocaleString(document.documentElement.lang||"ru",{maximumFractionDigits:d});
  const el=(name,value,css)=>{
    const node=document.createElement(name);
    if(value!=null)node.textContent=value;
    if(css)node.className=css;
    return node;
  };
  const button=(k,label,cls="secondary")=>'<button type="button" class="'+cls+'" id="net-'+k+'">'+label+'</button>';
  const field=(k,label,max=0)=>'<label><span>'+label+'</span><input id="net-'+k+'" name="'+k+
    '" translate="no" autocomplete="off" '+(max?'maxlength="'+max+'"':'inputmode="decimal" maxlength="24"')+'></label>';
  const check=(k,label)=>'<label class="heat-check"><input id="net-'+k+'" type="checkbox"><span>'+label+'</span></label>';
  const select=(k,label,options="")=>'<label><span>'+label+'</span><select id="net-'+k+'">'+options+'</select></label>';
  const pair=(a,b)=>'<div class="net-pair">'+a+b+'</div>';
  const detail=(label,...parts)=>'<details><summary>'+label+'</summary>'+parts.join("")+'</details>';
  const globals=["system","outdoor","supply","returnT","nominal","reference","method","model","exponent","correction",
    "width","depth","gap","deviceHeight","floorGap","topGap","airRho","airCp","cp","rho","viscosity","roughness",
    "series","limit","common","scale"];
  const roomKeys=["name","height","indoor","wallU","bridges","air","infiltration","recovery","reserve","floorU","floorT",
    "ceilingU","ceilingT","supplyM","returnM","zeta","valve","d"];
  const tabs=[["rooms","Помещения"],["walls","Стены и окна"],["losses","Теплопотери"],["radiators","Радиаторы"],["flow","Ветви"],["issues","Проверки"]];
  const numeric=v=>Number(String(v).trim().replace(",","."));
  const loaded=(k,v)=>{by(k).value=v??"";};
  panel.classList.add("services","heating");
  panel.innerHTML=[
    '<div class="net-head"><div><h1>Отопление</h1><p id="net-source" translate="no"></p></div><div class="net-tools">',
    button("capture","Считать DWG","primary"),button("rectangle","Новая комната"),button("demo","Пример"),
    button("load","Открыть"),button("copy","Сохранить копию"),button("close","Закрыть"),
    '<input type="file" id="net-file" aria-label="Открыть расчёт" hidden accept=".json"></div></div>',
    '<div class="net-main"><aside aria-label="Исходные данные"><fieldset id="net-form"><legend>Условия расчёта</legend>',
    pair(field("system","Система",38),field("outdoor","Снаружи, °C")),
    pair(field("supply","Подача, °C"),field("returnT","Обратка, °C")),
    select("room","Помещение"),field("name","Название",48),
    pair(field("height","Высота, м"),field("indoor","Внутри, °C")),
    pair(field("wallU","U стен, Вт/(м²·К)"),field("reserve","Запас, %")),
    check("interior","Без наружных стен"),
    button("walls","Стены и окна"),
    detail("Обмер и ограждения",
      select("mode","Исходный контур",'<option value="inside">В чистоте</option><option value="axes">По осям</option>'),
      field("thickness","Толщина стен, мм",1400),'<small>Одна толщина или список по номерам стен через пробел.</small>',
      check("refit","Сохранить положение вдоль стен"),
      '<small>Без этой отметки при смене обмера центры отсчитываются от новых углов.</small>',
      field("bridges","Мостики холода, Вт/К"),
      pair(field("floorU","U пола, Вт/(м²·К)"),field("floorT","Снизу, °C")),
      pair(field("ceilingU","U потолка, Вт/(м²·К)"),field("ceilingT","Сверху, °C")),
      '<small>Нулевой U исключает ограждение из расчёта.</small>'),
    detail("Наружный воздух",field("air","Приток, м³/ч"),field("infiltration","Инфильтрация, м³/ч"),
      field("recovery","Рекуперация притока, %"),
      '<small>Укажите расход для одной комнаты. Не учитывайте подогретый воздух дважды.</small>'),
    detail("Радиатор",field("model","Модель",38),pair(field("nominal","Вт на секцию"),field("reference","Напор, К")),
      select("method","Температурный напор",'<option value="mean">Средний арифметический</option><option value="log">Средний логарифмический</option>'),
      pair(field("exponent","Показатель n"),field("correction","Поправка")),
      pair(field("width","Секция, мм"),field("depth","Глубина, мм")),
      pair(field("deviceHeight","Высота, мм"),field("gap","От стены, мм")),
      pair(field("floorGap","От пола, мм"),field("topGap","Сверху, мм")),
      '<small>Введите мощность, температурный напор и показатель степени из паспорта одной модели.</small>'),
    detail("Ветвь комнаты",pair(field("supplyM","Подача, м"),field("returnM","Обратка, м")),
      pair(field("zeta","Σζ"),field("valve","Арматура, кПа")),field("d","D вн., мм"),
      '<small>При пустом диаметре подбирается размер из ряда по скорости.</small>'),
    detail("Общие параметры",field("common","Общая часть, кПа"),field("series","Ряд внутренних Ø, мм",500),
      field("limit","Предел, м/с"),field("rho","Плотность, кг/м³"),field("cp","Теплоёмкость, Дж/(кг·К)"),
      field("viscosity","Вязкость, мПа·с"),field("roughness","Шероховатость, мм"),
      field("airRho","Плотность воздуха, кг/м³"),field("airCp","Теплоёмкость воздуха, Дж/(кг·К)"),
      field("scale","Масштаб оформления 1 к")),
    pair(button("solve","Пересчитать"),button("reset","Вернуть ввод")),'</fieldset>',
    detail("Как считается",'<p>Стены без проёмов, окна, пол и потолок считаются по U × A × ΔT. Нагрев воздуха, мостики холода и запас добавляются отдельно.</p>',
      '<p>Мощность секции пересчитывается по температурному напору. Для напора насоса берётся худшая параллельная ветвь с общей частью.</p>',
      '<p>Пример служит для предварительного расчёта. Уточните исходные данные до выпуска.</p>'),'</aside>',
    '<section class="net-work" aria-label="Результаты"><div id="net-stats"></div><div class="net-image">',
    '<div class="svc-bar"><div role="group" aria-label="Вид плана">',
    button("all","Этаж","svc-mode"),button("one","Комната","svc-mode"),'</div><span id="net-legend"></span>',
    '<span class="heat-key"><i></i><span>Наружная</span><i></i><span>Окно</span><i></i><span>Радиатор</span></span></div>',
    '<svg id="net-map" role="group" aria-label="План помещений и приборов"></svg></div>',
    '<div class="net-tabs" role="group" aria-label="Таблицы расчёта">',
    tabs.map(([name,caption])=>'<button type="button" data-tab="'+name+'">'+caption+'</button>').join(""),
    '</div><div id="net-list" role="region" aria-label="Расчёт отопления" tabindex="0"></div><div id="net-notes"></div></section></div>',
    '<footer><p id="net-status" role="status" aria-live="polite"></p><div class="net-tools">',
    button("report","Расчёт XLSX"),button("spec","Спецификация XLSX"),button("insert","Вставить в DWG","primary"),'</div></footer>',
    '<dialog id="net-edit" aria-labelledby="net-edit-title"><form id="net-editor">',
    '<h2 id="net-edit-title"></h2><p id="net-subtitle" translate="no"></p><div id="net-editor-body"></div>',
    '<p id="net-edit-error" role="alert"></p><div class="net-tools">',button("discard","Отмена"),
    '<button type="submit" class="primary">Применить</button></div></form></dialog>',
    '<dialog id="net-new" aria-labelledby="net-new-title"><form id="net-new-form"><h2 id="net-new-title">Новая комната</h2>',
    pair(field("x","Ширина, мм"),field("y","Длина, мм")),'<p>Прямоугольник в чистоте. Для вставки приборов считайте контур DWG.</p>',
    '<p id="net-new-error" role="alert" class="net-bad"></p><div class="net-tools">',button("back","Отмена"),
    '<button type="submit" class="primary">Создать</button></div></form></dialog>',
    '<dialog id="net-measure" aria-labelledby="net-measure-title"><h2 id="net-measure-title">Изменился обмер комнаты</h2>',
    '<p id="net-was"></p><p id="net-now"></p><p id="net-replace-message"></p><div class="net-tools">',
    button("keep","Оставить расчёт"),button("use","Применить обмер","primary"),'</div></dialog>',
    '<dialog id="net-placement" aria-labelledby="net-ins-title"><h2 id="net-ins-title">Вставить в DWG</h2>',
    select("kind","Что добавить",'<option value="radiators">Радиаторы на плане</option><option value="spec">Спецификация</option>'),
    '<p id="net-instruction"></p><p id="net-confirmation"></p><div class="net-tools">',
    button("cancel-insert","Отмена"),button("place","Вставить","primary"),'</div></dialog>'
  ].join("");

  by("refit").checked=true;
  let session,settings,result,rev,selected=0,busy=false,dirty=false,unsaved=false,conflict=false;
  let delay,active="rooms",view="all",change=0,inserted=false;
  const room=()=>result.rooms[selected];
  const modal=()=>panel.querySelector("dialog[open]");
  const payload=()=>({token:session.token,rev,settings,digest:result.digest});
  const tabButtons=()=>panel.querySelectorAll("button[data-tab]");
  function status(message,error=false){
    by("status").classList.toggle("net-bad",error);
    by("status").textContent=message;
  }
  function report(){
    if(conflict)return status("Расчёт изменён в другом окне. Сохраните копию и перечитайте контуры.",true);
    if(!result.ready)return status("Выберите наружные стены и проверьте размещение приборов.");
    if(session.bound)return status(rev?"Расчёт сохранён для этих контуров.":"Проверены выбранные контуры.");
    status(unsaved?"Сохраните копию расчёта перед закрытием.":"Для вставки приборов выделите контуры в модели и нажмите «Считать DWG».");
  }
  function sync(){
    const stale=busy||!session||dirty;
    window.modelTools?.sync(stale||conflict||window.studioNano?.stale(session),busy);
    for(const k of ["demo","capture","rectangle","load","close"])by(k).disabled=busy;
    for(const k of ["copy","report","spec","one","all"])by(k).disabled=stale;
    by("spec").disabled=stale||!result?.ready;
    by("spec").title=result?.ready?"":tr("Проверьте размещение приборов.");
    by("form").disabled=!session;
    by("reset").disabled=!dirty||busy;
    by("solve").disabled=busy;
    by("room").disabled=busy;
    by("walls").disabled=stale;
    by("insert").disabled=stale||!session?.bound||!result?.ready||conflict||!!window.studioNano?.stale(session);
    by("insert").title=!session?.bound?tr("Для вставки считайте контуры DWG."):!result?.ready?tr("Проверьте размещение приборов."):"";
    by("list").inert=by("map").inert=stale;
    for(const button of tabButtons())button.disabled=stale;
    panel.classList.toggle("net-stale",dirty);
    panel.setAttribute("aria-busy",String(busy));
  }
  if(window.studioNano)window.addEventListener("cad-selection-change",sync);
  function roomMenu(){
    by("room").replaceChildren(...result.rooms.map((r,i)=>{
      const option=el("option",(i+1)+" · "+r.name);
      option.value=String(i);
      option.setAttribute("translate","no");
      return option;
    }));
    by("room").value=String(selected);
  }
  function fill(){
    const r=settings.rooms[selected];
    roomMenu();
    for(const k of globals)loaded(k,settings[k]);
    for(const k of roomKeys)loaded(k,r[k]??room().inputs[k]??room()[k]);
    by("interior").checked=!!r.interior;
    by("interior").disabled=room().walls.some(w=>w.outer);
    loaded("mode",r.mode||"inside");
    loaded("thickness",Array.isArray(r.thickness)?r.thickness.join(" "):r.thickness||"");
    for(const node of by("form").querySelectorAll("[aria-invalid]"))node.removeAttribute("aria-invalid");
  }
  function value(k,opt=false){
    const node=by(k),v=node.value.trim();
    node.removeAttribute("aria-invalid");
    if((!opt&&!v)||(v&&node.inputMode==="decimal"&&!/^[+-]?(?:\d{1,12}(?:[.,]\d{0,12})?|[.,]\d{1,12})$/.test(v))){
      node.setAttribute("aria-invalid","true");
      throw Error(node.closest("label").querySelector("span").textContent+". "+tr("Проверьте значение."));
    }
    return v;
  }
  function readForm(){
    const candidate=structuredClone(settings),r=candidate.rooms[selected];
    for(const k of globals)candidate[k]=value(k);
    for(const k of roomKeys)r[k]=value(k,k==="zeta"||k==="d");
    const validate=(k,v,lo,hi)=>{
      if(v!==""&&(numeric(v)<lo||numeric(v)>hi)){
        by(k).setAttribute("aria-invalid","true");
        throw Error(by(k).closest("label").querySelector("span").textContent+" · "+lo+" ... "+hi);
      }
    };
    for(const [k,lo,hi] of [["height",.4,50],["indoor",-40,55],["wallU",.001,25],["reserve",0,100],
        ["recovery",0,100],["floorU",0,25],["ceilingU",0,25],["d",3,3000],["zeta",0,10000]])
      validate(k,r[k],lo,hi);
    if(numeric(candidate.supply)-numeric(candidate.returnT)<.1-1e-9||numeric(r.indoor)>=numeric(candidate.returnT)||
       numeric(candidate.outdoor)>=numeric(r.indoor))throw Error(tr("Проверьте температуры."));
    r.interior=by("interior").checked;
    r.mode=by("mode").value;
    const sizes=value("thickness",true).split(/\s+/);
    r.thickness=sizes.length>1?sizes:sizes[0]||0;
    if(r.mode==="axes"&&sizes.some(w=>!(numeric(w)>0)))throw Error(tr("Задайте толщину стен для обмера по осям."));
    return candidate;
  }
  async function commit(candidate,dialog=false,lockPosition=by("refit").checked){
    if(busy||!session)return false;
    clearTimeout(delay);
    const before=change;
    busy=true;sync();status("Пересчёт…");
    try{
      const data={...payload(),settings:candidate,save:session.bound&&!conflict};
      const old=settings.rooms[selected],next=candidate.rooms[selected];
      const mode=old.mode||"inside",thickness=old.thickness||0;
      if(lockPosition&&(mode==="axes"||next.mode==="axes")&&
        (mode!==next.mode||String(thickness)!==String(next.thickness))&&Object.keys(old.faces||{}).length)
        data.refit={index:selected,mode,thickness};
      let update;
      try{update=await call("solve",data);}
      catch(error){
        if(error.code!=="conflict")throw error;
        conflict=true;
        update=await call("solve",{...data,save:false});
      }
      settings=update.settings||candidate;result=update.result;rev=update.rev;
      dirty=change!==before;unsaved=!session.bound||conflict;
      if(!dirty){roomMenu();render();report();}
      return !dirty;
    }catch(error){
      if(dialog){by("edit-error").textContent=error.message;report();}
      else status(error.message,true);
      return false;
    }finally{
      busy=false;sync();
      if(change!==before){clearTimeout(delay);delay=setTimeout(flush,150);}
    }
  }
  async function flush(){
    if(!dirty||busy)return !dirty&&!busy;
    try{return await commit(readForm());}
    catch(error){status(error.message,true);sync();return false;}
  }
  async function leave(){
    if(busy||modal())return false;
    if(dirty&&!(await flush())){
      if(busy||!window.confirm(tr("Не удалось сохранить расчёт. Отказаться от последних изменений?")))return false;
    }
    return !unsaved||window.confirm(tr("Продолжить без сохранения локальной копии?"));
  }
  window.networkCanClose=leave;
  async function open(body){
    if(busy||session&&!(await leave()))return false;
    if(busy)return false;
    clearTimeout(delay);
    busy=true;sync();by("form").disabled=true;
    status("Чтение помещений…");
    try{
      if(body.origin==="selection")body.document=(await api("/api/cad")).document;
      const data=await call("open",{...body,medium:"heat"});
      session=data;settings=data.settings;result=data.result;rev=data.rev;
      dirty=unsaved=conflict=inserted=false;
      selected=0;view=result.rooms.length>1?"all":"one";
      active=data.bound&&!data.restored||data.origin==="rectangle"?"walls":"rooms";
      by("source").textContent=data.bound?data.drawing+" · "+tr("Выделение DWG"):
        tr(data.origin==="manual"?"Локальная копия":data.origin==="rectangle"?"Новая комната":"Учебный пример");
      by("refit").checked=true;
      fill();render();report();
      if(data.measurement)offerMeasurement(data.measurement);
      return true;
    }catch(error){status(error.message,true);return false;}
    finally{busy=false;sync();}
  }
  function offerMeasurement(incoming){
    const old=settings.rooms[0];
    const external=room().walls.filter(w=>w.outer).map(w=>w.index);
    const describe=(mode,thickness,exterior)=>[tr(mode==="axes"?"По осям":"В чистоте"),
      (Array.isArray(thickness)?thickness.join(" / "):thickness||0)+" "+tr("мм"),
      tr("Наружные стены")+" "+(exterior.map(i=>i+1).join(", ")||tr("Нет"))].join(" · ");
    const was=describe(old.mode,old.thickness,external);
    const now=describe(incoming.mode,incoming.thickness,[...incoming.exterior].sort((a,b)=>a-b));
    if(was===now)return;
    const removed=room().walls.filter(w=>w.outer&&!incoming.exterior.includes(w.index));
    by("was").textContent=tr("Сохранено")+" · "+was;
    by("now").textContent=tr("Новый обмер")+" · "+now;
    by("replace-message").textContent=removed.length?
      "При смене наружных стен прежние окна и приборы на исключённых стенах будут убраны из расчёта. DWG не изменится.":
      "Новый обмер заменит сохранённые размеры. Положение окон вдоль стен сохранится.";
    by("keep").onclick=()=>by("measure").close();
    by("use").onclick=async()=>{
      const candidate=structuredClone(settings),r=candidate.rooms[0];
      r.mode=incoming.mode;r.thickness=incoming.thickness;r.faces??={};
      for(const w of removed)delete r.faces[String(w.index)];
      if(incoming.exterior.length)r.interior=false;
      for(const i of incoming.exterior){
        const face=r.faces[String(i)]??={emit:true};
        face.outer=true;
      }
      by("measure").close();
      if(await commit(candidate,false,true))fill();
    };
    by("measure").showModal();
  }
  function choose(i,focusTable=false){
    if(busy||dirty)return;
    selected=i;fill();render();report();
    if(focusTable)by("list").focus({preventScroll:true});
  }
  by("form").oninput=e=>{
    if(!session||e.target===by("room")||e.target===by("refit"))return;
    clearTimeout(delay);
    change++;dirty=true;sync();
    status("Пересчёт…");
    delay=setTimeout(flush,550);
  };
  by("form").onkeydown=e=>{
    if(e.key==="Enter"&&e.target.tagName==="INPUT"){e.preventDefault();void flush();}
  };
  by("room").onchange=async e=>{
    const i=Number(e.target.value);
    by("room").value=String(selected);
    if(await flush())choose(i);
  };
  by("solve").onclick=()=>{dirty=true;void flush();};
  by("reset").onclick=()=>{
    clearTimeout(delay);dirty=false;fill();render();sync();report();
  };
  by("walls").onclick=()=>setTab("walls",true);
  by("demo").onclick=()=>open({origin:"example"});
  by("capture").onclick=()=>open({origin:"selection"});
  by("close").onclick=async()=>{if(await leave())window.closeUtility();};
  by("load").onclick=()=>by("file").click();
  by("file").onchange=async e=>{
    const file=e.target.files[0];e.target.value="";
    if(!file)return;
    try{
      if(file.size>300000)throw Error();
      await open({origin:"manual",model:JSON.parse(await file.text())});
    }catch{status("Откройте JSON расчёта отопления CadStudio.",true);}
  };
  by("rectangle").onclick=()=>{
    by("new-error").textContent="";
    loaded("x",6000);loaded("y",4000);by("new").showModal();
  };
  by("back").onclick=()=>by("new").close();
  by("new-form").onsubmit=async e=>{
    e.preventDefault();
    let width,length;
    try{
      width=value("x");length=value("y");
      for(const size of [width,length]){
        const n=Number(size.replace(",","."));
        if(n<400||n>100000)throw Error(tr("Размер комнаты от 400 до 100000 мм."));
      }
    }catch(error){by("new-error").textContent=error.message;return;}
    by("new").close();
    await open({origin:"rectangle",width,length});
  };

  let wallIndex=0,windowNumber=0;
  function refreshWall(){
    const outer=by("outer").checked;
    by("windows").hidden=!outer;
    by("wall-u").closest("label").hidden=!outer;
    by("emitter").hidden=!by("emit").checked;
    by("add-window").disabled=by("openings").children.length>=12;
    Array.from(by("openings").children).forEach((group,i)=>{
      group.querySelector("strong").textContent=tr("Окно")+" "+(i+1);
    });
  }
  function opening(data){
    const id="w"+(++windowNumber)+"-";
    const width=Math.min(1500,Math.floor(room().walls[wallIndex].length*.6));
    const defaults={width,height:1400,sill:800,center:Math.round(room().walls[wallIndex].length/2),u:1.2};
    const group=el("div",null,"heat-opening");
    group.dataset.key=id;
    group.innerHTML='<div><strong></strong>'+button(id+"remove","Убрать")+'</div>'+
      pair(field(id+"width","Ширина, мм"),field(id+"height","Высота, мм"))+
      pair(field(id+"center","Центр, мм"),field(id+"sill","Подоконник, мм"))+field(id+"u","U окна, Вт/(м²·К)");
    by("openings").append(group);
    for(const k of Object.keys(defaults))loaded(id+k,data?data[k]:defaults[k]);
    by(id+"remove").onclick=()=>{group.remove();refreshWall();by("add-window").focus();};
    refreshWall();
    if(!data)by(id+"width").focus();
  }
  function editWall(index){
    if(dirty||busy)return;
    const w=room().walls[index],r=settings.rooms[selected];
    const raw=r.faces?.[String(index)]||{};
    wallIndex=index;
    by("edit-title").textContent=tr("Стена")+" "+(index+1);
    by("subtitle").textContent=room().name+" · "+fmt(w.length,1)+" × "+fmt(w.height,1)+" "+tr("мм");
    by("edit-error").textContent="";
    by("editor-body").innerHTML=[
      check("outer","Наружная стена"),field("wall-u","U этой стены, Вт/(м²·К)"),
      '<div id="net-windows"><small>Центры задаются от начала стены по ходу контура. Стрелка на плане показывает направление.</small>',
      '<div id="net-openings"></div>',button("add-window","Добавить окно"),'</div>',
      check("emit","Установить радиатор"),'<div id="net-emitter">',
      pair(field("center","Центр, мм"),field("count","Секций на прибор")),
      field("weight","Вес прибора"),
      '<small>Пустой центр ставит прибор под каждым окном или посередине стены. Пустое число секций включает подбор. Вес задаёт долю общей нагрузки.</small></div>'
    ].join("");
    by("outer").checked=w.outer;by("emit").checked=w.emit;
    by("outer").onchange=()=>{
      if(!by("outer").checked&&by("openings").children.length&&!window.confirm(tr("Убрать окна с этой стены?"))){
        by("outer").checked=true;return;
      }
      if(!w.outer&&!w.emit)by("emit").checked=by("outer").checked;
      refreshWall();
    };
    by("emit").onchange=refreshWall;
    by("add-window").onclick=()=>opening();
    by("wall-u").placeholder=fmt(room().inputs.wallU,5);
    loaded("wall-u",raw.u);
    for(const k of ["center","count","weight"])loaded(k,w[k]);
    for(const item of w.windows)opening(item);
    refreshWall();by("edit").showModal();by("outer").focus();
  }
  by("discard").onclick=()=>by("edit").close();
  by("edit").oncancel=e=>{if(busy)e.preventDefault();};
  by("editor").onsubmit=async e=>{
    e.preventDefault();
    if(busy)return;
    const submit=e.target.querySelector("[type=submit]");
    submit.disabled=by("discard").disabled=true;
    try{
      const next=structuredClone(settings),r=next.rooms[selected];
      const face={outer:by("outer").checked,emit:by("emit").checked,windows:[]};
      if(face.outer){
        r.interior=false;
        const u=value("wall-u",true);
        if(u)face.u=u;
        for(const row of by("openings").children){
          const item={};
          for(const k of ["center","width","height","sill","u"])item[k]=value(row.dataset.key+k,k==="sill");
          face.windows.push(item);
        }
        const spans=face.windows.map(item=>[numeric(item.center)-numeric(item.width)/2,
          numeric(item.center)+numeric(item.width)/2]).sort((a,b)=>a[0]-b[0]);
        if(spans.some((span,i)=>i>0&&span[0]<spans[i-1][1]-1e-6))
          throw Error(tr("Проёмы перекрываются."));
      }
      if(face.emit){
        face.count=value("count",true);
        face.center=value("center",true);
        face.weight=value("weight");
      }
      r.faces??={};
      r.faces[String(wallIndex)]=face;
      by("editor-body").inert=true;
      if(await commit(next,true)){
        by("edit").close();fill();
        if(active==="rooms"&&result.rooms.length===1)setTab("walls");
      }
    }catch(error){by("edit-error").textContent=error.message;}
    finally{
      by("editor-body").inert=false;
      submit.disabled=by("discard").disabled=false;
    }
  };

  function stats(){
    by("stats").replaceChildren();
    const values=[["Теплопотери",result.watts/1000,"кВт",3],["Радиаторы",result.output/1000,"кВт",3],
      ["Секции",result.sections,"шт.",0],["Расход",result.flow,"л/ч",1]];
    for(const [label,n,unit,precision] of values){
      const cell=el("div");
      cell.append(el("span",label),el("strong",fmt(n,precision)),el("small",unit));
      by("stats").append(cell);
    }
    by("notes").replaceChildren();
    const warnings=result.rooms.reduce((n,r)=>n+r.warnings.length,0);
    by("notes").hidden=!warnings||active==="issues";
    if(warnings){
      const btn=el("button",tr("Проверки")+" ("+warnings+") · "+(room().warnings[0]||
        result.rooms.find(r=>r.warnings.length).warnings[0]));
      btn.onclick=()=>setTab("issues",true);
      by("notes").append(btn);
    }
    by("legend").textContent=room().name+" · "+fmt(room().area)+" "+tr("м²")+" · Z "+fmt(room().z,1)+" "+tr("мм");
  }
  function action(label,fn,description){
    const button=el("button",label,"net-select");
    button.type="button";button.onclick=fn;
    if(description)button.setAttribute("aria-label",description);
    return button;
  }
  function table(){
    const list=by("list"),r=room(),block=el("table"),head=el("thead"),body=el("tbody");
    const trh=el("tr");
    function header(...names){
      for(const name of names){
        const th=el("th",name);th.scope="col";trh.append(th);
      }
      head.append(trh);
    }
    function row(cells,accent=false,warning=false){
      const tr=el("tr");
      if(accent)tr.classList.add("heat-picked");
      if(warning)tr.classList.add("svc-block");
      for(const value of cells){
        const td=el("td");
        if(value instanceof Node)td.append(value);else td.textContent=value;
        tr.append(td);
      }
      body.append(tr);
    }
    const chooseRoom=x=>{
      const control=action((x.id+1)+" · "+x.name,()=>choose(x.id,true),tr("Помещение")+" "+(x.id+1)+" · "+x.name);
      control.setAttribute("translate","no");
      control.setAttribute("aria-pressed",String(x.id===selected));
      return control;
    };
    const wallButton=i=>action(tr("Стена")+" "+(i+1),()=>editWall(i));
    const caption=(...parts)=>{
      const bar=el("div",null,"svc-caption");
      for(const part of parts)bar.append(part instanceof Node?part:el("span",part));
      list.append(bar);
    };
    list.replaceChildren();
    if(active==="rooms"){
      header("Помещение","Площадь, м²","Внутри, °C","Нагрузка, Вт","Мощность, Вт","Приборы","Секции");
      for(const x of result.rooms){
        row([chooseRoom(x),fmt(x.area),fmt(x.indoor),fmt(x.watts,1),fmt(x.output,1),
          fmt(x.radiators.length,0),fmt(x.sections,0)],x.id===selected,!x.ready);
      }
      row([tr("Итого"),fmt(result.area),"",fmt(result.watts,1),fmt(result.output,1),fmt(result.devices,0),fmt(result.sections,0)]);
      caption("Выберите помещение в таблице или стену на плане.",action(tr("Стены и окна"),()=>setTab("walls",true)));
    }else if(active==="walls"){
      header("Стена","Длина, мм","Наружная","Без окон, м²","Окна, м²","Потери, Вт","Приборы");
      for(const w of r.walls){
        row([wallButton(w.index),fmt(w.length,1),w.outer?tr("Да"):tr("Нет"),fmt(w.area),fmt(w.openings),
          fmt(w.wallW+w.windowW,1),fmt(r.radiators.filter(d=>d.wall===w.index).length,0)]);
      }
      caption("Нажмите на номер стены, чтобы задать окна и приборы.");
    }else if(active==="losses"){
      header("Составляющая","Доля, %","Потери, Вт");
      const labels={wall:"Стены",window:"Окна",floor:"Пол",ceiling:"Потолок",bridges:"Мостики холода",
        air:"Приток",infiltration:"Инфильтрация",reserve:"Запас"};
      for(const [k,label] of Object.entries(labels)){
        const n=r.details[k],fraction=r.watts?n/r.watts:0;
        const text=el("div",null,"heat-share");
        const track=el("span"),fill=el("i");fill.style.width=fraction*100+"%";track.append(fill);
        text.append(track,el("b",fmt(fraction*100,1)));
        row([label,text,fmt(n,1)]);
      }
      row(["Итого","",fmt(r.watts,1)],true);
      caption(r.name+" · "+fmt(r.volume)+" "+tr("м³")+" · "+fmt(r.watts/r.area,1)+" "+tr("Вт/м²"));
    }else if(active==="radiators"){
      header("Помещение","Стена","Центр, мм","Нагрузка, Вт","Секции","Длина, мм","Мощность, Вт");
      for(const x of result.rooms)for(const d of x.radiators){
        const control=action(tr("Стена")+" "+(d.wall+1),()=>{choose(x.id);editWall(d.wall);});
        row([chooseRoom(x),control,fmt(d.center,1),fmt(d.required,1),fmt(d.count,0),fmt(d.length,1),fmt(d.output,1)],
            selected===x.id,!!d.problems.length);
      }
      caption(result.devices?result.design.model+" · "+fmt(r.rating,1)+" "+tr("Вт на секцию")+" · ΔT "+fmt(r.delta,2)+" K":
        tr("Выберите стены для установки приборов."),action(tr("Стены и окна"),()=>setTab("walls",true)));
    }else if(active==="flow"){
      header("Помещение","Длина, м","Расход, л/ч","D вн., мм","Скорость, м/с","Потери, кПа","Увязка, кПа");
      for(const x of result.rooms){
        const c=x.circuit;
        row([chooseRoom(x),fmt(c.length),fmt(c.flow,1),fmt(c.diameter),fmt(c.velocity,3),fmt(c.loss,3),
          fmt(c.balance,3)],x.id===selected,c.over||c.incomplete);
      }
      caption(tr("С общей частью")+" · "+fmt(result.loss,2)+" "+tr("кПа")+" · "+fmt(result.head,2)+" "+tr("м"),
        result.incomplete?"Данные по ветвям неполные.":"Параллельные ветви");
    }else{
      list.classList.add("heat-issues");
      let count=0;
      for(const x of result.rooms)for(const message of x.warnings){
        count++;caption(chooseRoom(x),message);
      }
      if(!count)caption("По введённым данным замечаний нет.");
      caption("Проверьте исходные данные и паспорт прибора до выпуска.");
      return;
    }
    list.classList.remove("heat-issues");
    block.append(head,body);list.append(block);
  }
  function setTab(key,focus=false){
    if(!result||dirty)return;
    active=key;
    for(const button of tabButtons())button.setAttribute("aria-pressed",String(button.dataset.tab===active));
    stats();table();by("list").scrollTop=by("list").scrollLeft=0;
    if(focus){by("list").focus({preventScroll:true});by("list").scrollIntoView({block:"nearest"});}
  }
  for(const button of tabButtons())button.onclick=()=>setTab(button.dataset.tab);

  function graph(){
    if(!result)return;
    const map=by("map"),w=map.clientWidth,h=map.clientHeight;
    if(w<50||h<50)return;
    const rooms=view==="all"?result.rooms.filter(x=>Math.abs(x.z-room().z)<.001):[room()];
    const points=rooms.flatMap(x=>x.path);
    const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);
    const left=Math.min(...xs),bottom=Math.min(...ys);
    const dx=Math.max(...xs)-left,dy=Math.max(...ys)-bottom;
    const factor=Math.min((w-74)/dx,(h-70)/dy);
    if(factor<=0)return;
    const pt=([x,y])=>[(w-dx*factor)/2+(x-left)*factor,(h+dy*factor)/2-(y-bottom)*factor];
    const blend=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
    const path=ps=>ps.map(p=>p.join(",")).join(" ");
    function svg(parent,name,attrs,text){
      const item=document.createElementNS("http://www.w3.org/2000/svg",name);
      for(const [key,value] of Object.entries(attrs))item.setAttribute(key,value);
      if(text!=null)item.textContent=text;
      parent.append(item);return item;
    }
    function line(parent,a,b,cls){
      return svg(parent,"line",{x1:a[0],y1:a[1],x2:b[0],y2:b[1],class:cls});
    }
    function activate(node,label,fn){
      node.setAttribute("role","button");node.setAttribute("aria-label",label);node.setAttribute("tabindex","0");
      svg(node,"title",{},label);
      node.addEventListener("click",fn);
      node.onkeydown=e=>{
        if(e.key==="Enter"||e.key===" "){e.preventDefault();fn();}
      };
    }
    map.replaceChildren();
    map.setAttribute("viewBox","0 0 "+w+" "+h);
    by("all").setAttribute("aria-pressed",String(view==="all"));
    by("one").setAttribute("aria-pressed",String(view==="one"));
    const base=svg(map,"g",{}),surface=svg(map,"g",{}),devices=svg(map,"g",{"pointer-events":"none"}),labels=svg(map,"g",{});
    const rows=[...rooms].sort((a,b)=>Number(a.id===selected)-Number(b.id===selected));
    for(const x of rows){
      const p=x.path.map(pt),current=x.id===selected;
      const shape=svg(base,"polygon",{points:path(p),class:current?"heat-space is-active":"heat-space"});
      activate(shape,x.name+" · "+fmt(x.watts,1)+" "+tr("Вт"),()=>choose(x.id));
      const direction=p.reduce((sum,a,i)=>sum+a[0]*p[(i+1)%p.length][1]-a[1]*p[(i+1)%p.length][0],0)<0?1:-1;
      for(const wall of x.walls){
        const i=wall.index,a=p[i],b=p[(i+1)%p.length],length=wall.length*factor;
        const u=(b[0]-a[0])/length,v=(b[1]-a[1])/length;
        const item=svg(surface,"g",{class:"heat-side"+(wall.outer?" is-outer":"")});
        if(current)activate(item,tr("Стена")+" "+(i+1)+" · "+fmt(wall.length,1)+" "+tr("мм"),()=>editWall(i));
        else item.setAttribute("pointer-events","none");
        line(item,a,b,"heat-edge");
        if(current)line(item,a,b,"net-hit");
        for(const window of wall.windows){
          const from=blend(a,b,(window.center-window.width/2)/wall.length);
          const to=blend(a,b,(window.center+window.width/2)/wall.length);
          line(item,from,to,"heat-opening-line");
        }
        if(!current||length<38)continue;
        const middle=blend(a,b,.5),offset=wall.windows.length||wall.centers.length?18*direction:0;
        const [cx,cy]=[middle[0]-v*offset,middle[1]+u*offset];
        if(offset)line(item,middle,[cx,cy],"heat-tip");
        const pointAt=(t,off)=>[cx+u*t-v*off,cy+v*t+u*off];
        const radius=i>98?14:11;
        if(length>76){
          svg(item,"polyline",{points:path([pointAt(19,-4),pointAt(25,0),pointAt(19,4)]),class:"heat-direction"});
        }
        svg(item,"circle",{cx,cy,r:radius,class:"heat-index"});
        svg(item,"text",{x:cx,y:cy+4,"text-anchor":"middle"},i+1);
      }
      for(const d of x.radiators){
        const corners=d.box.map(pt);
        const item=svg(devices,"g",{class:d.problems.length?"heat-rad is-bad":"heat-rad"});
        svg(item,"polygon",{points:path(corners)});
        if(factor*d.length/d.count>2.8){
          for(let i=1;i<d.count;i++)
            line(item,blend(corners[0],corners[1],i/d.count),blend(corners[3],corners[2],i/d.count),"heat-fin");
        }
      }
      const [cx,cy]=pt(x.point);
      const width=Math.max(...p.map(v=>v[0]))-Math.min(...p.map(v=>v[0]));
      const height=Math.max(...p.map(v=>v[1]))-Math.min(...p.map(v=>v[1]));
      if(width<32||height<30)continue;
      const group=svg(labels,"g",{"pointer-events":"none","text-anchor":"middle",translate:"no"});
      const name=width<95?String(x.id+1):x.name;
      const title=svg(group,"text",{x:cx,y:cy+(height>76?-8:4),class:"heat-room-name"},name);
      if(title.getComputedTextLength()>width-25){
        title.textContent=name.slice(0,Math.max(3,Math.floor((width-42)/8)))+"…";
      }
      if(height>76&&width>80){
        svg(group,"text",{x:cx,y:cy+14,class:"heat-room-q"},fmt(x.watts,0)+" "+tr("Вт"));
        if(height>125&&width>130&&x.sections)
          svg(group,"text",{x:cx,y:cy+33,class:"heat-room-count"},fmt(x.sections,0)+" "+tr("секц."));
      }
    }
  }
  new ResizeObserver(graph).observe(by("map"));
  by("all").onclick=()=>{view="all";graph();};
  by("one").onclick=()=>{view="one";graph();};
  function render(){
    setTab(active);graph();
  }
  function instruction(){
    const spec=by("kind").value==="spec";
    by("instruction").textContent=spec?"Укажите точку в модели AutoCAD. Esc отменяет вставку.":
      "Приборы будут добавлены на текущий слой по контурам комнат. Существующие блоки сохранятся.";
    by("confirmation").textContent=session.drawing+" · "+fmt(result.devices,0)+" "+tr("шт.")+" · "+fmt(result.output,1)+" "+tr("Вт");
    by("place").textContent=spec?"Выбрать точку":"Вставить";
    by("place").disabled=inserted&&!spec;
    if(inserted&&!spec)by("instruction").textContent="Приборы уже добавлены. Перед повторной расстановкой проверьте чертёж.";
  }
  by("kind").onchange=instruction;
  by("insert").onclick=()=>{
    by("kind").value=inserted?"spec":"radiators";
    instruction();by("placement").showModal();
  };
  by("cancel-insert").onclick=()=>by("placement").close();
  by("place").onclick=()=>{by("placement").close();void send("insert",by("kind").value);};
  function saveFile(blob,name){
    const link=el("a");
    link.href=URL.createObjectURL(blob);link.download=name;
    panel.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  }
  async function send(action,kind){
    if(busy||dirty||!result)return;
    busy=true;sync();by("form").disabled=true;
    const data={...payload(),kind};
    try{
      if(action==="copy"){
        const model=await call("copy",data);
        saveFile(new Blob([JSON.stringify(model)],{type:"application/json"}),"CadStudio-heat.json");
      }else if(action==="xlsx"){
        const response=await fetch("/api/network/xlsx",{method:"POST",
          headers:{"X-Local-Token":localKey,"Content-Type":"application/json"},body:JSON.stringify(data)});
        if(!response.ok)throw Error((await response.json()).error);
        saveFile(await response.blob(),"CadStudio-heat-"+kind+".xlsx");
      }else{
        status(kind==="spec"?"Укажите точку в модели AutoCAD. Esc отменяет вставку.":"Создание объектов…");
        const info=await call("insert",{...data,confirm:true});
        if(kind==="radiators")inserted=true;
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
  window.modelTools?.mount("heat",open,payload,status);
  if(handoff.last)await open({origin:"selection",last:handoff.last});
  else await open({origin:"example"});
};
