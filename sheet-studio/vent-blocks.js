"use strict";

// Keep the symbol name as a preference. Always resolve handles in the active drawing.
window.createVentBlocks=({dialog,id,api,air,update,shapePath,measure})=>{
  const storage="cadstudio.vent.blocks.v1";
  const labels=["Стандарт","Контур","Диагональ","Крест","Решётка"];
  const defaults=()=>({source:"stock",design:0,name:"",scale:"1",ends:{}});
  let key="",choice=defaults(),catalogue=null,loadId=0,request=0,iconKey="",memory={};
  const cache=new Map();
  const kind=()=>id("kind").value;
  const source=()=>choice.source;
  const design=()=>choice.design;
  const names=()=>labels.map((v,i)=>kind()==="shaft"&&i===3||kind()==="wall"&&i===1?"Рамка":v);
  const title=()=>source()==="stock"?names()[design()]:source()==="drawing"?"Блок чертежа":"Файл DWG";
  function read(){
    try{
      const data=JSON.parse(localStorage.getItem(storage));
      if(data&&typeof data==="object"&&!Array.isArray(data))memory=data;
    }catch{}
    return memory;
  }
  function save(){
    if(!key)return;
    const all=read();
    all[key]=choice;
    try{localStorage.setItem(storage,JSON.stringify(all));}catch{}
  }
  function readChoice(){
    const saved=read()[key],v=defaults();
    if(!saved)return v;
    if(["stock","drawing","file"].includes(saved.source)&&!(window.studioNano&&saved.source==="file"))v.source=saved.source;
    if(Number.isInteger(saved.design)&&labels[saved.design])v.design=saved.design;
    if(typeof saved.name==="string")v.name=saved.name;
    if(typeof saved.scale==="string")v.scale=saved.scale;
    for(let i=0;i<(kind()==="assembly"?3:kind()==="pair"?2:0);i++){
      const n=saved.ends?.[i];
      if(Number.isInteger(n)&&labels[n])v.ends[i]=n;
    }
    return v;
  }
  dialog.querySelector(".vent-node-head").insertAdjacentHTML("afterend",
    '<div id="vent-sources" role="group" aria-label="Источник блока">'+
      '<button data-src="stock">Готовые</button><button data-src="drawing">В чертеже</button><button data-src="file">Файл DWG</button></div>'+
    '<div id="vent-designs" role="group" aria-label="Варианты оформления"></div>'+
    '<div id="vent-library" hidden>'+
      '<input type="search" id="vent-filter" aria-label="Поиск блока по имени" placeholder="Найти блок по имени…" autocomplete="off">'+
      '<button id="vent-reload" aria-label="Обновить блоки чертежа" title="Обновить блоки чертежа">'+
      '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" width="17" height="17" aria-hidden="true"><path d="M17 3v6h-6M16.5 8A7 7 0 1 0 17 12"/></svg></button>'+
      '<select id="vent-block" aria-label="Блок в текущем чертеже"></select></div>'+
    '<p id="vent-file-info" hidden>Выбери закрытый DWG с одним узлом. AutoCAD вставит всю модель файла как блок. Для повторной вставки открой «В чертеже».</p>');
  id("angle").parentElement.insertAdjacentHTML("afterend",
    '<label hidden>Масштаб<input id="vent-scale" inputmode="decimal" value="1" maxlength="12"></label>');
  const cards=labels.map((_,i)=>{
    const button=document.createElement("button");
    button.innerHTML='<svg aria-hidden="true" focusable="false"><path transform="scale(1 -1)" vector-effect="non-scaling-stroke"/></svg><span></span>';
    button.onclick=()=>{choice.design=i;save();update();};
    id("designs").append(button);
    return button;
  });
  async function thumbnails(){
    const style=id("style").value;
    const shape=["pair","assembly"].includes(kind())?"unit":kind();
    const stamp=style+"."+shape;
    if(iconKey===stamp)return;
    iconKey=stamp;
    const ticket=++request;
    for(const card of cards)card.querySelector("path").removeAttribute("d");
    try{
      if(!cache.has(stamp))cache.set(stamp,api("/api/ventilation/designs",{kind:shape,style}));
      const {designs}=await cache.get(stamp);
      if(ticket!==request||source()!=="stock")return;
      designs.forEach((s,i)=>{
        const svg=cards[i].querySelector("svg");
        svg.firstElementChild.setAttribute("d",shapePath([0,0],s.lines,s.arcs,s.circles));
        const {x,y,width:w,height:h}=svg.getBBox();
        const p=Math.max(w,h)*.08;
        svg.setAttribute("viewBox",[x-p,y-p,w+2*p,h+2*p].join(" "));
      });
    }catch{cache.delete(stamp);if(ticket===request)iconKey="";}
  }
  function filter(){
    const q=id("filter").value.trim().toLocaleLowerCase();
    const list=catalogue.blocks.filter(b=>b.name.toLocaleLowerCase().includes(q));
    const select=id("block");
    const prompt=list.length?"Выбери блок ("+list.length+")":q?"Ничего не найдено":"Нет доступных блоков";
    select.replaceChildren(new Option(prompt,""),...list.map(b=>new Option(b.name,b.handle)));
    select.value=list.find(b=>b.name===choice.name)?.handle||"";
    select.disabled=!list.length;
  }
  function clearList(){
    ++loadId;
    catalogue=null;
    id("filter").value="";
    id("block").replaceChildren(new Option("Читаю блоки…",""));
    id("block").disabled=id("filter").disabled=true;
  }
  async function reload(){
    clearList();
    const ticket=loadId;
    catalogue={loading:true};
    try{
      const {document}=await api("/api/cad");
      if(ticket!==loadId)return;
      const list=await api("/api/ventilation/blocks",{document});
      if(ticket!==loadId)return;
      if(list.document!==document)throw Error("Чертёж сменился. Обнови список блоков.");
      catalogue=list;
      id("filter").disabled=!list.blocks.length;
      filter();
    }catch(e){
      if(ticket!==loadId)return;
      catalogue={error:e.message};
      id("block").replaceChildren(new Option("Список недоступен",""));
    }
    if(dialog.open&&!id("nodes").hidden)update();
  }
  for(const button of id("sources").children)button.onclick=()=>{
    if(source()===button.dataset.src)return;
    choice.source=button.dataset.src;
    clearList();save();update();
  };
  id("filter").oninput=e=>{e.stopPropagation();filter();update();};
  id("block").oninput=e=>{
    e.stopPropagation();
    choice.name=catalogue.blocks.find(b=>b.handle===id("block").value)?.name||"";
    save();update();
  };
  id("reload").onclick=()=>{void reload();update();};
  function sync(){
    const next=air()+":"+kind();
    if(next!==key){
      key=next;choice=readChoice();
      id("scale").value=choice.scale;
      clearList();
    }
    const stock=source()==="stock",drawing=source()==="drawing";
    for(const b of id("sources").children)b.setAttribute("aria-pressed",b.dataset.src===source());
    id("designs").hidden=!stock;
    id("library").hidden=!drawing;
    id("file-info").hidden=source()!=="file";
    id("scale").parentElement.hidden=stock;
    id("insert").textContent=source()==="file"?"Выбрать DWG…":"Вставить на план";
    if(stock){
      const captions=names();
      cards.forEach((card,i)=>{
        card.lastElementChild.textContent=captions[i];
        card.title=captions[i];
        card.setAttribute("aria-pressed",i===design());
      });
      void thumbnails();
    }else{
      iconKey="";
      if(drawing&&!catalogue)void reload();
    }
    return !stock;
  }
  async function prepare(){
    const scale=measure("scale"),angle=measure("angle");
    if(!(scale>=.01&&scale<=100))throw Error("Масштаб блока от 0,01 до 100.");
    if(choice.scale!==id("scale").value){choice.scale=id("scale").value;save();}
    if(source()==="file")return {payload:{blockAction:"block-import",scale,angle},note:"Выбор файла откроется в AutoCAD."};
    if(!catalogue||catalogue.loading)return {note:"Читаю блоки из текущего чертежа…"};
    if(catalogue.error)throw Error(catalogue.error);
    const block=catalogue.blocks.find(b=>b.handle===id("block").value);
    if(!block)return {note:!catalogue.blocks.length?"Нет именованных блоков. Можно вставить узел из файла DWG.":choice.name&&!id("filter").value?"Сохранённого блока здесь нет. Выбери другой.":"Выбери блок из списка."};
    const settings={document:catalogue.document,name:block.name,handle:block.handle,scale,angle};
    const data=await api("/api/ventilation/block-preview",settings);
    const shape=data.lines.length||data.arcs.length||data.circles.length?data:null;
    return {shape,payload:{blockAction:"block-insert",...settings},
      note:!shape?"У блока нет эскиза. Его можно вставить на план.":data.partial?"Эскиз неполный. Вставится весь блок.":"Синяя точка показывает место вставки."};
  }
  function reset(){
    choice=defaults();id("scale").value="1";save();clearList();
  }
  function leave(){key="";iconKey="";request++;clearList();}
  return {sync,prepare,title,design,leave,reset,
    ends:()=>({...choice.ends}),setEnds(ends){choice.ends={...ends};save();}};
};

window.createVentOutlets=({id,api,measure,active,assign,shapePath})=>{
  const outlet=id("outlet");
  outlet.add(new Option("Из чертежа…","drawing"));
  id("parts").insertAdjacentHTML("afterend",
    '<fieldset id="vent-end-box" hidden aria-label="Блок на выбранном выходе">'+
    '<label>Блок чертежа<select id="vent-end-block"></select></label>'+
    '<label>Поворот<select id="vent-end-angle"><option value="0">0°</option><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></label>'+
    '<label>Масштаб<input id="vent-end-scale" inputmode="decimal" maxlength="12" value="1"></label>'+
    '<button id="vent-end-apply">Применить</button></fieldset>');
  const box=id("end-box"),select=id("end-block"),apply=id("end-apply");
  const pictures=new Map();
  let ticket=0,list=null;
  const key=b=>JSON.stringify([b.document,b.handle,b.name]);
  function close(){ticket++;box.hidden=true;list=null;}
  id("detail").addEventListener("close",close);
  function note(message){id("part-note").textContent=message;}
  function showSelected(record){
    if(box.hidden)return;
    const block=record?.handle;
    select.value=record&&list.blocks.find(b=>b.handle===block&&b.name===record.name&&list.document===record.document)?.handle||"";
    id("end-angle").value=String(record?.angle||0);
    id("end-scale").value=String(record?.scale||1).replace(".",",");
    apply.disabled=!select.value;
  }
  function blockNote(block){
    const sketch=pictures.get(key(block));
    const text=!sketch?.path?"Без эскиза":sketch.partial?"Эскиз неполный":"";
    note("Выход "+(active().index+1)+" · "+block.name+(text?" · "+text:""));
  }
  async function load(){
    const t=++ticket;
    list=null;
    box.hidden=false;
    box.disabled=true;
    select.replaceChildren(new Option("Загрузка…",""));
    note("Читаю блоки чертежа…");
    try{
      const {document}=await api("/api/cad");
      if(t!==ticket)return;
      const data=await api("/api/ventilation/blocks",{document});
      if(t!==ticket)return;
      if(data.document!==document||active().document&&active().document!==document)
        throw Error("Чертёж сменился. Считай оси ещё раз.");
      list=data;
      select.replaceChildren(new Option(data.blocks.length?"Выбери блок":"Нет блоков",""),...data.blocks.map(b=>new Option(b.name,b.handle)));
      box.disabled=false;
      const selected=active().block;
      showSelected(selected);
      if(selected&&select.value){blockNote(selected);return;}
      if(selected){note("Блок изменился. Выбери другой блок или верни готовый знак.");return;}
      note(data.blocks.length?"Базовая точка встанет на торец канала. Поворот отсчитывается от направления выхода.":"Добавь блок через «Узлы» и «Файл DWG» или выбери готовый знак.");
    }catch(e){if(t===ticket){select.replaceChildren(new Option("Недоступно",""));note(e.message);}}
  }
  select.onchange=()=>{apply.disabled=!select.value;};
  apply.onclick=async()=>{
    const entry=list?.blocks.find(b=>b.handle===select.value);
    if(!entry)return;
    const scale=measure("end-scale"),angle=measure("end-angle");
    if(!(scale>=.01&&scale<=100)){note("Масштаб блока от 0,01 до 100.");id("end-scale").focus();return;}
    const block={...entry,document:list.document,scale,angle};
    const t=++ticket;
    box.disabled=true;
    note("Проверяю блок…");
    try{
      const shape=await api("/api/ventilation/block-preview",{...block,angle:0,scale:1});
      if(t!==ticket)return;
      const path=shapePath([0,0],shape.lines,shape.arcs,shape.circles);
      pictures.set(key(block),{path,partial:shape.partial});
      assign(block);
    }catch(e){if(t===ticket)note(e.message);}
    finally{if(t===ticket)box.disabled=false;}
  };
  function mark(block){
    if(outlet.hidden){close();return;}
    if(!block){close();return;}
    outlet.value="drawing";
    if(!box.hidden&&list){++ticket;box.disabled=false;showSelected(block);}
    else void load();
    blockNote(block);
  }
  function draw(g,refs,local,elem){
    for(const ref of refs||[]){
      const [x,y]=local(ref.point);
      const picture=pictures.get(key(ref));
      if(!picture?.path)continue;
      g.append(elem("path",{transform:"translate("+x+" "+y+") rotate("+ref.angle+") scale("+ref.scale+")",
        d:picture.path,class:"vents","vector-effect":"non-scaling-stroke","data-outlet":ref.index}));
    }
  }
  return {draw,mark,close,load};
};
