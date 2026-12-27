"use strict";

window.networkCanClose=()=>true;
window.openNetwork=async function openModel(source={}){
  const root=document.getElementById("model-root");
  const m=window.modelTools;
  const {terminalName}=window.studioLanguage;
  const {el,literal,tr,number,when,call,button,input,field,row,select,note,roles,popup,review}=m;
  const by=k=>document.getElementById("md-"+k);
  const title={air:"Вентиляция",water:"Водоснабжение",drain:"Канализация",heat:"Отопление"};
  const direction={supply:"Приток",exhaust:"Вытяжка",unknown:"Не задано"};
  const modeName={auto:"По координатам",manual:"Вручную",outside:"Вне помещений",boundary:"Неоднозначно",skip:"Исключено"};
  const tabs={conflicts:"Коллизии",rooms:"Помещения",terminals:"Привязки",routes:"Трассы",materials:"Спецификация",issues:"Проверки"};
  const icons={
    settings:"M3 6h5m5 0h8M3 12h10m5 0h3M3 18h3m5 0h10M8 4h5v4H8zM13 10h5v4h-5zM6 16h5v4H6z",
    reload:"M20 5v6h-6M20 11A8 8 0 1 0 18.5 17",
    history:"M3 4v6h6M3 10a9 9 0 1 1 2 8M12 7v5l3 2",
    add:"M5 12h14M12 5v14",
    import:"M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
    close:"M6 6l12 12M6 18 18 6",
    frame:"M3 8V3h5m8 0h5v5M3 16v5h5m8 0h5v-5M7 7h10v10H7z",
    rotate:"M5 10 2 6m3 4 4-4M5 10a8 8 0 1 1 2 8",
    plus:"M12 5v14M5 12h14",minus:"M5 12h14",
    edit:"M4 20l5-1L20 8l-4-4L5 15zM13 7l4 4",
    sheet:"M5 3h10l4 4v14H5zM14 3v5h5M8 12h8M8 16h8M12 12v4",
    cube:"m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10"
  };
  function icon(name){
    const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 24 24");
    svg.setAttribute("aria-hidden","true");
    const path=document.createElementNS(svg.namespaceURI,"path");
    path.setAttribute("d",icons[name]);svg.append(path);svg.classList.add("md-icon");
    return svg;
  }
  function tool(id,text,fn,style="secondary",glyph=null,compact=false){
    const node=button("",fn,style);
    if(id)node.id="md-"+id;
    if(glyph)node.append(icon(glyph));
    if(compact){
      node.setAttribute("aria-label",tr(text));node.title=tr(text);
      node.classList.add("md-square");
    }else node.append(el("span",text));
    return node;
  }
  function bar(...children){
    const block=el("div",null,"md-line");
    block.append(...children);return block;
  }
  function file(id){
    const picker=el("input");
    picker.type="file";picker.accept="application/json,.json";
    picker.id="md-"+id;picker.hidden=true;return picker;
  }
  function check(text,ticked){
    const label=el("label",null,"md-check");
    const box=input();box.type="checkbox";box.checked=ticked;
    label.append(box,el("span",text));
    return [label,box];
  }
  const alert=(text,bad=false)=>{
    by("status").textContent=text;
    by("status").classList.toggle("md-bad",bad);
  };
  let state,view,pending=false,active="conflicts",selected=null,plan=false;
  const hidden=new Set();
  const address=()=>({id:state.id,rev:state.rev,digest:view.digest});
  const system=key=>view.systems.find(s=>s.id===key);
  const nameOf=key=>key+" · "+system(key).label;
  const nameOfRoom=id=>view.rooms.find(r=>r.id===id)?.name;
  function coordinates(point,places){
    const xyz=literal("bdi",point.map(v=>number(v,places)).join(" / "));
    xyz.dir="ltr";
    return xyz;
  }
  const cssType=type=>"md-"+type;
  const close=()=>{if(!pending&&!m.opened())window.closeUtility();};
  window.networkCanClose=()=>!pending&&!m.opened();
  async function run(task){
    if(pending)return;
    pending=true;
    const focus=document.activeElement;
    root.setAttribute("aria-busy","true");
    root.inert=true;
    try{await task();}
    catch(error){
      alert(error.code==="conflict"?tr("Модель изменилась в другом окне. Обновите список."):error.message,true);
    }finally{
      pending=false;root.inert=false;
      root.setAttribute("aria-busy","false");
      if(focus?.isConnected&&!focus.hidden&&!focus.disabled)focus.focus({preventScroll:true});
      else if(focus?.closest?.(".md-table-wrap"))by("list").focus({preventScroll:true});
    }
  }
  function action(key,label,fn,style="secondary",glyph=null,short=false){
    return tool(key,label,()=>run(fn),style,glyph,short);
  }
  const saveButton=action("example","Пример",()=>change({operation:"example"}));
  const openButton=tool("import","Импорт",()=>by("file").click(),"secondary","import");
  const createButton=action("new","Новая",newModel,"secondary","add");
  const optionsButton=action("options","Параметры модели",editModel,"secondary","settings",true);
  const versionsButton=action("versions","История версий",history,"secondary","history",true);
  const reloadButton=action("reload","Обновить список",()=>load(state?.id),"secondary","reload",true);
  const exitButton=tool("close","Закрыть",close,"secondary","close",true);
  const head=el("div",null,"md-head");
  const stamp=el("div",null,"md-brand");
  stamp.append(icon("cube"),el("h1","Инженерная модель"));
  const projects=el("select");projects.id="md-project";projects.setAttribute("aria-label",tr("Выбрать модель"));
  const about=el("span",null,"md-about");about.id="md-about";about.setAttribute("translate","no");
  const description=el("div",null,"md-title");
  description.append(projects,about);
  const choices=bar(description,reloadButton,optionsButton,versionsButton);
  choices.classList.add("md-choices");
  head.append(stamp,choices,bar(createButton,saveButton,openButton,exitButton));
  const empty=el("section",null,"md-start");
  const tips=el("ol");
  for(const text of ["Откройте расчёт вентиляции, ВК или отопления.","Нажмите «В модель» и выберите проект.",
    "Сопоставьте системы, проверьте зазоры и выгрузите общую спецификацию."])tips.append(el("li",text));
  empty.append(icon("cube"),el("h2","Объедините расчёты в одной модели"),tips,
    bar(action("try","Открыть пример",()=>change({operation:"example"}),"primary"),tool("read","Импорт JSON",()=>by("file").click())));
  const main=el("div",null,"md-main");
  const side=el("aside",null,"md-side");
  const count=el("span");count.id="md-count";
  const list=el("div",null,"md-items");list.id="md-systems";
  const all=tool("all","Показать все",()=>{hidden.clear();systems();draw();},"md-link");
  const add=action("add-system","Добавить расчёт",addSystem,"secondary","add");
  const foot=el("div",null,"md-source");
  const link=el("strong");link.id="md-link";link.setAttribute("translate","no");
  const sourceNote=el("p");sourceNote.id="md-origin";
  const verify=action("verify","Проверить DWG",verifyDrawing);
  foot.append(link,sourceNote,verify);
  const narrow=matchMedia("(max-width:800px)");
  const toggle=tool("toggle","Состав модели",()=>fold(!side.classList.contains("md-folded")),"md-link");
  toggle.setAttribute("aria-controls","md-systems");
  function fold(collapsed){
    side.classList.toggle("md-folded",collapsed);
    toggle.setAttribute("aria-expanded",String(!collapsed));
    toggle.textContent=tr(collapsed?"Развернуть":"Свернуть");
    toggle.hidden=!narrow.matches;
  }
  narrow.addEventListener("change",()=>fold(narrow.matches));
  fold(narrow.matches);
  side.append(bar(el("h2","Системы"),count,all,toggle),list,add,foot);
  const desk=el("section",null,"md-desk");
  const stats=el("div",null,"md-stats");
  stats.id="md-stats";
  const stage=el("div",null,"md-stage");
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.id="md-map";svg.setAttribute("tabindex","0");svg.setAttribute("role","img");
  svg.setAttribute("aria-label",tr("Схема систем. Стрелки перемещают вид, плюс и минус меняют масштаб. Home показывает всю модель."));
  const scene=window.modelScene(svg,choose);
  const mode=bar(tool("iso","Аксонометрия",()=>setPlan(false),"md-view"),tool("plan","План",()=>setPlan(true),"md-view"));
  const controls=bar(...[["rotate","Повернуть вид",()=>scene.rotate()],["minus","Отдалить",()=>scene.scale(1/1.35)],
    ["plus","Приблизить",()=>scene.scale(1.35)],["frame","Показать всю модель",()=>clearFocus()]].map(
      ([id,label,fn])=>tool(id,label,fn,"md-view",id,true)));
  const hud=bar(mode,controls);
  hud.classList.add("md-hud");
  const caption=literal("div","","md-caption");caption.id="md-caption";
  stage.append(hud,svg,caption);
  const tabBar=el("div",null,"md-tabs");
  tabBar.setAttribute("role","tablist");tabBar.setAttribute("aria-label",tr("Данные модели"));
  const content=el("div",null,"md-table-wrap");
  content.id="md-list";content.setAttribute("role","tabpanel");content.tabIndex=0;
  for(const [id,title] of Object.entries(tabs)){
    const tab=tool("tab-"+id,title,()=>changeTab(id),"md-tab");
    tab.setAttribute("role","tab");tab.setAttribute("aria-controls","md-list");
    tab.addEventListener("keydown",event=>{
      const keys=Object.keys(tabs);
      const delta=document.documentElement.dir==="rtl"?-1:1;
      const i=keys.indexOf(id);
      const j={ArrowRight:i+delta,ArrowLeft:i-delta,End:keys.length-1,Home:0}[event.key];
      if(j==null)return;
      event.preventDefault();
      const next=keys[(j+keys.length)%keys.length];
      changeTab(next);by("tab-"+next).focus();
    });
    tabBar.append(tab);
  }
  desk.append(stats,stage,tabBar,content);
  main.append(side,desk);
  const status=el("p",null,"md-status");
  status.setAttribute("role","status");status.setAttribute("aria-live","polite");status.id="md-status";
  const footer=el("footer",null,"md-footer");
  const copy=action("json","JSON",()=>download("copy","CadStudio-Model.json"));
  const xlsx=action("excel","Excel",()=>download("xlsx","CadStudio-Model.xlsx"),"secondary","sheet");
  const exportAP=action("ap","CADBereit",exchange);
  const insert=action("insert","Вставить в DWG",place,"primary");
  footer.append(status,bar(copy,xlsx,exportAP,insert));
  root.append(head,empty,main,footer,file("file"),file("sync-file"),file("calc-file"));
  main.hidden=empty.hidden=true;
  const modelButtons=[versionsButton,optionsButton,copy,xlsx,exportAP,insert];
  for(const b of modelButtons)b.disabled=true;
  setPlan(false);
  function setPlan(value){
    plan=value;
    by("plan").setAttribute("aria-pressed",String(plan));
    by("iso").setAttribute("aria-pressed",String(!plan));
    scene.plan(plan);
  }
  function draw(){
    selected=null;
    scene.render(view,hidden);
    caption.textContent=tr("Зазор")+" "+number(view.clearance)+" "+tr("мм")+"  ·  "+
      tr("Видимые системы")+" "+(view.systems.length-hidden.size)+"/"+view.systems.length;
    for(const node of content.querySelectorAll(".md-selected"))node.classList.remove("md-selected");
  }
  function clearFocus(){
    draw();
  }
  function systems(){
    count.textContent=view.systems.length;
    all.hidden=!hidden.size;
    list.replaceChildren();
    for(const s of view.systems){
      const item=el("div",null,"md-item "+cssType(s.medium));
      const label=el("label"),box=input();
      box.type="checkbox";box.checked=!hidden.has(s.id);box.dataset.system=s.id;
      const code=literal("span",s.id,"md-code");
      label.append(box,code,literal("strong",s.label));
      const edit=action(null,"Параметры системы",()=>details(s),"secondary","edit",true);
      edit.dataset.editSystem=s.id;
      edit.setAttribute("aria-label",tr("Параметры системы")+" "+s.id);
      const what=s.medium==="air"&&s.role!=="unknown"?direction[s.role]:title[s.medium];
      const info=literal("p",tr(what)+" · "+number(s.flow,3)+"\u00a0"+tr(s.unit));
      const size=s.medium==="heat"?number(s.watts,0)+" "+tr("Вт")+" · "+number(s.sections)+" "+tr("секц."):
        number(s.length,3)+" "+tr("м")+" · "+number(s.count)+" "+tr("уч.");
      item.append(bar(label,edit),info,literal("p",size));
      if(s.outdated||!s.ready||s.override){
        item.append(el("p",s.outdated?"Есть новый расчёт":!s.ready?"Требуется проверка":"Изменено в модели","md-note-status"));
      }
      item.classList.toggle("md-hidden",!box.checked);
      box.onchange=()=>{
        if(box.checked)hidden.delete(s.id);else hidden.add(s.id);
        item.classList.toggle("md-hidden",!box.checked);
        all.hidden=!hidden.size;
        draw();
      };
      list.append(item);
    }
    if(!view.systems.length)list.append(note("Добавьте расчёт из его окна или загрузите копию JSON."));
    link.textContent=view.drawing||tr("Локальная копия");
    sourceNote.textContent=view.bound?"Перед вставкой программа сверит все исходные объекты.":"Системы без связи с DWG можно редактировать и выгружать.";
    verify.hidden=!view.bound;
  }
  function overview(){
    stats.replaceChildren();
    for(const [label,value,d] of [["Трассы, м",view.total.length,3],["Площадь, м²",view.total.area,2],
      ["Нагрузка, Вт",view.total.watts,1],["Секции",view.total.sections,0],["Коллизии",view.totalConflicts,0]]){
      const box=el("div");
      box.append(el("span",label),literal("strong",number(value,d)));
      if(label==="Коллизии"&&value)box.className="md-attention";
      stats.append(box);
    }
    for(const k of Object.keys(tabs)){
      const tab=by("tab-"+k);
      tab.querySelector("small")?.remove();
      tab.append(el("small",k==="conflicts"?view.totalConflicts:view[k].length));
    }
  }
  function render(next){
    const changed=next?.id!==state?.id;
    state=next;view=state?.view;
    empty.hidden=!!view;main.hidden=!view;
    projects.hidden=!view;choices.hidden=!view;
    createButton.hidden=false;
    saveButton.hidden=!view;
    openButton.hidden=!view;
    for(const b of modelButtons)b.disabled=!view;
    if(!view){
      alert("Создайте модель или откройте учебный пример.");
      return;
    }
    projects.value=state.id;
    about.textContent=(view.drawing||tr("Локальная копия"))+" · v"+state.rev;
    xlsx.disabled=exportAP.disabled=!view.systems.length;
    insert.disabled=!view.bound||!view.materials.length||view.systems.some(s=>!s.canSchedule||s.outdated||!s.linked);
    insert.title=insert.disabled?tr("Для вставки нужны актуальные расчёты из одного DWG."):"";
    versionsButton.disabled=state.versions.length<2;
    if(changed){
      hidden.clear();
      active=view.totalConflicts?"conflicts":view.routes.length?"routes":view.rooms.length?"rooms":"issues";
    }
    for(const id of hidden)if(!system(id))hidden.delete(id);
    systems();overview();draw();changeTab(active);
    alert(view.bound?"Сверьте модель с текущим DWG перед выпуском.":"Модель сохранена на этом компьютере.");
  }
  async function load(id,ready){
    const {rows}=await call("list");
    const next=rows.some(r=>r.id===id)?id:rows[0]?.id;
    const answer=ready?.id===next&&ready?.rev===rows.find(r=>r.id===next)?.rev?ready:next?await call("open",{id:next}):null;
    projects.replaceChildren();
    for(const r of rows){
      const option=literal("option",r.title+" · v"+r.rev+(r.drawing?" · "+r.drawing:"")+" · #"+r.id.slice(0,6));
      option.value=r.id;projects.append(option);
    }
    render(answer);
  }
  projects.onchange=()=>run(async()=>{
    const requested=projects.value;
    projects.value=state.id;
    await load(requested);
  });
  async function accept(answer){
    if(!answer?.view)return;
    await load(answer.id,answer);
    alert(tr("Модель сохранена.")+" "+answer.view.title+" · v"+answer.rev);
  }
  async function change(raw){await accept(await review(raw));}
  function changeTab(kind){
    if(active!==kind)clearFocus();
    active=kind;
    for(const k of Object.keys(tabs)){
      const tab=by("tab-"+k);
      tab.setAttribute("aria-selected",String(k===active));tab.tabIndex=k===active?0:-1;
    }
    content.setAttribute("aria-labelledby","md-tab-"+active);
    content.replaceChildren();content.scrollTop=content.scrollLeft=0;
    const table=el("table",null,"md-table");
    const header=table.createTHead().insertRow(),body=table.createTBody();
    const columns=(...names)=>{
      for(const name of names){
        const th=el("th",name);th.scope="col";header.append(th);
      }
    };
    function line(id,...values){
      const r=body.insertRow();
      if(id)r.dataset.focus=id;
      for(const value of values){
        const cell=r.insertCell();
        if(value instanceof Node)cell.append(value);
        else cell.append(literal("span",value));
      }
      return r;
    }
    function locate(id,text){
      const b=button(text,()=>go(id,true),"md-link");
      b.setAttribute("translate","no");
      b.setAttribute("aria-label",tr("Показать на схеме")+" "+text);
      return b;
    }
    function blank(text){
      const p=note(text);p.className="md-blank";content.append(p);
    }
    if(active==="conflicts"){
      columns("Место","Участок A","Участок B","Зазор, мм","Состояние","Координаты XYZ, мм");
      for(const [i,t] of view.conflicts.entries()){
        const gap=el("strong",number(t.gap,2),t.overlap?"md-bad":"md-low");
        line(String(i),locate(String(i),tr("№")+" "+number(i+1)),t.first+" · "+t.a,t.second+" · "+t.b,gap,
          el("span",t.overlap?"Пересечение":t.gap<=1e-7?"Касание":"Малый зазор"),coordinates(t.point,1));
      }
      if(!view.conflicts.length)blank(view.systems.length<2?"Для проверки добавьте вторую систему.":
        "По указанным габаритам конфликтов между системами не найдено.");
    }
    if(active==="rooms"){
      columns("Помещение","Площадь, м²","Приток","Вытяжка","Баланс","В отоплении, м³/ч","Нагрузка, Вт","Секции","Точки ВК","Приборы ВК","Действие");
      for(const r of view.rooms){
        const apply=action(null,"Учесть расход",()=>useAir(r),"md-link");
        apply.disabled=!!r.unknown||!(r.supply||r.exhaust);
        line(r.id,locate(r.id,r.name),number(r.area),number(r.supply),number(r.exhaust),number(r.balance),
          number(r.air),number(r.watts,1),number(r.sections),number(r.connections),number(r.fixtures),apply);
      }
      if(!view.rooms.length)blank("Добавьте расчёт отопления с границами помещений.");
    }
    if(active==="terminals"){
      columns("Точка","Наименование","Расход","Помещение","Привязка","Отметка, мм","Действие");
      for(const t of view.terminals){
        const change=action(null,"Назначить",()=>assign(t),"md-link");
        change.setAttribute("aria-label",tr("Назначить")+" "+t.id);
        const unit=system(t.key).unit;
        const desc=t.medium==="air"?" · "+tr(direction[t.role]):"";
        line(t.id,locate(t.id,t.id),terminalName(t)+desc,number(t.flow,5)+" "+tr(unit),
          nameOfRoom(t.room)||"·",el("span",modeName[t.mode]),number(t.point[2]),change);
      }
      if(!view.terminals.length)blank("Добавьте сеть с конечными точками.");
    }
    if(active==="routes"){
      columns("Участок","Система","Сечение, мм","Длина, м","Расход","Скорость, м/с","Начало Z, мм","Конец Z, мм","Уклон, м/м");
      for(const r of view.routes){
        const id=r.key+"."+r.part;
        const [a,b]=r.reverse?[r.xyz[1],r.xyz[0]]:r.xyz;
        line(id,locate(id,id),system(r.key).label,r.size,number(r.length,3),number(r.flow,5)+" "+tr(system(r.key).unit),
          number(r.velocity,3),number(a[2]),number(b[2]),number(r.slope,5));
      }
      if(!view.routes.length)blank("Добавьте расчёт с трассами.");
    }
    if(active==="materials"){
      columns("Поз.","Система","Наименование","Материал","Параметры","Ед.","Количество","Поверхность, м²");
      for(const p of view.materials){
        const personal=!p.size&&view.terminals.some(t=>t.key===p.key&&t.kind==="custom"&&t.name===p.name);
        line(null,p.num,nameOf(p.key),personal?p.name:tr(p.name),p.material||"·",tr(p.size)||"·",tr(p.unit),number(p.quantity,3),number(p.surface,3));
      }
      if(!view.materials.length)blank("В модели пока нет позиций.");
    }
    if(active==="issues"){
      columns("Система","Элемент","Замечание");
      for(const t of view.issues){
        const target=t.key+"."+t.part;
        let part=t.part||"·";
        const route=view.routes.find(r=>r.key===t.key&&r.part===t.part);
        const room=view.rooms.find(r=>r.id===t.part);
        const end=view.terminals.find(r=>r.id===target);
        if(route||room||end)part=button(t.part,()=>choose(room?{room:t.part}:route?{route:target}:{terminal:target}),"md-link");
        line(null,nameOf(t.key),part,el("span",t.message));
      }
      if(!view.issues.length)blank(view.systems.length?"Нет замечаний по исходным данным.":"Добавьте первый расчёт в модель.");
    }
    if(body.rows.length)content.append(table);
    if(active==="conflicts"){
      const more=view.totalConflicts>view.conflicts.length;
      if(more)content.append(note("Показаны 250 наименьших зазоров.",true));
      content.append(note("Проверяются разные системы, прямые участки и корпуса радиаторов. Фасонные части и подводки отопления не учитываются."));
      content.append(note("Для ВК добавьте стенку и изоляцию к радиусу. У торцов круглых участков возможна консервативная оценка."));
    }
  }
  function choose(hit){
    const mapping={conflict:"conflicts",room:"rooms",terminal:"terminals",route:"routes",device:"rooms"};
    const key=Object.keys(mapping).find(k=>hit[k]!=null);
    if(!key)return;
    const id=key==="device"?view.devices.find(d=>d.id===hit[key])?.room:hit[key];
    changeTab(mapping[key]);
    go(id,false);
  }
  function go(id,fromTable){
    let target,text;
    if(active==="conflicts"){
      const t=view.conflicts[Number(id)];
      if(!t)return;
      target={type:"conflict",conflict:Number(id),point:t.point,refs:new Set([t.first+"."+t.a,t.second+"."+t.b])};
      text=nameOf(t.first)+" / "+nameOf(t.second)+"  ·  "+tr("Зазор")+" "+number(t.gap,2)+" "+tr("мм");
      hidden.delete(t.first);hidden.delete(t.second);
    }
    if(active==="rooms"){
      const r=view.rooms.find(r=>r.id===id);
      if(!r)return;
      target={type:"room",room:r.id,point:[...r.point,r.z]};
      text=r.name+" · "+number(r.area)+" "+tr("м²")+" · "+number(r.watts)+" "+tr("Вт");
      hidden.delete(r.key);
    }
    if(active==="terminals"){
      const t=view.terminals.find(t=>t.id===id);
      if(!t)return;
      const link=view.routes.find(r=>r.key===t.key&&r.end===t.part);
      target={type:"terminal",terminal:t.id,room:t.room,point:t.point,refs:new Set(link?[link.key+"."+link.part]:[])};
      text=id+" · "+terminalName(t)+" · "+(nameOfRoom(t.room)||tr(modeName[t.mode]));
      hidden.delete(t.key);
      if(t.room)hidden.delete(t.room.split(".")[0]);
    }
    if(active==="routes"){
      const t=view.routes.find(t=>t.key+"."+t.part===id);
      if(!t)return;
      target={type:"route",point:scene.mid(...t.xyz),refs:new Set([id])};
      text=id+" · "+t.size+" · "+number(t.length,3)+" "+tr("м")+" · "+number(t.flow,5)+" "+tr(system(t.key).unit);
      hidden.delete(t.key);
    }
    if(!target)return;
    selected=id;systems();scene.show(target);
    caption.textContent=text;
    for(const r of content.querySelectorAll("tr[data-focus]")){
      r.classList.toggle("md-selected",r.dataset.focus===selected);
      if(r.dataset.focus===id&&!fromTable)r.scrollIntoView({block:"nearest",inline:"nearest"});
    }
    if(fromTable&&narrow.matches)stage.scrollIntoView({block:"center"});
  }
  async function newModel(){
    const text=input();text.maxLength=80;text.required=true;
    await accept(await popup("Новая модель",[
      note("Для связи с DWG создайте модель кнопкой «В модель» в окне расчёта. Здесь создаётся независимая копия."),
      field("Название модели",text)],"Проверить",()=>review({operation:"create",title:text.value}),{name:"md-create"}));
  }
  async function editModel(){
    const title=input(view.title);title.maxLength=80;title.required=true;
    const clearance=input(view.clearance,true);
    await accept(await popup("Параметры модели",[field("Название модели",title),field("Минимальный зазор, мм",clearance),
      note("Проверяется расстояние между наружными поверхностями с учётом добавки к радиусу. Касания отмечаются и при нулевом зазоре.")],
      "Проверить",()=>review({...address(),operation:"settings",title:title.value,clearance:clearance.value}),{name:"md-settings"}));
  }
  async function history(){
    const versions=state.versions.slice(1).map(x=>[x.rev,"v"+x.rev+" · "+when(x.updated)+" · "+m.actionName(x.action),true]);
    const choices=select(versions);
    await accept(await popup("История версий",[literal("strong",view.title+" · v"+state.rev),
      note("Восстановление создаёт новую версию. Хранятся 10 последних версий этой модели."),field("Версия",choices)],
      "Проверить",()=>review({...address(),operation:"restore",version:Number(choices.value)}),{name:"md-history"}));
  }
  async function details(s){
    const label=input(s.label);label.required=true;label.maxLength=54;
    const role=roles(s.role);
    const material=input(s.material);material.maxLength=60;
    const cover=input(s.cover,true);
    const shift=s.shift.map(v=>input(v,true));
    const sourceName=s.label===tr(s.system)?s.label:s.system;
    const data=[literal("strong",s.id+" · "+sourceName),field("Название системы",label)];
    if(s.medium==="air")data.push(field("Направление воздуха",role));
    const props=row(field("Материал",material));
    if(s.medium!=="heat")props.append(field("Добавка к радиусу, мм",cover));
    data.push(props,row(...["Сдвиг X, мм","Сдвиг Y, мм","Сдвиг Z, мм"].map((key,i)=>field(key,shift[i]))));
    data.push(note("Смещение применяется только в модели. Объекты DWG останутся на месте."));
    if(s.medium!=="heat")data.push(note("Для ВК в добавку входят стенка и изоляция. Введите толщину с одной стороны."));
    const downloadPart=button("Скачать расчёт",()=>download("part","CadStudio-"+s.id+".json",{key:s.id}).catch(e=>{problem.textContent=e.message;}));
    downloadPart.id="md-part";
    const problem=el("p",null,"md-bad");problem.setAttribute("role","alert");
    const remove=button("Исключить",()=>checkAction("remove"),"secondary");
    remove.id="md-remove";remove.classList.add("md-remove");
    const buttons=bar(downloadPart,remove);
    const inputs=[label,role,material,cover,...shift];
    const initial=inputs.map(field=>field.value);
    const pending=note("Сначала сохраните параметры системы или отмените правки.");
    pending.hidden=true;
    pending.setAttribute("role","status");
    const dirty=()=>inputs.some((field,i)=>field.value!==initial[i]);
    function protectEdits(){
      const changed=dirty();
      pending.hidden=!changed;
      remove.disabled=changed;
      const refresh=buttons.querySelector("#md-refresh");
      if(refresh)refresh.disabled=changed;
    }
    for(const input of inputs){
      input.addEventListener("input",protectEdits);
      input.addEventListener("change",protectEdits);
    }
    if(s.linked){
      const refresh=button("Обновить расчёт",()=>checkAction("refresh"));
      refresh.id="md-refresh";buttons.prepend(refresh);
      if(s.override||s.outdated)data.push(note("Обновление заменит расчёт в модели сохранённой версией из DWG.",true));
    }
    let alternate;
    async function checkAction(operation){
      const dialog=by("system-editor");
      if(!dialog?.open)return;
      if(dirty()){protectEdits();return;}
      const trigger=by(operation==="refresh"?"refresh":"remove");
      const block=e=>e.preventDefault();
      dialog.addEventListener("cancel",block);
      dialog.querySelector("form").inert=true;
      try{
        alternate=await review({...address(),operation,key:s.id});
        if(alternate)dialog.close();
      }catch(e){problem.textContent=e.message;}
      finally{
        dialog.removeEventListener("cancel",block);
        dialog.querySelector("form").inert=false;
        if(dialog.open)trigger.focus({preventScroll:true});
      }
    }
    data.push(pending,buttons,problem);
    const answer=await popup("Параметры системы",data,"Проверить",()=>review({...address(),operation:"edit",key:s.id,
      props:{label:label.value,role:s.medium==="air"?role.value:"",material:material.value,cover:cover.value,shift:shift.map(x=>x.value)}}),
      {name:"md-system-editor"});
    await accept(alternate||answer);
  }
  async function useAir(r){
    const methods=[];
    if(r.supply)methods.push(["supply","Приток"]);
    if(r.exhaust)methods.push(["exhaust","Вытяжка"]);
    methods.push(["max","Большее значение"]);
    const choice=select(methods);
    const summary=literal("p",tr("Приток")+" "+number(r.supply)+" · "+tr("Вытяжка")+" "+number(r.exhaust)+" "+tr("м³/ч"));
    await accept(await popup("Учесть расход",[literal("strong",r.name),summary,field("Источник расхода",choice),
      note("Будет пересчитано отопление комнаты в этой модели. Проверьте долю наружного воздуха, инфильтрацию и рекуперацию.",true)],
      "Проверить",()=>review({...address(),operation:"air",room:r.id,method:choice.value}),{name:"md-air-use"}));
  }
  async function assign(t){
    const choice=select([["","По координатам"],["-","Исключить"],...view.rooms.map(r=>[r.id,r.id+" · "+r.name,true])],
      view.assignments[t.id]||"");
    const position=literal("p","XYZ  ");
    position.append(coordinates(t.point,2)," "+tr("мм"));
    const parts=[literal("strong",t.id+" · "+terminalName(t)),position,
      field("Помещение",choice),note("Автопривязка учитывает границу комнаты и её высоту. Спорные точки требуют ручного выбора.")];
    await accept(await popup("Назначить помещение",parts,"Проверить",()=>{
      const assignments={...view.assignments};
      if(choice.value)assignments[t.id]=choice.value;
      else delete assignments[t.id];
      return review({...address(),operation:"assign",assignments});
    },{name:"md-assignment"}));
  }
  function save(blob,name){
    const link=el("a");
    const url=URL.createObjectURL(blob);
    link.href=url;link.download=name;
    document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  async function download(action,filename,params={}){
    const body={...address(),...params};
    if(action==="copy"||action==="part"){
      const result=await call(action,body);
      save(new Blob([JSON.stringify(action==="part"?result.model:result)],{type:"application/json"}),filename);
    }else{
      const response=await fetch("/api/model/"+action,{method:"POST",
        headers:{"X-Local-Token":localKey,"Content-Type":"application/json"},body:JSON.stringify(body)});
      if(!response.ok)throw Error((await response.json()).error);
      save(await response.blob(),filename);
    }
    alert("Файл подготовлен.");
  }
  async function addSystem(){
    const choices=select([...(view.drawing?[]:[["json","Копия расчёта JSON"]]),
      ["network","Вентиляция"],["water","Водоснабжение"],["drain","Канализация"],["heat","Отопление"]]);
    const result=await popup("Добавить расчёт",[literal("strong",view.title),field("Источник",choices),
      note(view.drawing?"В окне расчёта считайте объекты из того же DWG, нажмите «В модель» и выберите этот проект.":
        "Для независимой модели выберите локальную копию либо нажмите «В модель» из окна расчёта.")],
      "Открыть",()=>choices.value,{name:"md-add-source"});
    if(!result)return;
    if(result==="json")by("calc-file").click();
    else{
      await api("/api/window/utility",{tool:result});
      alert("После добавления обновите список.");
    }
  }
  async function partFile(model){
    const medium=model?.format==="CadStudio.Heating.1"?"heat":model?.medium||"air";
    const data=await api("/api/network/open",{origin:"manual",medium,model});
    const calc={token:data.token,rev:data.rev,digest:data.result.digest,settings:data.settings};
    await accept(await m.offer(calc,view?.drawing?null:state?.id));
  }
  async function verifyDrawing(){
    const report=await call("check",address());
    alert(tr("Проверено систем")+" "+report.count+(report.outdated.length?" · "+tr("Обновите расчёты")+" "+report.outdated.join(", "):""),
      !!report.outdated.length);
  }
  async function place(){
    const scale=input(50,true);
    const info=[literal("strong",view.title+" · "+view.drawing),
      literal("p",tr("Позиции")+" "+view.materials.length+" · "+tr("Коллизии")+" "+view.totalConflicts),
      field("Масштаб оформления 1 к",scale),note("В модели чертежа будет создана новая таблица. Каждая вставка создаёт отдельную копию.")];
    if(view.totalConflicts||view.issues.length)info.push(note("Остались замечания. Проверьте габариты, расходы и состав спецификации.",true));
    const yes=await popup(view.preliminary?"Предварительная спецификация":"Сводная спецификация",
      info,"Указать точку",()=>scale.value,{name:"md-placement"});
    if(!yes)return;
    alert("Укажите в модели точку вставки. Esc отменяет вставку.");
    const result=await call("insert",{...address(),confirm:true,scale:yes});
    alert(tr("Вставлено строк")+" "+result.count);
  }
  async function exchange(){
    const plan=await call("ap-info",address());
    const selectAction=select([["exact","Выгрузить точную модель AP"],["sheets","Выгрузить AP с листами"],
      ["sync","Обновить расходы из report.json"]]);
    const extra=el("div",null,"md-stack");
    const [label,agreed]=check("Подтверждаю перенос переходов в экспортируемой копии.",false);
    const exact=()=>note("Модель AP содержит оси, сечения, помещения и блоки радиаторов. Листами и видами можно управлять в CADBereit.");
    const items=[field("Действие",selectAction),extra];
    function update(){
      extra.replaceChildren();
      agreed.checked=false;
      if(selectAction.value==="sync"){
        extra.append(note("Выберите отчёт из экспортированной версии модели. Из него будут взяты только новые расходы. Исходные расчёты DWG не изменятся."));
        return;
      }
      if(selectAction.value==="exact")extra.append(exact());
      else{
        extra.append(note("Создаются планы и аксонометрии. Проверьте масштаб и размещение подписей перед выпуском."));
        if(plan.warnings.length){
          extra.append(note("Для этой геометрии доступна точная модель без листов.",true));
          for(const message of plan.warnings)extra.append(literal("p",message,"md-warning"));
        }else if(plan.proposals.length){
          extra.append(note("Для прямых тройников CADBereit требуется постоянное сечение на проходе. Изменения касаются только файла AP.",true));
          const list=el("ul",null,"md-diff");
          for(const p of plan.proposals)list.append(literal("li",p.key+" · "+p.part+"   "+p.old+" → "+p.new+
            "   ·   "+number(p.length)+" "+tr("мм")+" "+tr("от тройника")));
          extra.append(list,label);
        }
      }
      if(plan.notice)extra.append(note(plan.notice,true));
    }
    selectAction.onchange=update;update();
    const result=await popup("CADBereit",items,"Продолжить",async()=>{
      if(selectAction.value==="sync")return "sync";
      const sheets=selectAction.value==="sheets";
      if(sheets&&plan.warnings.length)throw Error(tr("Выберите точную модель без листов."));
      if(sheets&&plan.proposals.length&&!agreed.checked)throw Error(tr("Подтвердите перенос переходов."));
      await download("ap",sheets?"CadStudio-Sheets.ap":"CadStudio.ap",{sheets,confirm:agreed.checked});
      return "downloaded";
    },{name:"md-exchange"});
    if(result==="sync")by("sync-file").click();
  }
  async function importReport(data){
    const {rows}=await call("parse",{data});
    const title=input("CADBereit");
    title.maxLength=80;title.required=true;
    const items=[field("Название модели",title),note("Будет создана независимая модель. Для обновления только расходов используйте действие в меню CADBereit.")];
    const fields=[];
    for(const t of rows){
      const section=el("div",null,"md-report");
      const [heading,tick]=check("",true);
      heading.lastElementChild.replaceWith(literal("strong",t.label+" · "+t.count));
      section.append(heading);
      const inputs=el("div",null,"md-stack");
      let code,role,flow,invert,start,height;
      if(t.kind==="rooms"){
        inputs.append(note("Переносятся только контуры, отметки и названия. Заполните ограждения и приборы заново.",true));
        if(t.height){
          height=input("",true);
          inputs.append(field("Недостающая высота, м",height),note("Если поле пусто, используется 3 м или расстояние до следующего этажа, если оно меньше."));
        }
      }else{
        const pipe=t.kind==="pipe";
        const line=el("div",null,"md-row");
        if(pipe){
          code=select([["","Выберите тип"],...["В1","Т3","Т4","К1","К2"].map(k=>[k,k,true])],t.code);
          const [flag,checkBox]=check("Объединять трубы по отметке лотка",t.invert);
          invert=checkBox;
          const show=()=>{flag.hidden=!(code.value==="К1"||code.value==="К2");};
          code.onchange=show;show();
          line.append(field("Система",code));
          inputs.append(line,flag);
        }else{
          role=roles(t.role);
          line.append(field("Направление воздуха",role));inputs.append(line);
        }
        start=input();start.maxLength=10;start.placeholder=tr("Авто");
        line.append(field("Корневой узел",start));
        if(t.flow){
          flow=input("",true);
          inputs.append(field(pipe?"Расход на точку, л/с":"Расход на окончание, м³/ч",flow));
        }else if(pipe)inputs.append(note("Расходы точек загружены из параметров CadStudio."));
      }
      section.append(inputs);items.push(section);
      tick.onchange=()=>{inputs.hidden=!tick.checked;};
      fields.push(()=>{
        if(!tick.checked)return [];
        const type=code?code.value:t.code;
        const params={code:type,root:start?.value.trim().toUpperCase()||null,flow:flow?.value,role:role?.value,
          height:height?.value,invert:!!invert?.checked&&["К1","К2"].includes(type)};
        return [[t.id,params]];
      });
    }
    await accept(await popup("Импорт CADBereit",items,"Проверить",()=>review({
      operation:"cadbereit",title:title.value,data,routes:Object.fromEntries(fields.flatMap(f=>f()))}),{name:"md-report"}));
  }
  function onFile(id,process){
    by(id).onchange=e=>{
      const file=e.target.files[0];e.target.value="";
      if(!file)return;
      void run(async()=>{
        if(file.size>4800000)throw Error(tr("Слишком большой файл."));
        let data;
        try{data=JSON.parse((await file.text()).replace(/^\uFEFF/,""));}
        catch{throw Error(tr("Откройте корректный файл JSON."));}
        await process(data);
      });
    };
  }
  onFile("sync-file",data=>change({...address(),operation:"sync",data}));
  onFile("calc-file",partFile);
  onFile("file",data=>{
    if(data?.format==="CadStudio.Model.1")return change({operation:"import",data});
    if(["CadStudio.Network.1","CadStudio.Heating.1"].includes(data?.format))return partFile(data);
    return importReport(data);
  });
  document.addEventListener("studio-language",()=>{if(view)render(state);});
  await run(()=>load(typeof source.last==="string"?source.last:null));
};
