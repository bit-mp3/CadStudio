"use strict";

window.ventAxon=({dialog,id,status,api,setBusy,sync,blocked,utility,air,setAir})=>{
  const el=k=>id("ax-"+k);
  id("nav").insertAdjacentHTML("beforeend",'<button id="vent-ax-tab" title="Открыть в отдельном окне">Аксонометрия ↗</button>');
  id("body").insertAdjacentHTML("beforeend",`
    <fieldset id="vent-ax-box" hidden aria-label="Аксонометрия вентиляции">
      <div class="ax-top">
        <label>Источник<select id="vent-ax-source">
          <option value="reference">Пример · 9 стояков</option>
          <option value="example" selected>Пример · 1 стояк</option>
          <option value="last" disabled>Последняя трасса</option>
          <option value="selection" disabled>Выделение DWG</option>
        </select></label>
        <label>Проекция<select id="vent-ax-direction"><option value="auto">Авто · 45°</option>
          <option value="right">↗ Вправо 45°</option><option value="left">↖ Влево 45°</option>
        </select></label>
      </div>
      <div class="ax-screen" id="vent-ax-screen">
        <svg id="vent-ax-svg" role="img" aria-label="Предпросмотр аксонометрии"></svg>
        <button id="vent-ax-zoom" type="button" aria-label="Увеличить схему" aria-haspopup="dialog" title="Увеличить схему">
          <svg width="16" height="16" viewBox="0 0 16 16" stroke="currentColor" stroke-width="1.5" fill="none" aria-hidden="true"><path d="M2 6V2H6 M10 2H14V6 M14 10V14H10 M6 14H2V10"/></svg>
        </button>
        <span id="vent-ax-count" role="status"></span>
      </div>
      <p id="vent-ax-error" role="alert" hidden></p>
      <div class="ax-presets" aria-label="Быстрые настройки">
        <button id="vent-ax-one">Один этаж</button>
        <button id="vent-ax-six">6 этажей</button>
        <button id="vent-ax-sixteen" title="Шаг на схеме 4100 мм. Опуски 2800 мм, на 15-м этаже 2500 мм.">16 этажей</button>
      </div>
      <div class="ax-row ax-main">
        <label class="vent-check"><input type="checkbox" id="vent-ax-riser" checked>Стояк</label>
        <label>Ярусов<input id="vent-ax-floors" inputmode="numeric" value="1"></label>
        <label title="Расстояние на схеме между соседними ярусами, включая условный перенос">Шаг схемы, мм<input id="vent-ax-pitch" inputmode="numeric" value="4100"></label>
        <label>Над верхним, мм<input id="vent-ax-head" inputmode="numeric" value="3000"></label>
      </div>
      <div class="ax-row ax-break">
        <label class="vent-check"><input id="vent-ax-gap" type="checkbox">Разрыв</label>
        <label>После яруса<input id="vent-ax-after" inputmode="numeric" value="3"></label>
        <label>Разрыв, мм<input id="vent-ax-extra" inputmode="numeric" value="1009"></label>
      </div>
      <div class="ax-top ax-ports">
        <label>Положение стояка<select id="vent-ax-anchor"><option value="auto">Авто</option><option value="start">В начале оси</option><option value="end">В конце оси</option></select></label>
        <label>Окончания<select id="vent-ax-ends"><option value="both">Все свободные</option><option value="start">В начале</option><option value="end">В конце</option><option value="none">Не ставить</option></select></label>
      </div>
      <div class="ax-row ax-drop" id="vent-ax-controls">
        <label>Решётки<select id="vent-ax-port"><option value="">Все</option></select></label>
        <label>Опуск, мм<input id="vent-ax-drop" inputmode="numeric" value="2800"></label>
        <label>Вынос, мм<input id="vent-ax-lead" inputmode="numeric" value="200"></label>
      </div>
      <div class="ax-extra">
        <label class="vent-check"><input type="checkbox" id="vent-ax-thin">Тонкие линии</label>
        <button type="button" id="vent-ax-reset">По образцу</button>
        <button type="button" id="vent-ax-calc" title="По исходным осям в модели">Расчёт сети</button>
      </div>
    </fieldset>`);
  dialog.querySelector("footer").insertAdjacentHTML("beforeend",`
    <button id="vent-ax-read" hidden>Считать план</button>
    <button id="vent-ax-insert" class="vent-primary" hidden>Вставить схему</button>`);
  dialog.insertAdjacentHTML("beforeend",`
    <dialog id="vent-ax-detail" aria-labelledby="vent-ax-title">
      <header><h2 id="vent-ax-title">Аксонометрия</h2><button id="vent-ax-back">К настройкам</button></header>
      <div id="vent-ax-large"></div>
      <div class="ax-zoom-bar"><button id="vent-ax-minus" aria-label="Уменьшить масштаб">−</button>
        <button id="vent-ax-fit">Вписать</button><button id="vent-ax-plus" aria-label="Увеличить масштаб">+</button>
        <small>Потяни схему для перемещения</small></div>
    </dialog>`);
  const sources={last:null,selection:null};
  const source=()=>el("source").value;
  const pick=()=>sources[source()];
  let active=false,serial=0,timer,ready=null;
  let common="2800",overrides={},reverse=[],points=[],count=-1;
  const svg=el("svg");
  let projectLevels=false;
  function preset(n){
    projectLevels=n===16;
    el("floors").value=String(n);
    el("riser").checked=true;
    el("gap").checked=n>1;
    el("after").value=String(n===16?8:3);
    el("extra").value="1009";
    el("pitch").value="4100";
    el("head").value=n===16?"2200":"3000";
    el("lead").value="200";
    common="2800";
    resetPorts();
  }
  function describeSource(){
    const src=pick();
    if(projectLevels){
      status("Шаг на схеме условный. Опуск на 15-м этаже 2500 мм, на остальных 2800 мм.");
      return;
    }
    status(src?(src.name+" · Исходных звеньев "+src.count):
      "Показан пример. Для своего DWG выдели оси, трассы или блоки и нажми «Считать план».");
  }
  function resetPorts(){
    overrides={};count=-1;reverse=[];
    el("port").replaceChildren(new Option("Все",""));
    el("drop").value=common;
  }
  function changeSource(){
    resetPorts();
    const src=pick();
    el("ends").value=src?.setting?.ends||"both";
    el("anchor").value="auto";
    reverse=[...(src?.setting?.reverseEnds||[])];
    describeSource();
  }
  function rememberTrace(trace,setting){
    if(!trace?.paths)return;
    if(trace.axon){
      // The cut plan axes start at two faces. The diagram needs both free ends.
      trace=trace.axon;
      setting={ends:setting?.ends==="none"?"none":"both"};
    }
    sources.last={...trace,setting,name:"Последняя трасса"};
    el("source").querySelector('[value="last"]').disabled=false;
    el("source").value="last";
    changeSource();
  }
  const int=(k,min=0,max=1000000,s=el(k).value.trim())=>{
    if(!/^\d+$/.test(s)||Number(s)<min||Number(s)>max){
      const label=el(k).parentElement.firstChild.textContent;
      throw Error("Поле «"+label+"» должно содержать целое число от "+min+" до "+max+".");
    }
    return Number(s);
  };
  function request(){
    const riser=el("riser").checked,anchor=riser?el("anchor").value:"auto";
    const ends=el("ends").value,floors=riser?int("floors",1,30):1;
    const options={riser,anchor,ends,floors,direction:el("direction").value,
      head:riser?int("head",1):3000,pitch:floors>1?int("pitch",1):4100,
      lead:ends==="none"?200:int("lead"),drop:ends==="none"?0:int("drop",0,1000000,common),
      thin:el("thin").checked, reverseEnds:ends==="none"?[]:reverse};
    options.group=true;
    if(pick() && options.direction==="auto")options.spreadDrops=true;
    if(projectLevels && floors===16)options.levelProfile="bryansk";
    options.extraGap=floors>1&&el("gap").checked?int("extra",1):0;
    if(options.extraGap)options.gapAfter=int("after",1,floors-1);
    if(reverse.length&&pick()?.setting?.ends)options.planEnds=pick().setting.ends;
    if(count>0&&Object.keys(overrides).length&&ends!=="none"){
      options.drops=Array.from({length:count},(_,i)=>int("drop",0,1000000,overrides[i]??common));
    }
    if(floors>1&&ends!=="none"&&Math.max(...(options.drops||[options.drop]))>=options.pitch)
      throw Error("Шаг ярусов должен быть больше самого длинного опуска.");
    const input={origin:source(),options};
    if(pick()){
      const {geometry,paths,anchorPoint,anchorPoints,handles,document}=pick();
      input.base={document,geometry,paths,anchorPoint,anchorPoints,handles};
    }
    return input;
  }
  function updatePort(){
    const i=el("port").value;
    el("drop").value=overrides[i]??common;
    const mark=svg.querySelector(".ax-current");
    if(!mark)return;
    const pos=i===""?null:points[Number(i)];
    if(pos){mark.setAttribute("cx",pos[0]);mark.setAttribute("cy",pos[1]);}
    mark.setAttribute("visibility",pos?"visible":"hidden");
  }
  function render(shape){
    const create=(name,attrs,parent)=>{
      const item=document.createElementNS(svg.namespaceURI,name);
      for(const [k,v] of Object.entries(attrs))item.setAttribute(k,v);
      parent.append(item);return item;
    };
    svg.replaceChildren();
    const g=create("g",{transform:"scale(1 -1)"},svg);
    for(const key of ["lines","axes"]){
      const d=shape[key].map(([a,b])=>"M"+a[0]+" "+a[1]+"L"+b[0]+" "+b[1]).join("");
      if(d)create("path",{d,class:"ax-"+key,"vector-effect":"non-scaling-stroke"},g);
    }
    for(const [[x,y],[a,b],ratio] of shape.ellipses||[]){
      const r=Math.hypot(a,b);
      create("ellipse",{cx:x,cy:y,rx:r,ry:r*ratio,transform:"rotate("+(Math.atan2(b,a)*180/Math.PI)+" "+x+" "+y+")","vector-effect":"non-scaling-stroke"},g);
    }
    const box=svg.getBBox(),long=Math.max(box.width,box.height,1),pad=.055*long;
    svg.setAttribute("viewBox",[box.x-pad,box.y-pad,box.width+2*pad,box.height+2*pad].join(" "));
    svg.classList.toggle("ax-thin",shape.thin);
    create("circle",{cx:0,cy:0,r:long*.011,fill:"#ffd774",stroke:"none"},g);
    create("circle",{r:long*.03,class:"ax-current","vector-effect":"non-scaling-stroke"},g);
    points=shape.grillePoints||[];
    if(count!==shape.ports.length){
      count=shape.ports.length;
      el("port").replaceChildren(new Option("Все",""),...shape.ports.map((p,i)=>new Option("Решётка "+(i+1),String(i))));
    }
    el("controls").hidden=!count;
    [...el("port").options].slice(1).forEach((opt,i)=>{
      opt.textContent="Решётка "+(i+1)+(overrides[i]!==undefined?" *":"");
    });
    updatePort();
    const side=shape.direction==="mixed"?"↖ ↗":shape.direction==="left"?"↖":"↗";
    const tr=text=>window.studioLanguage?.translate(text)||text;
    el("count").textContent=side+" 45°   ·   "+tr("Стояки")+" "+(shape.stats.risers??1)+"   ·   "+tr("Ярусы")+" "+shape.stats.floors+"   ·   "+tr("Выходы")+" "+shape.stats.outlets;
    el("title").textContent="Аксонометрия · "+el("count").textContent;
  }

  function refresh(){
    const ticket=++serial;
    clearTimeout(timer);
    ready=null;
    el("error").hidden=true;
    el("screen").setAttribute("aria-busy","true");
    const hasRiser=el("riser").checked;
    for(const k of ["floors","head","anchor"])el(k).disabled=!hasRiser;
    el("pitch").disabled=!hasRiser||Number(el("floors").value)<=1;
    el("controls").hidden=el("ends").value==="none";
    el("gap").disabled=el("pitch").disabled;
    el("after").disabled=el("extra").disabled=el("gap").disabled||!el("gap").checked;
    el("insert").textContent=!pick()?"Вставить пример":"Вставить схему";
    sync();
    const fail=e=>{
      if(!active||ticket!==serial)return;
      el("screen").hidden=true;
      el("screen").setAttribute("aria-busy","false");
      el("error").hidden=false;
      el("error").textContent=e.message;
    };
    let raw;
    try{raw=request();}catch(e){fail(e);return;}
    timer=setTimeout(async()=>{
      try{
        const shape=await api("/api/ventilation/axon-preview",raw);
        if(!active||!dialog.open||ticket!==serial)return;
        el("screen").hidden=false;
        render(shape);
        el("screen").setAttribute("aria-busy","false");
        ready={...raw,digest:shape.digest};
      }catch(e){fail(e);}
      finally{if(ticket===serial)sync();}
    },85);
  }
  function show(visible){
    const was=active;active=visible;
    for(const k of ["box","read","insert"])el(k).hidden=!active;
    el("tab").setAttribute("aria-pressed",active);
    if(!active){serial++;clearTimeout(timer);ready=null;return;}
    if(was)return;
    if(source()==="reference")preset(6);
    describeSource();
    refresh();
  }
  async function read(){
    if(blocked())return;
    setBusy(true);serial++;clearTimeout(timer);ready=null;
    status("Читаю геометрию модели…");
    try{
      const {document,drawing}=await api("/api/cad");
      const data=await api("/api/ventilation/axon-read",{document});
      if(!data.geometry||!data.paths||document!==data.document)throw Error("Проверь выделение в модели.");
      const kind=({block:"разводка",blocks:"группа разводок",plan:"готовая трасса",axes:"оси"})[data.source];
      setAir(data.air);
      if(!pick())preset(1);
      sources.selection={...data,name:drawing+" · "+kind};
      el("source").querySelector('[value="selection"]').disabled=false;
      el("source").value="selection";
      changeSource();
      refresh();
    }catch(e){
      svg.replaceChildren();
      el("screen").hidden=true;el("error").hidden=true;
      status(e.message,true);
    }finally{setBusy(false);}
  }
  async function insert(){
    if(!ready||blocked())return;
    const request=ready;
    setBusy(true);
    status("Сверяю чертёж и собираю блок…");
    try{
      const {document}=await api("/api/cad");
      if(request.base&&request.base.document!==document)throw Error("Текущий DWG сменился. Считай план заново.");
      if(window.studioNano)status("Укажите точку в nanoCAD. Esc отменяет вставку.");
      const result=await api("/api/ventilation/axon-insert",{...request,document,air:air()});
      if(!result.started)throw Error("Не удалось начать вставку схемы.");
      if(window.studioNano)return status("Блок вставлен.");
      status("Укажи точку вставки в модели. Жёлтая точка на схеме показывает привязку. Esc отменяет вставку.");
    }catch(e){status(e.message,true);}
    finally{setBusy(false);}
  }
  let copy,original,view,drag;
  function fit(){
    view=[...original];
    copy.setAttribute("viewBox",view.join(" "));
  }
  function magnify(ratio){
    const factor=Math.max(.02,Math.min(1,ratio*view[2]/original[2]));
    const w=original[2]*factor,h=original[3]*factor;
    view=[view[0]+(view[2]-w)/2,view[1]+(view[3]-h)/2,w,h];
    if(factor===1)fit();
    else copy.setAttribute("viewBox",view.join(" "));
  }
  function enlarge(){
    if(!ready||blocked())return;
    copy=svg.cloneNode(true);copy.removeAttribute("id");
    el("large").replaceChildren(copy);
    original=copy.getAttribute("viewBox").split(" ").map(Number);
    drag=null;fit();
    copy.onwheel=e=>{e.preventDefault();magnify(e.deltaY<0 ? .77 : 1.3);};
    copy.onpointerdown=e=>{
      copy.setPointerCapture(e.pointerId);
      drag={x:e.clientX,y:e.clientY,view:[...view],scale:copy.getScreenCTM().a};
    };
    copy.onpointermove=e=>{
      if(!drag)return;
      view[0]=drag.view[0]-(e.clientX-drag.x)/drag.scale;
      view[1]=drag.view[1]-(e.clientY-drag.y)/drag.scale;
      copy.setAttribute("viewBox",view.join(" "));
    };
    copy.onlostpointercapture=()=>{drag=null;};
    el("detail").showModal();
  }
  el("plus").onclick=()=>magnify(.65);
  el("minus").onclick=()=>magnify(1/.65);
  el("fit").onclick=fit;
  el("back").onclick=()=>el("detail").close();
  el("zoom").onclick=svg.onclick=enlarge;
  el("tab").onclick=()=>utility("axon",{last:sources.last});
  el("calc").onclick=()=>{
    if(!ready||blocked())return;
    const last=ready.base ? {...ready.base,origin:ready.origin} : {origin:"example", example:ready.origin};
    return utility("network",{last});
  };
  for(const [k,n] of [["one",1],["six",6],["sixteen",16]]){
    el(k).onclick=()=>{preset(n);changeSource();refresh();};
  }
  el("read").onclick=read;
  el("insert").onclick=insert;
  el("box").oninput=e=>{
    const key=e.target.id.slice("vent-ax-".length);
    if(["floors","drop","riser"].includes(key)&&projectLevels){
      projectLevels=false;
      describeSource();
    }
    if(key==="port"){updatePort();return;}
    if(key==="source"){preset(source()==="reference"?6:1);changeSource();}
    if(["anchor","ends","riser"].includes(key))resetPorts();
    if(key==="drop"){
      const port=el("port").value;
      if(port===""){common=el("drop").value;overrides={};}
      else overrides[port]=el("drop").value;
    }
    refresh();
  };
  el("reset").onclick=()=>{
    common="2800";
    for(const k of ["floors","pitch","head","lead"])el(k).value=el(k).defaultValue;
    el("riser").checked=true;el("thin").checked=false;
    el("direction").value="auto";preset(source()==="reference"?6:1);changeSource();refresh();
  };
  return {show,rememberTrace,sync(busy){
    el("read").disabled=busy;
    el("insert").disabled=el("zoom").disabled=el("calc").disabled=busy||!ready;
  }};
};
