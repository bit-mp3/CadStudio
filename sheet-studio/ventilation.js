"use strict";

// Flow in m³/h, speed in m/s, duct dimensions in mm. Rounding is a user
// choice, independent of manufacturer catalogues and project requirements.
window.ductTools = (() => {
  const commands = [
    {label:"Воздухообмен квартир", ductTool:"balance", keywords:"расход кухня ванная приток этаж квартира решётки спутник"},
    {label:"Подбор сечения", ductTool:"size", keywords:"расход скорость диаметр размеры воздуховод"},
    {label:"Трасса по оси", ductTool:"route", keywords:"план контуры отрезок воздуховод полилиния отводы"},
    {label:"Вентблок и шахта", ductTool:"node", keywords:"блок DWG узел разводка вставка оборудование"},
    {label:"Проверка трасс", ductTool:"check", keywords:"разрыв зазор дубль наложение пересечение стены отметка высота перепад ошибка труба проверка стыков"},
    {label:"Марки воздуховодов", ductTool:"label", keywords:"подпись система воздуховод"}
  ].map(item=>({...item,group:"Вентиляция"}));
  if(window.ventAxon)commands.push({group:"Вентиляция",label:"Аксонометрия",ductTool:"axon",
    keywords:"ОВ вентиляция схема стояк этажи опуски"});
  commands.push({group:"Вентиляция",label:"Аэродинамика и спецификация",ductTool:"network",
    keywords:"ОВ вентиляция расход сеть ответвления скорость давление потери трение сечение ведомость оборудование Excel"});
  commands.push({group:"Водоснабжение и канализация",label:"Водоснабжение",ductTool:"water",
    keywords:"ВК В1 Т3 Т4 ХВС ГВС трубы диаметр стояк насос потери давление приборы расход аксонометрия гидравлика"});
  commands.push({group:"Водоснабжение и канализация",label:"Канализация",ductTool:"drain",
    keywords:"ВК К1 К2 водоотведение стояк уклон отметка лоток слив трубы приборы аксонометрия гидравлика"});
  commands.push({group:"Проект",label:"Инженерная модель",ductTool:"model",
    keywords:"ОВ ВК проект сводная спецификация проверки системы привязка помещения коллизии зазоры CADBereit AP Excel"});
  commands.push({group:"Отопление",label:"Теплопотери и радиаторы",ductTool:"heat",
    keywords:"ОВ отопление тепловая нагрузка стены приборы секции подключение гидравлика комнаты расчёт батареи"});
  commands.push({group:"Оформление",label:"Площадь комнаты",ductTool:"room",keywords:"площадь помещения оси чистая площадь метраж"});
  if(window.studioNano)for(let i=commands.length-1;i>=0;i--){
    if(!window.studioNano.tools.has(commands[i].ductTool))commands.splice(i,1);
  }
  let axon, balance, library, outlets;
  const air=()=>id("air").value;
  function setAir(value){
    if(!["supply","exhaust"].includes(value))return;
    if(id("air").value!==value)sides.node=emptySides();
    id("air").value=value;
    const system=id("system");
    if(/^[ПВ]\d+$/i.test(system.value))system.value=(value==="supply"?"П":"В")+system.value.slice(1);
    for(const k of ["supply","exhaust"])id(k).setAttribute("aria-pressed",k===value);
  }
  async function utility(tool,extra={}){
    if(pending||canceling)return;
    try{
      if(tool==="check" && window.openOwnedCheck)return await window.openOwnedCheck();
      if(tool==="room" && window.openOwnedRoom) return await window.openOwnedRoom();
      await api("/api/window/utility",{tool,air:air(),...extra});
    }catch(e){id("status").hidden=false;status(e.message,true);}
  }
  const storageKey="sheetstudio.duct.v1";
  const prefs=["system","flow","limit","height","step","diameter","width","text-height","mode","trace-width","radius","kind","box-width","box-depth","duct","end","angle","style","terminal","ends","wall-length","wall-width","shadow"];
  let dialog, pick, section, pending=false, stage="size", shape="round", automatic=true;
  const id=name=>document.getElementById("vent-"+name);
  // Values are also copied into editable fields, which accept Latin digits and a comma or dot.
  const number=(value,digits=2)=>value.toLocaleString(document.documentElement.lang||"ru",
    {numberingSystem:"latn",maximumFractionDigits:digits,useGrouping:false});
  const val=name=>id(name).value.trim();
  const measure=name=>{
    const v=val(name);
    if(!/^(?:\d+(?:[,.]\d*)?|[,.]\d+)$/.test(v))return NaN;
    return Number(v.replace(",","."));
  };
  let previewTimer, generation=0, readySymbol=null;
  const quick=()=>stage==="plan"&&id("quick").checked;
  const chip=()=>({
    ...(tgv()&&["pair","assembly"].includes(val("kind"))?appearance():{}),
    ...(tgv()&&shading&&["wall","end"].includes(val("kind"))?{reverseEnds:[...sides.node.reverseEnds]}:{}),
    style:tgv()?"tgv":"plain",thin:id("thin").checked,wallLength:measure("wall-length"),wallWidth:measure("wall-width"),
    kind:val("kind"),design:library.design(),boxWidth:measure("box-width"),boxDepth:measure("box-depth"),
    duct:measure("duct"),terminal:measure("end"),angle:measure("angle"),mirror:id("mirror").checked
  });
  const guide="Выдели открытую полилинию или отрезки в модели. Отводы строятся на вершинах полилинии.";
  let routing=false,checking=false,tgvAvailable=false,shading=false,roundMarks=false;
  const emptySides=()=>({flips:[],reverseEnds:[],endDesigns:{},endBlocks:{}});
  const sides={node:emptySides(),plan:emptySides()};
  function appearance(){
    if(!shading)return {};
    // Earlier services couple the curved mark to a solid exterior strip.
    const shadow=roundMarks?val("shadow"):"none";
    const result={shadow,reverseEnds:[...sides[stage].reverseEnds]};
    const ends=stage==="node"?library.ends():sides.plan.endDesigns;
    if(Object.keys(ends).length)result.endDesigns={...ends};
    const blocks=sides[stage].endBlocks;
    if(Object.keys(blocks).length)result.endBlocks={...blocks};
    if(shadow!=="none"){
      result.flips=[...sides[stage].flips];
    }
    return result;
  }
  const legacy="Перезапусти AutoCAD, чтобы обновить панель вентиляции.";
  async function checkService(){
    checking=true;
    sync();
    try { const info=await api("/health");routing=info.ventRoutes===true;tgvAvailable=info.ventTgv===true;
      roundMarks=info.ventRoundMarks===true;
      shading=roundMarks||info.ventShadows===true;
      id("guides-tools").hidden=info.ventGuides!==true;
    }
    catch {routing=false;tgvAvailable=false;shading=false;roundMarks=false;}
    finally{
      checking=false;
      if(dialog.open){
        if(!routing&&stage!=="size")status(legacy);
        update();
      }
    }
  }
  const tgv=()=>tgvAvailable&&val("style")==="tgv";
  const detailed=()=>stage==="plan"&&tgv()&&(quick()||val("mode")!=="label");
  const defaultRadius=width=>detailed()?Math.round(width*2000/3)/1000:width;
  const bendRadius=width=>val("radius")?measure("radius"):defaultRadius(width);
  const tgvGuide="Для тройника доведи ветвь до оси магистрали. Выдели обе оси и нажми «Считать оси».";
  function options(width){
    const ends=val("ends");
    return {...appearance(),ends,unit:id("unit").checked,thin:id("thin").checked,hideGuides:false,
      terminal:ends==="none"||!val("terminal")?Math.max(width,200):measure("terminal")};
  }
  function shapePath(origin,lines,arcs,circles=[]){
    const [ox,oy]=origin;
    let d="";
    for(const [a,b] of lines)d+="M"+(a[0]-ox)+" "+(a[1]-oy)+"L"+(b[0]-ox)+" "+(b[1]-oy);
    for(const [center,r,a,b] of arcs){
      const x=center[0]-ox,y=center[1]-oy;
      d+="M"+(x+r*Math.cos(a))+" "+(y+r*Math.sin(a))+"A"+r+" "+r+" 0 0 1 "+(x+r*Math.cos(b))+" "+(y+r*Math.sin(b));
    }
    for(const [center,r] of circles){
      const x=center[0]-ox,y=center[1]-oy;
      d+="M"+(x-r)+" "+y+"a"+r+" "+r+" 0 1 0 "+2*r+" 0a"+r+" "+r+" 0 1 0 "+(-2*r)+" 0";
    }
    return d;
  }
  function renderSymbol(data,svg=id("symbol")){
    const elem=(tag,attrs)=>{
      const el=document.createElementNS(svg.namespaceURI,tag);
      for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
      return el;
    };
    const g=elem("g",{transform:"scale(1 -1) rotate("+(data.angle||0)+")"});
    const plot=(d,cls)=>g.append(elem("path",{d,class:cls,"vector-effect":"non-scaling-stroke"}));
    // Keep small symbols legible even when the DWG is far from the origin.
    const origin=svg===id("symbol")?[0,0]:data.axes[0][0];
    const local=([x,y])=>[x-origin[0],y-origin[1]];
    svg.parts=[
      ...(data.grilles||[]).map((axis,i)=>({key:"reverseEnds",i,line:axis.map(local)})),
      ...(data.shadeAxes||[]).map((axis,i)=>({key:"flips",i,line:axis.map(local)}))
    ];
    plot(shapePath(origin,data.lines,data.arcs,data.circles),"vents");
    outlets.draw(g,data.blockRefs,local,elem);
    if(data.axes)plot(shapePath(origin,data.axes,data.axis_arcs),"axis");
    svg.classList.toggle("tgv",data.style==="tgv");
    svg.classList.toggle("thin",!!data.thin);
    svg.replaceChildren(g);
    const {x,y,width,height}=svg.getBBox();
    const pad=Math.max(width,height,1e-6)*.052;
    svg.setAttribute("viewBox",[x-pad,y-pad,width+2*pad,height+2*pad].join(" "));
    if(svg===id("symbol")){
      const r=pad*.29;
      svg.append(elem("circle",{r,fill:data.style==="tgv"?"#ffc866":"#195cbd",stroke:"none"}));
    }
    if(id("detail").open)enlarge(svg);
  }
  let routeTimer,routeSerial=0,routeReady=false;
  function routePreview(){
    const ticket=++routeSerial;
    clearTimeout(routeTimer);
    const valid=detailed()&&pick?.paths&&(quick()||section);
    routeReady=false;
    id("path-view").hidden=!valid;
    id("path-error").textContent="";
    if(!valid)return;
    const width=quick()?measure("trace-width"):section.width;
    const radius=bendRadius(width);
    const opt=options(width);
    const error=text=>{
      id("path-view").hidden=true;
      id("path-error").textContent=text;
    };
    id("path-svg").replaceChildren();
    id("path-label").textContent="Обновление…";
    if(!Number.isSafeInteger(width)||width<1||width>100000)return error("Проверь ширину в мм.");

    if(!Number.isFinite(radius)||radius<=width/2)return error("Радиус по оси должен быть больше "+number(width/2)+" мм.");
    if(!Number.isSafeInteger(opt.terminal)||opt.terminal<width||opt.terminal>100000)return error("Окончание должно быть не уже канала. Задай целое число в мм.");
    const request={paths:pick.paths,width,radius,tgv:opt};
    routeTimer=setTimeout(async()=>{
      try{
        const data=await api("/api/ventilation/preview",request);
        if(ticket!==routeSerial||!dialog.open||!pick)return;
        renderSymbol(data,id("path-svg"));
        id("path-label").textContent=number(data.length/1000,3)+" м · Отводы "+data.bends+" · Тройники "+data.tees+" · Выходы "+data.ends.length;
        routeReady=true;
      }catch(e){if(ticket===routeSerial)error(e.message);}
      finally{if(ticket===routeSerial)sync();}
    },95);
  }
  function updateProfile(){
    const advanced=detailed(),isNode=stage==="node";
    id("profile").hidden=stage==="size"||!tgvAvailable;
    id("thin").parentElement.hidden=!tgv();
    const shadeOn=shading&&tgv()&&(advanced||(isNode&&["assembly","pair"].includes(val("kind"))));
    id("shade").hidden=!shadeOn;
    id("per-run").textContent=advanced&&val("ends")==="none"?"По участкам":"Выходы";
    id("per-run").title="Выбрать блоки на выходах и направления дуг";
    id("shadow").parentElement.hidden=!roundMarks;
    id("tgv-fields").hidden=!advanced;
    id("terminal").disabled=val("ends")==="none";
    id("terminal").placeholder=String(Math.max(200,(quick()?measure("trace-width"):section?.width)||0));
    for(const kind of ["wall","pair"]){
      const o=id("kind").querySelector('[value="'+kind+'"]');
      o.hidden=o.disabled=!tgv();
    }
    if(!checking&&!tgv()&&["wall","pair"].includes(val("kind")))id("kind").value="assembly";
    if(!checking&&(isNode||!pick)&&!id("status").classList.contains("vent-error")&&routing){
      if(isNode)status(tgv()?"Жёлтая точка показывает место вставки.":"Синяя точка показывает место вставки.");
      else if(stage==="plan")status(advanced?tgvGuide:guide);
    }
    if(isNode||stage==="size"){clearTimeout(routeTimer);routeSerial++;}
  }

  function previewSymbol(){
    const custom=library.sync();
    const options=chip(),ticket=++generation;
    const assembly=["assembly","pair"].includes(options.kind),end=options.kind==="end",wall=options.kind==="wall";
    id("angle").parentElement.firstChild.nodeValue=!custom&&wall?"Стена":"Поворот";
    [...id("angle").options].forEach((item,index)=>{
      item.textContent=!custom&&wall?["Сверху","Слева","Снизу","Справа"][index]:item.value+"°";
    });
    for(const k of ["box-width","box-depth"])id(k).parentElement.hidden=custom||end||wall;
    for(const k of ["wall-length","wall-width"])id(k).parentElement.hidden=custom||!wall;
    id("duct").parentElement.hidden=custom||!assembly;
    id("end").parentElement.hidden=custom||!assembly&&!end;
    id("mirror").parentElement.hidden=custom||options.kind==="shaft"||end||wall;
    clearTimeout(previewTimer);
    readySymbol=null;
    id("symbol").replaceChildren();
    id("symbol-error").textContent="";
    if(checking||!routing)return;
    const sketch=id("symbol").parentElement;
    sketch.hidden=custom;
    if(custom){
      id("profile").hidden=id("shade").hidden=true;
      status("Подготовка блока…");
      previewTimer=setTimeout(async()=>{
        try{
          const {payload,shape,note}=await library.prepare();
          if(ticket!==generation||!dialog.open||stage!=="node")return;
          if(shape){sketch.hidden=false;renderSymbol(shape);}
          readySymbol=payload||null;
          status(note);
        }catch(e){if(ticket===generation)status(e.message,true);}
        finally{if(ticket===generation)sync();}
      },100);
      return;
    }
    const sizes=wall?[options.wallLength,options.wallWidth]:end?[options.terminal]:[options.boxWidth,options.boxDepth];
    if(assembly)sizes.push(options.duct,options.terminal);
    if(sizes.some(n=>!Number.isSafeInteger(n)||n<=0||n>100000)){
      id("symbol-error").textContent="Задай размеры в целых мм от 1 до 100000.";
      return;
    }
    if(assembly&&(options.duct>options.boxDepth||options.terminal<options.duct||options.terminal>4*options.duct)){
      id("symbol-error").textContent="Канал должен помещаться в блок. Ширина окончания от 1 до 4 ширин канала.";
      return;
    }
    previewTimer=setTimeout(async()=>{
      try{
        const data=await api("/api/ventilation/symbol",{...options,air:air()});
        if(ticket!==generation||!dialog.open||stage!=="node")return;
        renderSymbol(data);
        readySymbol=options;
      }catch(e){if(ticket===generation)id("symbol-error").textContent=e.message;}
      finally{if(ticket===generation)sync();}
    },90);
  }
  async function start(action){
    if(pending||canceling||(action==="insert"&&!readySymbol))return;
    const details=action==="insert"?readySymbol:{guides:!id("guides-tools").hidden&&id("guides").checked};
    pending=true;pick=null;routePreview();sync();status("Подключаюсь к модели…");
    try{
      const drawing=await api("/api/cad");
      const {blockAction,...data}=details;
      if(data.document&&drawing.document!==data.document||Object.values(data.endBlocks||{}).some(b=>b.document!==drawing.document))throw Error("Чертёж сменился. Обнови список блоков.");
      const body={...data,document:drawing.document,air:air()};
      if(!blockAction)body.action=action;
      if(window.studioNano&&action==="insert")status("Укажите точку в nanoCAD. Esc отменяет вставку.");
      const result=await api("/api/ventilation/"+(blockAction||"start"),body);
      if(!result.started)throw Error("Повтори запуск в модели.");
      if(action==="toggle-guides"){
        status(result.visible?"Оси показаны. Выдели полилинии от граней блока.":"Оси скрыты. Контуры видны на плане.");
        return;
      }
      remember();
      if(window.studioNano&&action==="insert")return status("Блок вставлен.");
      if(blockAction==="block-import")return status("Выбери DWG в AutoCAD, затем укажи точку вставки.");
      status(action==="path"?"Щёлкай точки оси в модели. Заверши по Enter, выдели полилинию и нажми «Считать оси».":"Укажи точку вставки на плане. Esc отменяет вставку.");
    }catch(e){status(e.message,true);}
    finally{pending=false;sync();}
  }
  function calculate({shape,flow,limit,step,width,height,automatic}) {
    if(!Number.isFinite(flow)||flow<=0)throw Error("Укажи расход больше нуля.");
    if(shape==="rect" && (!Number.isSafeInteger(height)||height<=0))throw Error("Укажи высоту в целых миллиметрах.");
    if(automatic) {
      if(!Number.isFinite(limit)||limit<=0)throw Error("Укажи предельную скорость больше нуля.");
      if(!Number.isSafeInteger(step)||step<=0)throw Error("Проверь шаг размера.");
      const required=flow*1e6/(3600*limit);
      const min=shape==="round"?Math.sqrt(4*required/Math.PI):required/height;
      width=Math.max(1,Math.ceil(min/step-1e-10))*step;
    }
    if(!Number.isSafeInteger(width)||width<=0)throw Error("Нужен целый размер в миллиметрах.");
    const area=(shape==="round"?Math.PI*width*width/4:width*height)/1e6;
    const speed=flow/3600/area;
    if(!Number.isFinite(speed)||speed<=0||!Number.isFinite(area)||
       (automatic && speed>limit*(1+1e-9)))throw Error("Проверь единицы расхода и скорости.");
    return {shape,flow,width,height:shape==="rect"?height:0,area,speed,
      size:shape==="round"?"Ø"+width:width+"×"+height};
  }
  function status(text,error=false) {
    id("status").classList.toggle("vent-error",error);
    id("status").textContent=text;
  }
  function sync() {
    const canEdit=stage==="plan"?routeReady:!!readySymbol;
    id("per-run").disabled=pending||!canEdit;
    id("flip").disabled=id("part").disabled=id("reset-parts").disabled=!canEdit;
    if(id("detail").open&&!canEdit){
      const msg=id(stage==="plan"?"path-error":"symbol-error").textContent;
      id("part-note").textContent=msg||"Обновление…";
    }
    id("path-zoom").hidden=!routeReady;
    id("node-zoom").hidden=!readySymbol||!id("symbol").childElementCount;
    id("outlet").disabled=pending||!canEdit;
    id("end-box").inert=pending||!canEdit;
    id("apply").disabled=pending||!pick||(!quick()&&!section)||canceling||checking||(!routing&&quick())||(detailed()&&!routeReady);
    id("start").disabled=pending||canceling||!routing||checking;
    id("insert").disabled=pending||canceling||!readySymbol||!routing||checking;
    id("capture").disabled=pending||canceling||checking;
    const linked=!!pick?.axon;
    id("unit").disabled=linked;
    for(const option of id("ends").options){
      option.disabled=linked&&(option.value==="start"||option.value==="both");
    }
    id("next").disabled=!section||pending;
    id("cancel").disabled=pending||canceling;
    id("close").disabled=pending;
    for(const node of dialog.querySelectorAll("fieldset:not(#vent-end-box)"))node.disabled=pending;
    balance?.sync(pending||canceling);
    axon?.sync(pending||canceling||checking);
    id("nav").inert=pending;
  }
  function remember() {
    try {
      const fields=Object.fromEntries(prefs.map(k=>[k,id(k).value]));
      localStorage.setItem(storageKey,JSON.stringify({shape,automatic,fields,mirror:id("mirror").checked,thin:id("thin").checked,air:air()}));
    } catch { /* Private WebViews still support the current calculation. */ }
  }
  function load() {
    try {
      const data=JSON.parse(localStorage.getItem(storageKey));
      if(!data || !data.fields)return;
      shape=data.shape==="rect"?"rect":"round";
      automatic=data.automatic!==false;
      id("mirror").checked=data.mirror===true;
      id("thin").checked=data.thin===true;
      for(const field of prefs) {
        const node=id(field), s=data.fields[field];
        if(typeof s!=="string"||s.length>32)continue;
        if(node.tagName==="SELECT"&&![...node.options].some(o=>o.value===s))continue;
        node.value=s;
      }
      setAir(data.air||"exhaust");
    } catch { /* fall back to local defaults */ }
  }
  // Scale the view from the same result used for placement. With no valid result,
  // show only the dimensional notation. Never leave a stale size on the drawing.
  function drawSection(){
    const view=id("section-view");
    if(!view||!document.body.classList.contains("vent-window"))return;
    view.hidden=stage!=="size";
    if(view.hidden)return;
    const rect=shape==="rect";
    const ratio=rect?(section?section.width/section.height:1.75):1;
    const halfWidth=Math.min(105,60*ratio),halfHeight=Math.min(60,105/ratio);
    const left=165-halfWidth, right=165+halfWidth, top=93-halfHeight, bottom=93+halfHeight;
    const attrs=(key,values)=>{
      const element=id("section-"+key);
      for(const [name,value] of Object.entries(values))element.setAttribute(name,value);
      return element;
    };
    attrs("shape",{x:left,y:top,width:halfWidth*2,height:halfHeight*2,rx:rect?0:halfWidth});
    attrs("axis",{d:`M${left-12} 93H${right+12} M165 ${top-12}V${bottom+12}`});
    const y=bottom+22,x=right+23;
    const tick=(a,b)=>`M${a-4} ${b+4}l8 -8`;
    const dim=`M${left} 93V${y+6} M${right} 93V${y+6} M${left-6} ${y}H${right+6}`+tick(left,y)+tick(right,y);
    attrs("dim",{d:dim+(rect?`M165 ${top}H${x+6} M165 ${bottom}H${x+6} M${x} ${top-6}V${bottom+6}`+tick(x,top)+tick(x,bottom):"")});
    attrs("width",{y:y+19}).textContent=section?(rect?"":"Ø")+section.width:rect?"A":"Ø D";
    attrs("height",{transform:`translate(${x+19} 93) rotate(-90)`}).textContent=rect?(section?section.height:"B"):"";
  }
  function update() {
    if(stage==="axon"||stage==="balance"){
      id("profile").hidden=id("shade").hidden=id("summary").hidden=id("problem").hidden=true;
      sync();return;
    }
    updateProfile();
    if(stage==="node"){previewSymbol();sync();return;}
    const rect=shape==="rect";
    id("rect").setAttribute("aria-pressed",rect);
    id("round").setAttribute("aria-pressed",!rect);
    id("automatic").checked=automatic;
    id("height").parentElement.hidden=!rect;
    id("width").parentElement.hidden=!rect||automatic;
    id("diameter").parentElement.hidden=rect||automatic;
    id("step").parentElement.hidden=!automatic;
    id("limit").parentElement.hidden=!automatic;
    id("trace-width").parentElement.hidden=!quick();
    id("mode").parentElement.hidden=quick();
    const labelOnly=quick()||id("mode").value==="outline";
    const channelWidth=quick()?measure("trace-width"):section?.width;
    id("radius").placeholder=channelWidth?number(defaultRadius(channelWidth),3):"Авто";
    id("radius").parentElement.classList.toggle("vent-span",!quick());
    id("system").parentElement.hidden=labelOnly;
    id("text-height").parentElement.hidden=labelOnly;
    id("tag").hidden=labelOnly;
    id("plot-options").classList.toggle("vent-only",labelOnly);
    try {
      section=calculate({shape,automatic,flow:measure("flow"),limit:measure("limit"),step:measure("step"),
        height:measure("height"),width:measure(rect?"width":"diameter")});
      const {width,height,size,flow,area,speed}=section;
      const aspect=rect?width/height:1;
      const sw=Math.min(48,34*aspect),sh=Math.min(34,48/aspect);
      const cross=id("cross");
      for(const [k,v] of Object.entries({width:sw,height:sh,x:28-sw/2,y:21-sh/2,rx:rect?0:sw/2}))cross.setAttribute(k,v);
      id("size").textContent=size+" мм";
      id("speed").textContent=(speed<.005?"< 0,005":number(speed,3))+" м/с";
      id("area").textContent=(area<.00005?"< 0,00005":number(area,5))+" м²";
      id("tag").textContent=[val("system"),size,number(flow,8)+" м³/ч"].filter(Boolean).join("  ");
      id("problem").hidden=true;
      id("summary").hidden=false;
    } catch(e) {
      section=null;
      id("summary").hidden=true;
      id("problem").textContent=stage==="plan"?"Открой «Сечение» и задай расход и размеры или включи «Без расчёта».":e.message;
      id("problem").hidden=false;
      id("tag").textContent="";
    }
    if(stage==="size")drawSection();
    if(quick()){id("summary").hidden=true;id("problem").hidden=true;}
    routePreview();
    sync();
  }
  function showStage(next) {
    if(pending)return;
    if(stage==="node"&&next!=="node")library.leave();
    stage=next;
    if(window.studioNano)id("body").querySelector(".nano-pick").hidden=!["plan","balance","axon"].includes(stage);
    if(id("section-view"))id("section-view").hidden=stage!=="size";
    dialog.classList.toggle("vent-library-open",stage==="node");
    const drawing=stage==="plan",nodes=stage==="node",scheme=stage==="axon", exchange=stage==="balance";
    id("tab-balance").setAttribute("aria-pressed",exchange);
    id("air-box").hidden=exchange;
    dialog.classList.toggle("balance-window",exchange);
    generation++;clearTimeout(previewTimer);
    id("nodes").hidden=!nodes;
    id("insert").hidden=!nodes;
    id("tab-node").setAttribute("aria-pressed",nodes);
    id("status").hidden=stage==="size";
    if(nodes){
      id("summary").hidden=true;
      id("problem").hidden=true;
    }
    status(nodes?"Подготовка узла…":pick?"Выделение сохранено. Проверь трассу.":guide);
    if(!checking&&!routing)status(legacy);
    id("sizing").hidden=drawing||nodes||scheme||exchange;
    id("drawing").hidden=!drawing;
    id("tab-size").setAttribute("aria-pressed",stage==="size");
    id("tab-plan").setAttribute("aria-pressed",drawing);
    id("next").hidden=drawing||nodes||scheme||exchange;
    id("capture").hidden=!drawing;
    id("apply").hidden=!drawing;
    id("cancel").hidden=stage==="size";
    axon?.show(scheme);
    balance.show(exchange);
    if(scheme||exchange){routeSerial++;clearTimeout(routeTimer);}
    id("body").scrollTop=0;
    update();
  }
  async function capture(){
    if(pending||canceling)return;
    sides.plan=emptySides();
    pending=true;pick=null;routePreview();sync();status("Читаю оси в модели…");
    try {
      const drawing=await api("/api/cad");
      const data=await api("/api/ventilation/context",{document:drawing.document,preview:tgvAvailable});
      if(!data.count||!data.geometry||data.document!==drawing.document)throw Error("Выдели оси и считай их заново.");
      pick=data;
      setAir(data.axon?.air||data.air);
      if(data.axon){
        id("unit").checked=false;
        if(id("ends").value!=="none")id("ends").value="end";
      }
      routePreview();
      axon?.rememberTrace(data, detailed()?options(quick()?measure("trace-width"):section?.width):null);
      status(data.axon?"Оси привязаны к вентблоку. Проверь трассу.":"Осей "+(data.routes||data.count)+" · До скругления "+number(data.length/1000,3)+" м");
    } catch(e) {
      status(e.message,true);
    } finally {pending=false;sync();}
  }
  async function draw(){
    if(!pick||pending||canceling||(!quick()&&!section))return;
    const mode=quick()?"outline":val("mode"), outline=mode==="outline";
    const textHeight=outline?1:measure("text-height");
    const system=outline?"ОВ":val("system");
    if(!system||system.includes("%%")||system.includes("%<"))return status("Проверь марку системы.",true);
    if(!Number.isFinite(textHeight)||textHeight<=0)return status("Укажи высоту текста в мм модели.",true);
    const dims=quick()?{width:measure("trace-width"),height:0,flow:null,shape:"round"}:section;
    const {width,height,flow}=dims;
    if(!Number.isSafeInteger(width)||width<1||width>100000)return status("Задай ширину в целых мм от 1 до 100000.",true);
    const radius=bendRadius(width);
    if(pick.routes&&(!Number.isFinite(radius)||radius<=width/2))return status("Радиус отвода по оси должен быть больше "+number(width/2)+" мм.",true);
    const request={...pick,shape:dims.shape,width,height,flow,mode,system,textHeight,radius:pick.routes?radius:null};
    delete request.paths;
    delete request.axon;
    if(detailed()){
      if(!routeReady)return;
      request.style="tgv";request.tgv=options(width);request.radius=radius;
    }
    const axes=pick;
    pending=true;pick=null;routePreview();sync();status("Строю в модели…");
    try {
      const result=await api("/api/ventilation/draw",{...request,air:air()});
      axon?.rememberTrace({...axes,anchorPoint:result.anchorPoint},request.tgv);
      status("Готово. "+number(result.length/1000,3)+" м"+(result.bends?", отводов "+result.bends:"")+", объектов "+result.created+". Отмена по Ctrl+Z.");
      remember();
    } catch(e) {status(e.message,true);}
    finally {pending=false;sync();}
  }
  let parts=[];
  function selectedPart(){
    return parts[id("part").selectedIndex];
  }
  function markPart(){
    const part=selectedPart(),g=id("enlarged").querySelector("g");
    if(!g||!part)return;
    const marker=g.parentNode.querySelectorAll(".vent-badge");
    for(const item of marker)item.classList.toggle("selected",part.key==="reverseEnds"&&item.getAttribute("data-outlet")===String(part.i));
    const mark=document.createElementNS(g.namespaceURI,"path");
    mark.setAttribute("class","vent-current-part");
    mark.setAttribute("vector-effect","non-scaling-stroke");
    mark.setAttribute("d","M"+part.line[0].join(" ")+"L"+part.line[1].join(" "));
    g.querySelector(".vent-current-part")?.remove();
    if(part.key==="flips"||!sides[stage].endBlocks[part.i])g.append(mark);
    const changed=sides[stage][part.key].includes(part.i);
    const outlet=id("outlet");
    outlet.hidden=part.key!=="reverseEnds"||stage==="node"&&!["assembly","pair"].includes(val("kind"));
    outlet.value=String((stage==="node"?library.ends():sides.plan.endDesigns)[part.i]||0);
    id("flip").textContent=part.key==="flips"?"Сменить сторону":"Развернуть";
    id("part-note").textContent=changed?"Направление изменено.":"Щёлкни по номеру выхода или по участку на схеме.";
    id("flip").setAttribute("aria-pressed",changed);
    outlets.mark(sides[stage].endBlocks[part.i]);
  }
  function enlarge(svg){
    const enlarged=svg.cloneNode(true);
    enlarged.removeAttribute("id");
    id("enlarged").replaceChildren(enlarged);
    parts=shading&&tgv()?svg.parts||[]:[];
    id("parts").hidden=!parts.length;
    id("part-note").hidden=!parts.length;
    enlarged.classList.toggle("vent-interactive",!!parts.length);
    if(!parts.length){outlets.close();return;}
    const select=id("part"),last=select.value;
    const frame=enlarged.viewBox.baseVal;
    const group=enlarged.querySelector("g");
    const matrix=group.transform.baseVal.consolidate().matrix;
    const radius=Math.max(frame.width,frame.height)*.021;
    for(const p of parts){
      if(p.key!=="reverseEnds")continue;
      const position=new DOMPoint(...p.line[0]).matrixTransform(matrix);
      const badge=document.createElementNS(enlarged.namespaceURI,"g");
      badge.setAttribute("class","vent-badge");
      badge.setAttribute("data-outlet",p.i);
      badge.setAttribute("aria-hidden","true");
      const tip=new DOMPoint(...p.line[1]).matrixTransform(matrix);
      const vertical=Math.abs(tip.y-position.y)>Math.abs(tip.x-position.x);
      const delta=radius*2.65;
      const x=position.x+(vertical?(position.x<frame.x+frame.width/2?1:-1)*delta:0);
      const y=position.y+(vertical?0:(position.y<frame.y+frame.height/2?1:-1)*delta);
      const inside=(n,lo,w)=>Math.min(lo+w-radius,Math.max(lo+radius,n));
      badge.setAttribute("transform","translate("+inside(x,frame.x,frame.width)+" "+inside(y,frame.y,frame.height)+") scale("+radius+")");
      const circle=document.createElementNS(enlarged.namespaceURI,"circle");
      circle.setAttribute("r","1");
      const text=document.createElementNS(enlarged.namespaceURI,"text");
      text.textContent=p.i+1;
      text.setAttribute("y",".36");
      text.setAttribute("text-anchor","middle");
      badge.append(circle,text);
      enlarged.append(badge);
    }
    const designs=stage==="node"?library.ends():sides.plan.endDesigns;
    select.replaceChildren(...parts.map(p=>{
      const changed=sides[stage][p.key].includes(p.i)||(p.key==="reverseEnds"&&(designs[p.i]||sides[stage].endBlocks[p.i]));
      return new Option((p.key==="flips"?"Участок ":"Выход ")+(p.i+1)+(changed?" *":""),p.key+p.i);
    }));
    if(id("detail").open&&parts.some(p=>p.key+p.i===last))select.value=last;
    markPart();
    enlarged.onclick=e=>{
      if(pending||canceling)return;
      const target=e.target.closest("[data-outlet]")?.getAttribute("data-outlet")??null;
      if(target!==null){select.value="reverseEnds"+target;markPart();return;}
      const matrix=enlarged.querySelector("g").getScreenCTM();
      const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse());
      let best=Infinity,at=-1;
      parts.forEach(({line:[[x,y],[u,v]]},i)=>{
        const dx=u-x,dy=v-y;
        const t=Math.max(0,Math.min(1,((p.x-x)*dx+(p.y-y)*dy)/(dx*dx+dy*dy)));
        const distance=Math.hypot(p.x-x-t*dx,p.y-y-t*dy);
        if(distance<best){best=distance;at=i;}
      });
      if(at>=0){select.selectedIndex=at;markPart();}
    };
  }
  function setupPreview(){
    const zoom=document.createElement("dialog");
    zoom.id="vent-detail";
    zoom.setAttribute("aria-labelledby","vent-detail-title");
    zoom.innerHTML='<header><h2 id="vent-detail-title"></h2><button id="vent-back">К настройкам</button></header>'+
      '<div id="vent-parts" hidden><select id="vent-part" aria-label="Участок или решётка"></select>'+
      '<select id="vent-outlet" hidden aria-label="Блок на выходе"><option value="0">Стандарт</option><option value="1">Контур</option><option value="2">Диагональ</option><option value="3">Крест</option><option value="4">Решётка</option></select>'+
      '<button id="vent-flip">Сменить сторону</button><button id="vent-reset-parts" title="Сбросить все выходы и направления дуг">Сбросить всё</button></div>'+
      '<div id="vent-enlarged"></div><small id="vent-part-note" role="status" hidden></small>';
    dialog.append(zoom);
    outlets=window.createVentOutlets({id,api,measure,shapePath,
      active(){
        const index=selectedPart()?.i;
        return {index,block:sides[stage].endBlocks[index],document:stage==="plan"?pick?.document:null};
      },
      assign(block){
        const part=selectedPart();
        if(part?.key!=="reverseEnds")return;
        sides[stage].endBlocks[part.i]=block;
        update();
      }});
    id("back").onclick=()=>zoom.close();
    id("part").onchange=markPart;
    id("per-run").onclick=()=>id(stage==="node"?"node-zoom":"path-zoom").click();
    id("reset-parts").onclick=()=>{sides[stage]=emptySides();if(stage==="node")library.setEnds({});update();};
    id("outlet").onchange=()=>{
      const part=selectedPart();
      if(part?.key!=="reverseEnds")return;
      if(val("outlet")==="drawing"){void outlets.load();return;}
      outlets.close();
      delete sides[stage].endBlocks[part.i];
      const ends=stage==="node"?library.ends():sides.plan.endDesigns;
      if(val("outlet")==="0")delete ends[part.i];
      else ends[part.i]=Number(val("outlet"));
      if(stage==="node")library.setEnds(ends);
      update();
    };
    id("flip").onclick=()=>{
      const part=selectedPart();
      if(!part)return;
      const list=sides[stage][part.key];
      sides[stage][part.key]=list.includes(part.i)?list.filter(i=>i!==part.i):[...list,part.i];
      update();
    };
    for(const [name,source] of [["path","path-svg"],["node","symbol"]]){
      const svg=id(source),button=document.createElement("button");
      button.id="vent-"+name+"-zoom";
      button.className="vent-zoom";
      button.title=name==="node"?"Увеличить узел":"Увеличить трассу";
      button.setAttribute("aria-label",button.title);
      button.setAttribute("aria-haspopup","dialog");
      button.innerHTML='<svg width="16" height="16" viewBox="0 0 16 16" stroke="currentColor" stroke-width="1.5" fill="none" aria-hidden="true"><path d="M2 6V2H6 M10 2H14V6 M14 10V14H10 M6 14H2V10"/></svg>';
      svg.after(button);
      svg.onclick=button.onclick=()=>{
        if(pending||button.hidden||!svg.childElementCount)return;
        enlarge(svg);
        const caption=name==="node"?window.studioLanguage.original(id("kind").selectedOptions[0]):"Трасса";
        id("detail-title").textContent=name==="node"?caption+" · "+library.title():"Трасса · Выходы и участки";
        zoom.showModal();
      };
    }
  }
  function mount(){
    dialog=document.createElement("dialog");dialog.id="vent-panel";
    dialog.setAttribute("aria-labelledby","vent-heading");
    dialog.innerHTML='<header><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M3 8h11a3 3 0 1 0-3-3M2 12h17a2.5 2.5 0 1 0-2.5-2.5M4 16h10a3 3 0 1 1-3 3"/></svg><h2 id="vent-heading">Вентиляция</h2><button id="vent-close" aria-label="Закрыть вентиляцию">×</button></header>'+
      '<nav id="vent-nav" aria-label="Воздуховоды"><button id="vent-tab-balance" title="Воздухообмен квартир">Обмен</button><button id="vent-tab-size">Сечение</button><button id="vent-tab-plan">Трасса</button><button id="vent-tab-node">Узлы</button><button id="vent-check-open" title="Проверка трасс в отдельном окне" aria-label="Проверка трасс">Проверка</button></nav>'+
      '<div id="vent-body"><fieldset id="vent-air-box" aria-label="Слой системы"><input type="hidden" id="vent-air" value="exhaust">'+
      '<button id="vent-exhaust" aria-pressed="true" title="Вентиляция - Вытяжка">Вытяжка</button>'+
      '<button id="vent-supply" aria-pressed="false" title="Вентиляция - Приток">Приток</button>'+
      '<button id="vent-room-open" title="Площадь комнаты в отдельном окне">Площадь ↗</button></fieldset>'+
      '<fieldset id="vent-profile" hidden aria-label="Оформление вентиляции">'+
      '<label>Стиль<select id="vent-style"><option value="tgv">Подробный</option><option value="plain">Упрощённый</option></select></label>'+
      '<label class="vent-check" title="Контур 0,20 мм и ось 0,09 мм. По умолчанию 1 и 0,5 мм."><input id="vent-thin" type="checkbox">Тонкие линии</label></fieldset>'+
      '<fieldset id="vent-shade" hidden aria-label="Направление дуг в кружках">'+
      '<label>Дуги в кружках<select id="vent-shadow"><option value="auto">Авто</option><option value="left">Слева</option><option value="right">Справа</option><option value="none">Нет</option></select></label>'+
      '<button id="vent-per-run" aria-haspopup="dialog">По участкам</button></fieldset>'+
      '<fieldset id="vent-sizing" aria-label="Расчёт сечения">'+
      '<div class="vent-pair"><button id="vent-round">Круглое</button><button id="vent-rect">Прямоугольное</button></div>'+
      '<div class="vent-fields"><label>Расход, м³/ч<input id="vent-flow" inputmode="decimal" placeholder="Например, 800"></label>'+
      '<label>Макс. скорость, м/с<input id="vent-limit" inputmode="decimal" placeholder="Задай скорость"></label>'+
      '<label>Высота, мм<input id="vent-height" inputmode="numeric" value="200"></label>'+
      '<label>Шаг, мм<select id="vent-step"><option>1</option><option>5</option><option>10</option><option>25</option><option selected>50</option><option>100</option></select></label>'+
      '<label>Диаметр, мм<input id="vent-diameter" inputmode="numeric"></label>'+
      '<label>Ширина, мм<input id="vent-width" inputmode="numeric"></label></div>'+
      '<label class="vent-auto"><input type="checkbox" id="vent-automatic" checked>Подбирать по скорости</label></fieldset>'+
      '<div id="vent-summary" role="status"><svg width="56" height="42" viewBox="0 0 56 42" aria-hidden="true"><rect id="vent-cross" stroke="#1c59a5" fill="#dbe9fe" stroke-width="1.5"/><path d="M1 21h54M28 0v42" stroke="#687b91" stroke-dasharray="6 2 1 2"/></svg><div><strong id="vent-size"></strong><small id="vent-area"></small></div><b id="vent-speed"></b></div>'+
      '<p id="vent-problem" role="status"></p>'+
      '<div id="vent-section-view" hidden aria-hidden="true"><svg viewBox="0 0 360 218">'+
      '<rect id="vent-section-shape"/><path id="vent-section-axis"/><path id="vent-section-dim"/>'+
      '<text id="vent-section-width" x="165"></text><text id="vent-section-height"></text></svg></div>'+
      '<fieldset id="vent-drawing" aria-label="Построение трассы">'+
      '<div class="vent-tools"><button id="vent-start">Начертить ось</button><label class="vent-check"><input id="vent-quick" type="checkbox">Без расчёта</label></div>'+
      '<div id="vent-plot-options" class="vent-fields">'+
      '<label>Ширина, мм<input id="vent-trace-width" inputmode="numeric" value="75"></label>'+
      '<label>Радиус по оси, мм<input id="vent-radius" inputmode="decimal" placeholder="По ширине"></label>'+
      '<label>Система<input id="vent-system" maxlength="32" value="В1"></label>'+
      '<label>Текст, мм модели<input id="vent-text-height" inputmode="decimal" value="125"></label>'+
      '<label class="vent-span">Построить<select id="vent-mode"><option value="outline">Только контуры</option><option value="both">Контуры и марки</option><option value="label">Только марки</option></select></label></div>'+
      '<div class="vent-tools" id="vent-guides-tools" hidden><label class="vent-check" title="Для новых полилиний будет создан непечатаемый слой «Вентиляция - Оси»"><input id="vent-guides" type="checkbox">Отдельный слой осей</label><button id="vent-toggle-guides" title="Включить или выключить слой «Вентиляция - Оси»">Показать / скрыть</button></div>'+
      '<output id="vent-tag"></output><div id="vent-tgv-fields" hidden>'+
      '<div class="vent-fields"><label>Окончания<select id="vent-ends"><option value="end">В конце</option><option value="both">Оба конца</option><option value="start">В начале</option><option value="none">Без окончаний</option></select></label>'+
      '<label>Размер, мм<input id="vent-terminal" inputmode="numeric"></label></div>'+
      '<div class="vent-tgv-checks"><label class="vent-check"><input id="vent-unit" type="checkbox">Вентблок 400×300</label>'+
      '</div></div>'+
      '<div id="vent-path-view" hidden><svg id="vent-path-svg" role="img" aria-label="Предпросмотр трассы на плане"></svg><small id="vent-path-label" role="status"></small></div>'+
      '<p id="vent-path-error" role="alert"></p></fieldset>'+
      '<fieldset id="vent-nodes" aria-label="Узлы на плане"><div class="vent-fields">'+
      '<div class="vent-node-head vent-span"><select id="vent-kind" aria-label="Узел"><option value="assembly">Разводка · 3 выхода</option><option value="pair">Разводка · 2 выхода</option><option value="wall">Пристенный знак</option><option value="unit">Вентблок</option><option value="shaft">Шахта</option><option value="end">Окончание канала</option></select><button id="vent-reset" title="Сбросить параметры узла">Сбросить</button></div>'+
      '<label>Ширина, мм<input id="vent-box-width" inputmode="numeric" value="400"></label>'+
      '<label>Глубина, мм<input id="vent-box-depth" inputmode="numeric" value="300"></label>'+
      '<label>Длина, мм<input id="vent-wall-length" inputmode="numeric" value="550"></label>'+
      '<label>Ширина, мм<input id="vent-wall-width" inputmode="numeric" value="100"></label>'+
      '<label>Канал, мм<input id="vent-duct" inputmode="numeric" value="75"></label>'+
      '<label>Окончание, мм<input id="vent-end" inputmode="numeric" value="200"></label>'+
      '<label>Поворот<select id="vent-angle"><option value="0">0°</option><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></label>'+
      '<label class="vent-check"><input id="vent-mirror" type="checkbox">Отразить</label></div>'+
      '<p id="vent-symbol-error" role="alert"></p><div class="vent-sketch"><svg id="vent-symbol" role="img" aria-label="Вид узла сверху с точкой вставки"></svg></div></fieldset></div>'+
      '<p id="vent-status" role="status"></p>'+
      '<footer><button id="vent-next" class="vent-primary">К трассе</button><button id="vent-cancel" title="Снять команду AutoCAD">Снять команду</button><button id="vent-capture">Считать оси</button><button id="vent-apply" class="vent-primary">Построить</button><button id="vent-insert" class="vent-primary">Вставить на план</button></footer>';
    document.body.append(dialog);
    window.studioNano?.mount(id("body"));
    balance=window.airExchange({id,api,status,utility,number,
      lock(value){pending=value;sync();},
      apply(duct){
        automatic=false;
        shape=duct.height?"rect":"round";
        setAir("exhaust");
        id("flow").value=number(duct.flow,8);
        id(duct.height?"width":"diameter").value=duct.width;
        if(duct.height)id("height").value=duct.height;
        id("radius").value="";
        id("quick").checked=false;
        showStage("size");
      }});
    setupPreview();
    library=window.createVentBlocks({dialog,id,api,air,update,shapePath,measure});
    if(window.ventAxon)axon=window.ventAxon({dialog,id,showStage,status,api,utility,air,setAir,
      setBusy(value){pending=value;sync();},sync,blocked:()=>pending||checking||canceling});
    dialog.querySelectorAll("input").forEach(i=>i.autocomplete="off");
    load();
    for(const k of ["supply","exhaust"])id(k).onclick=()=>{setAir(k);remember();if(stage!=="axon")update();};
    id("check-open").onclick=()=>utility("check");
    id("room-open").onclick=()=>utility("room");
    id("close").onclick=async()=>{if(!pending&&await prepareClose())dialog.close();};
    dialog.oncancel=e=>{e.preventDefault();if(!pending)id("close").click();};
    dialog.onclose=()=>{balance.show(false);library.leave();sides.node=emptySides();generation++;clearTimeout(previewTimer);pick=null;sides.plan=emptySides();routePreview();axon?.show(false);remember();if(document.body.classList.contains("vent-window")&&(window.openOwnedRoom||dialog.classList.contains("ax-window")))window.closeUtility?.();};
    id("tab-size").onclick=()=>showStage("size");
    id("tab-balance").onclick=()=>showStage("balance");
    id("tab-plan").onclick=()=>{if(!section)id("quick").checked=true;showStage("plan");};
    id("next").onclick=()=>{id("quick").checked=false;showStage("plan");};
    id("tab-node").onclick=()=>showStage("node");
    id("start").onclick=()=>start("path");
    id("toggle-guides").onclick=()=>start("toggle-guides");
    id("insert").onclick=()=>start("insert");
    id("reset").onclick=()=>{
      for(const field of ["box-width","box-depth","duct","end","wall-length","wall-width"])id(field).value=id(field).defaultValue;
      sides.node=emptySides();
      id("shadow").value="auto";
      id("style").value="tgv";id("thin").checked=false;
      id("angle").value="0";id("mirror").checked=false;library.reset();update();
    };
    id("round").onclick=()=>{shape="round";update();};
    id("rect").onclick=()=>{shape="rect";update();};
    id("automatic").onchange=()=>{
      if(automatic&&section)id(shape==="round"?"diameter":"width").value=String(section.width);
      automatic=id("automatic").checked;update();
    };
    dialog.oninput=e=>{
      if(stage==="axon"||stage==="balance")return;
      if(id("detail").contains(e.target)||e.target===id("automatic"))return;
      if(e.target===id("kind"))sides.node=emptySides();
      if(e.target===id("ends")){sides.plan.reverseEnds=[];sides.plan.endDesigns={};sides.plan.endBlocks={};}
      if(e.target===id("shadow")){sides.node.flips=[];sides.plan.flips=[];}
      update();
    };
    id("capture").onclick=capture;
    id("apply").onclick=draw;
    id("cancel").onclick=async()=>{
      if(pending||canceling)return;
      pick=null;pending=true;routePreview();sync();
      try{await cancelCadCommand(id("cancel"));}finally{pending=false;sync();}
    };
  }
  function open(tool="size",source={}){
    if(!dialog)mount();
    if(dialog.open)return;
    if(tool==="axon"&&!axon)tool="node";
    id("mode").value=tool==="both"||tool==="label"?tool:"outline";
    id("quick").checked=tool==="route";
    setAir(source.air);
    dialog.classList.toggle("ax-window",tool==="axon"&&!!axon);
    id("nav").hidden=tool==="axon"&&!!axon;
    if(tool==="axon"&&axon){
      dialog.classList.add("ax-window");
      id("heading").textContent="Аксонометрия вентиляции";
      id("nav").hidden=true;
      id("close").setAttribute("aria-label","Закрыть аксонометрию");
      if(source.last?.paths)axon.rememberTrace(source.last,source.last.setting);
    }
    pick=null;
    dialog.showModal();
    void checkService();
    showStage(tool==="balance"?"balance":tool==="size"?"size":tool==="node"?"node":tool==="axon"&&axon?"axon":"plan");
    if(stage==="size"){id("flow").focus();id("flow").select();}
  }
  async function prepareClose(){
    if(pending)return false;
    if(!balance||await balance.flush())return true;
    if(stage!=="balance")showStage("balance");
    return false;
  }
  return {open,commands,calculate,status,prepareClose,busy:()=>pending};
})();
