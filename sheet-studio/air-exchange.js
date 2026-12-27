"use strict";

window.airExchange = function({id,api,status,utility,number,lock,apply}) {
  const box=document.createElement("fieldset");
  box.id="vent-balance";
  box.setAttribute("aria-label","Воздухообмен квартир");
  box.hidden=true;
  box.innerHTML=`
    <div class="bal-source">
      <label>Расчёт этажа<select id="bal-profile">
        <option value="custom">Свой этаж</option>
        <option value="pdf">Пример 1 · раздельные</option>
        <option value="dwg">Пример 2 · совмещённые</option>
      </select></label>
      <label>Этажей<input id="bal-floors" inputmode="numeric" maxlength="3"></label>
      <button id="bal-room" title="Открыть обмер помещения">Площадь ↗</button>
    </div>
    <div id="bal-totals" role="status">
      <div>Этаж, м³/ч<strong id="bal-floor"></strong></div>
      <div>Здание, м³/ч<strong id="bal-building"></strong></div>
      <div title="Решётки и минимальное число клапанов на один этаж">Реш. / клап. на этаж<strong id="bal-count"></strong></div>
    </div>
    <div class="bal-select">
      <label>Квартира<select id="bal-flat"></select></label>
      <button id="bal-add" title="Добавить пустую квартиру">+ Новая</button>
      <button id="bal-copy">Копия</button><button id="bal-remove">Убрать</button>
    </div>
    <div class="bal-source">
      <label>Жилая площадь, м²<input id="bal-area" inputmode="decimal" maxlength="14" placeholder="В чистоте"></label>
      <button id="bal-read" title="Заменить площадь квартиры площадью выделенной жилой комнаты">Из DWG</button>
      <button id="bal-plus" title="Прибавить площадь другой выделенной жилой комнаты">+ Комната</button>
    </div>
    <div class="bal-grid">
      <label>Комнат<input id="bal-rooms" inputmode="numeric" maxlength="2" aria-label="Жилых комнат" title="Количество жилых комнат"></label>
      <label>Плита<select id="bal-stove"><option value="gas">Газовая</option><option value="electric">Электро</option></select></label>
      <label title="Ванная, душевая или совмещённый санузел, по 50 м³/ч">Ванна / совм.<input id="bal-bath" inputmode="numeric" maxlength="2"></label>
      <label title="Отдельный туалет, 25 м³/ч">Отд. туалет<input id="bal-wc" inputmode="numeric" maxlength="2"></label>
    </div>
    <div class="bal-checks">
      <button id="bal-all">Плита для всех</button>
      <button id="bal-undo" disabled>Отменить правку</button>
    </div>
    <div id="bal-result" hidden>
      <p id="bal-formula"></p>
      <p id="bal-requirements"></p>
      <label class="vent-check" id="bal-boost-box"><input type="checkbox" id="bal-boost">Добавить разницу к вытяжке кухни</label>
      <div id="bal-pick">
        <label>Участок выбранной квартиры<select id="bal-duct"></select></label>
        <output id="bal-duct-note"></output>
        <div id="bal-grilles"></div>
      </div>
      <details id="bal-details">
        <summary>Ведомость квартир</summary>
        <div class="bal-scroll"><table><thead><tr><th>№</th><th>м²</th><th>3 × S</th><th>Выт.</th><th>Расч.</th><th>Клап.</th></tr></thead><tbody id="bal-list"></tbody></table></div>
      </details>
    </div>
    <details id="bal-restore">
      <summary>Резервная копия и восстановление</summary>
      <div class="bal-checks">
        <button type="button" id="bal-backup">Скачать JSON</button>
        <button type="button" id="bal-import">Открыть JSON</button>
      </div>
      <input id="bal-load-file" type="file" accept=".json" aria-label="Открыть JSON" hidden>
      <label id="bal-recent-row" hidden>Другие расчёты<select id="bal-recent"></select></label>
      <p id="bal-restore-note" role="status"></p>
      <button type="button" id="bal-replace" hidden>Заменить текущий расчёт</button>
    </details>
    <details>
      <summary>Условия расчёта воздухообмена</summary>
      <p>Одна кухня на квартиру. Для учебного случая менее 20 м² общей площади на человека используем 3 м³/ч на м² жилой площади. Из двух расходов берём больший. Клапаны по 75 м³/ч, минимум по одному в каждой жилой комнате. Места установки проверь на плане.</p>
      <p>В здании этажи одинаковые. Один стояк на квартиру каждого этажа. Приложения В и Г, таблица 4.1. Для спутника от 1 до 1,5 м/с, сборного канала от 2 до 2,5, шахты и решётки от 0,5 до 1. Потери давления не рассчитаны.</p>
      <p>Расчёты сохраняются на этом компьютере отдельно для каждого DWG. Для передачи ведомости используйте CSV.</p>
    </details>`;
  id("body").prepend(box);
  const el=k=>document.getElementById("bal-"+k);
  box.insertAdjacentHTML("beforebegin",`
    <div id="bal-draft" hidden>
      <div><strong id="bal-file" translate="no" dir="auto"></strong>
        <span id="bal-state" role="status" aria-live="polite"></span></div>
      <button id="bal-retry" type="button" hidden>Повторить</button>
      <button id="bal-manual" type="button" hidden>Без DWG</button>
      <button id="bal-open" type="button" title="Загрузить расчёт активного чертежа">Активный DWG</button>
    </div>
    <div id="bal-unsaved" hidden>
      <button type="button" id="bal-rescue">Скачать JSON</button>
      <button type="button" id="bal-drop">Закрыть без сохранения</button>
    </div>`);
  const footer=id("cancel").parentElement;
  footer.insertAdjacentHTML("beforeend",'<button id="bal-export" hidden>CSV</button><button class="vent-primary" id="bal-apply" hidden>В сечение</button>');
  const types="1А 2А 3А 2Б 1Б 3Б".split(" ");
  const fresh=()=>({area:"",rooms:"1",stove:"gas",bath:"1",wc:"1",sources:[],boost:false});
  function sample(areas,combined){
    return {floors:"16",index:0,rows:areas.map((a,i)=>({...fresh(),area:number(a),
      type:types[i],rooms:types[i][0],wc:combined?"0":"1"}))};
  }
  const defaults=()=>({
    custom:{floors:"1",index:0,rows:[fresh()]},
    pdf:sample([17.5,32,49.5,31,18,51],false),
    dwg:sample([18,30,46,34.5,17,48],true)
  });
  let sets=defaults();
  const fields=["area","stove","bath","wc","rooms"];
  const active=()=>sets[el("profile").value];
  const flat=()=>active().rows[active().index];
  let ticket=0,timer,result,open=false,pending=false;
  let history={custom:[],pdf:[],dwg:[]};
  let binding, loading=false, dirty=false, saving, conflict=false, discard=false, dropping=false, restore;
  const snapshot=()=>({profile:el("profile").value,sets});
  const draftState=(text,error=false)=>{
    el("state").textContent=text;
    el("state").classList.toggle("bal-error",error);
    el("retry").hidden=!error||conflict;
    el("manual").hidden=!error||Boolean(binding);
    el("unsaved").hidden=!open||!error||!dirty;
    el("open").textContent=discard?"Заменить мои правки":conflict?"Загрузить сохранённое":"Активный DWG";
  };
  const savedLabel=()=>binding.temporary?"Сохранено локально для нового чертежа":"Сохранено на этом компьютере";
  function flush(){
    if(saving)return saving;
    if(!binding||!dirty)return Promise.resolve(true);
    if(conflict)return Promise.resolve(false);
    saving=(async()=>{
      try{
        draftState("Сохраняем изменения…");
        while(dirty){
          dirty=false;
          const res=await api("/api/ventilation/balance-save",{
            binding:binding.binding,revision:binding.revision,
            data:snapshot()
          });
          if(!Number.isInteger(res.revision))throw Error("Есть несохранённые изменения");
          binding.revision=res.revision;
        }
        draftState(savedLabel());
        return true;
      }catch(e){
        dirty=true;
        conflict=e.code==="conflict";
        draftState(e.message,true);
        return false;
      }finally{saving=undefined;}
    })();
    return saving;
  }
  function changed(){
    dirty=true;
    discard=dropping=false;
    el("drop").textContent="Закрыть без сохранения";
    resetRestore();
    if(conflict)draftState("Расчёт изменён в другом окне. Сохраните CSV перед загрузкой.",true);
    else void flush();
  }
  async function connect(replace=false,manual=false){
    if(loading||pending)return;
    loading=true;
    sync(pending);
    try{
      if(!replace && !await flush())return;
      draftState("Загрузка…");
      const current=await api("/api/ventilation/balance-open",{previous:binding?.binding,manual});
      if(!current.binding)throw Error("Откройте расчёт заново.");
      if(!replace&&current.binding===binding?.binding&&current.revision===binding.revision){
        draftState(binding.revision?savedLabel():"Автосохранение включено");
        load(false);
        return;
      }
      if(replace && current.binding!==binding?.binding)throw Error("Чертёж сменился. Вернитесь к исходному DWG.");
      binding=current;
      discard=dirty=conflict=false;
      sets=current.data?.sets||defaults();
      el("profile").value=current.data?.profile||"custom";
      history={custom:[],pdf:[],dwg:[]};
      resetRestore();
      el("restore").open=false;
      el("recent-row").hidden=true;
      el("file").translate=Boolean(!current.drawing);
      el("file").textContent=current.drawing||"Черновик без DWG";
      el("file").title=current.drawing;
      el("duct").replaceChildren();
      el("details").open=false;
      load(false);
      draftState(current.revision?savedLabel():"Автосохранение включено");
    }catch(e){
      draftState(e.message,true);
    }finally{
      loading=false;
      sync(pending);
    }
  }
  el("open").onclick=()=>{
    if(conflict&&!discard){
      discard=true;
      draftState("Несохранённые правки будут потеряны. Нажмите ещё раз для загрузки.",true);
      return;
    }
    void connect(discard);
  };
  el("retry").onclick=()=>dirty?flush():connect();
  el("manual").onclick=()=>connect(false,true);
  el("drop").onclick=()=>{
    if(!dirty||saving||loading)return;
    if(!dropping){
      dropping=true;
      el("drop").textContent="Подтвердить выход без сохранения";
      return;
    }
    dirty=discard=conflict=dropping=false;
    binding=undefined;
    el("unsaved").hidden=true;
    id("close").click();
  };
  el("backup").onclick=el("rescue").onclick=()=>{
    const url=URL.createObjectURL(new Blob([JSON.stringify(snapshot())],{type:"application/json"}));
    const link=document.createElement("a");
    link.href=url;
    link.download="CadStudio-Air.json";
    link.click();
    setTimeout(()=>URL.revokeObjectURL(url),10000);
  };
  function resetRestore(){
    restore=undefined;
    el("restore-note").textContent="";
    el("replace").hidden=true;
    el("recent").selectedIndex=0;
  }
  function offer(data,current){
    if(!data||current!==binding||!open)return;
    restore=data;
    el("restore-note").textContent="Заменятся все три набора. Привязки к контурам не переносятся.";
    el("replace").hidden=false;
  }
  el("import").onclick=()=>el("load-file").click();
  el("load-file").onchange=async()=>{
    const file=el("load-file").files[0],current=binding;
    if(!file)return;
    resetRestore();
    el("load-file").value="";
    try{
      if(file.size>950000)throw Error();
      const data=JSON.parse(await file.text());
      const result=await api("/api/ventilation/balance-import",{data});
      offer(result.data,current);
    }catch{el("restore-note").textContent="Проверьте данные расчёта воздухообмена.";}
  };
  el("restore").ontoggle=async()=>{
    const current=binding;
    resetRestore();
    if(!el("restore").open||!current)return;
    try{
      const list=await api("/api/ventilation/balance-recent",{binding:current.binding});
      if(current!==binding)return;
      el("recent").replaceChildren(new Option("…", ""),...list.map(row=>{
        const opt=new Option((row.name||"DWG")+" · "+row.time,row.id);
        opt.translate=false;
        return opt;
      }));
      el("recent-row").hidden=!list.length;
    }catch(e){el("restore-note").textContent=e.message;}
  };
  el("recent").onchange=async()=>{
    const current=binding,source=el("recent").value;
    restore=undefined;
    el("restore-note").textContent="";
    el("replace").hidden=true;
    if(!source)return;
    try{
      const result=await api("/api/ventilation/balance-recent",{binding:current.binding,source});
      if(source===el("recent").value)offer(result.data,current);
    }catch(e){el("restore-note").textContent=e.message;}
  };
  el("replace").onclick=()=>{
    if(!restore||conflict||loading)return;
    sets=restore.sets;
    el("profile").value=restore.profile;
    history={custom:[],pdf:[],dwg:[]};
    el("restore").open=false;
    load();
  };
  window.addEventListener("pagehide",()=>void flush());
  window.addEventListener("beforeunload",event=>{
    if(dirty||saving){
      event.preventDefault();
      event.returnValue="";
    }
  });
  document.addEventListener("visibilitychange",()=>{if(document.hidden)void flush();});
  const stack=()=>history[el("profile").value];
  function save(){
    const items=stack();
    items.push(structuredClone(active()));
    if(items.length>30)items.shift();
  }
  function sync(busy){
    pending=busy;
    box.disabled=busy||loading||!binding;
    el("open").disabled=el("manual").disabled=el("retry").disabled=busy||loading;
    busy=busy||loading||!binding;
    el("undo").disabled=!stack().length;
    el("remove").disabled=active().rows.length===1;
    el("add").disabled=el("copy").disabled=active().rows.length>=100;
    el("apply").disabled=busy||!result?.ducts[el("duct").selectedIndex]?.size;
    el("export").disabled=busy||!result;
  }
  function load(persist=true){
    const a=active();
    el("flat").replaceChildren(...a.rows.map((r,i)=>new Option("№ "+(i+1)+(r.type?" · "+r.type:""),i)));
    el("flat").value=a.index;
    el("floors").value=a.floors;
    for(const k of fields)el(k).value=flat()[k];
    el("boost").checked=flat().boost;
    refresh(persist);
  }
  function choose(){
    const d=result?.ducts[el("duct").selectedIndex];
    el("duct-note").textContent=d?(d.warning||d.size+" мм · "+number(d.area,5)+" м² · "+number(d.speed,3)+" м/с"):"";
    sync(pending);
  }
  function render(data){
    result=data;
    const a=active(), r=data.rows[a.index];
    el("floor").textContent=number(data.total);
    el("building").textContent=number(data.building);
    el("count").textContent=data.grilles+" / "+data.valves;
    el("formula").textContent="Приток "+number(r.supply)+" · Вытяжка "+[r.kitchen,r.bath,r.wc,flat().boost?r.extra:0].filter(Boolean).map(v=>number(v)).join(" + ")+" = "+number(flat().boost?r.flow:r.minimum);
    el("requirements").textContent="Расчёт "+number(r.flow)+" м³/ч · Решёток "+r.grilles+" · Клапанов от "+r.valves;
    el("boost-box").hidden=!r.extra;
    el("pick").hidden=!data.ducts.length;
    const oldName=el("duct").value;
    el("duct").replaceChildren(...data.ducts.map(d=>new Option(d.name+" · "+number(d.flow)+" м³/ч",d.name)));
    if(data.ducts.some(d=>d.name===oldName))el("duct").value=oldName;
    choose();
    el("grilles").replaceChildren(...data.terminals.map(t=>{
      const row=document.createElement("div");
      row.textContent=t.name+(t.count>1?" × "+t.count:"")+" · "+(t.warning||t.size+" · "+number(t.speed,2)+" м/с");
      return row;
    }));
    el("list").replaceChildren(...data.rows.map((row,i)=>{
      const tr=document.createElement("tr");
      if(a.index===i)tr.className="bal-current";
      for(const field of [i+1,a.rows[i].area,number(row.supply),row.minimum,number(row.flow),row.valves]){
        tr.insertCell().textContent=field;
      }
      return tr;
    }));
    el("result").hidden=false;
    const message = r.extra ? (flat().boost?"К вытяжке кухни добавлено ":"Нужно распределить ещё ")+number(r.extra)+" м³/ч." :
      "Площадь берём в чистоте. Для обмера выдели жилую комнату в модели.";
    status(message);
  }
  function parse(k,v){
    const text=v.trim().replace(",",".");
    return (k==="area"?/^(?:\d+(?:\.\d*)?|\.\d+)$/:/^\d+$/).test(text)?Number(text):null;
  }
  function refresh(persist=true){
    if(persist)changed();
    const current=++ticket;
    clearTimeout(timer);
    result=null;
    el("result").hidden=true;
    for(const k of ["floor","building","count"])el(k).textContent="···";
    sync(pending);
    const a=active();
    if(!flat().area.trim()){
      status("Введи жилую площадь или выдели внутренний контур комнаты и нажми «Из DWG».");
      return;
    }
    const floors=parse("floors",a.floors);
    if(!floors||floors>100)return status("Укажи от 1 до 100 одинаковых этажей.",true);
    const rows=a.rows.map(r=>({area:parse("area",r.area),stove:r.stove,bath:parse("bath",r.bath),wc:parse("wc",r.wc),rooms:parse("rooms",r.rooms)}));
    for(const [i,r] of rows.entries()){
      const error=r.area<.000001||r.area>10000?"Проверь жилую площадь в м².":
        !r.rooms||r.rooms>30?"Укажи от 1 до 30 жилых комнат.":
        r.bath===null||r.bath>20?"Укажи число ванн и совмещённых санузлов от 0 до 20.":
        r.wc===null||r.wc>20?"Укажи число отдельных туалетов от 0 до 20.":"";
      if(error)return status("Квартира № "+(i+1)+". "+error,true);
    }
    status("Пересчёт…");
    timer=setTimeout(async()=>{
      try{
        const data=await api("/api/ventilation/balance",{rows,floors,selected:a.index,boost:flat().boost});
        if(current===ticket&&open)render(data);
      }catch(e){if(current===ticket&&open)status(e.message,true);}
    },100);
  }
  el("profile").onchange=()=>load();
  el("flat").onchange=()=>{active().index=Number(el("flat").value);load();};
  for(const k of [...fields,"floors","boost"]){
    el(k).oninput=()=>{
      save();
      if(k==="floors")active().floors=el(k).value;
      else if(k==="boost")flat().boost=el(k).checked;
      else{
        flat()[k]=el(k).value;
        if(k==="area")flat().sources=[];
        if(k!=="rooms")el("boost").checked=flat().boost=false;
      }
      refresh();
    };
  }
  el("undo").onclick=()=>{if(stack().length){sets[el("profile").value]=stack().pop();load();}};
  el("all").onclick=()=>{save();for(const r of active().rows){
    if(r.stove!==flat().stove){r.stove=flat().stove;r.boost=false;}
  }refresh();};
  for(const k of ["copy","add","remove"]){
    el(k).onclick=()=>{
      const a=active();
      save();
      if(k==="remove"){a.rows.splice(a.index,1);a.index=Math.min(a.index,a.rows.length-1);}
      else{a.rows.push(k==="copy"?{...flat(),sources:[]} : fresh());a.index=a.rows.length-1;}
      load();
    };
  }
  async function read(add){
    if(pending)return;
    const row=flat(), old=add&&row.area.trim()?parse("area",row.area):0;
    if(old===null)return status("Проверь текущее значение площади.",true);
    ++ticket;clearTimeout(timer);
    lock(true);
    try{
      const data=await api("/api/ventilation/living-area",{document:binding.document,binding:binding.binding});
      if(!open||row!==flat())return;
      if(data.document!==binding.document||!(data.area>0))throw Error("Проверь контур комнаты.");
      const handles=data.source;
      if(!handles)throw Error("Проверь контур комнаты.");
      for(const item of active().rows){
        if(!add&&item===row)continue;
        if(item.sources.includes(handles))throw Error("Эта комната уже учтена.");
      }
      if(add&&row.sources.length>=30)throw Error("В квартире уже учтено 30 комнат.");
      save();
      row.area=number(old+data.area,6);
      row.boost=false;
      row.sources=[...(add?row.sources:[]),handles];
      row.rooms=String(Math.max(parse("rooms",row.rooms)||1,row.sources.length));
      load();
    }catch(e){status(e.message,true);}
    finally{lock(false);}
  }
  el("read").onclick=()=>read(false);
  el("plus").onclick=()=>read(true);
  el("room").onclick=()=>utility("room");
  el("duct").onchange=choose;
  el("apply").onclick=()=>{const d=result?.ducts[el("duct").selectedIndex];if(d?.size)apply(d);};
  el("export").onclick=()=>{
    if(!result)return;
    const lines=[["Квартира","Тип","Жилая площадь, м²","Плита","Ванн и совм.","Отд. туалетов","Приток 3S","Кухня мин.","Ванная и совм.","Уборная","Вытяжка мин.","Расчёт, м³/ч","Решётки","Мин. клапанов","Добор, м³/ч","Распределение добора","Жилых комнат"]];
    result.rows.forEach((r,i)=>{
      const item=active().rows[i];
      lines.push([i+1,item.type||"",parse("area",item.area),item.stove==="gas"?"Газ":"Электро",r.bath/50,r.wc/25,
        r.supply,r.kitchen,r.bath,r.wc,r.minimum,r.flow,r.grilles,r.valves,r.extra,
        r.extra?(item.boost?"Кухня":"Не распределён"):"",parse("rooms",item.rooms)]);
    });
    lines.push(["Этаж, м³/ч",result.total],["Этажей",active().floors],["Здание, м³/ч",result.building]);
    const csv=lines.map(r=>r.map(v=>typeof v==="number"?number(v,8):v).join(";")).join("\r\n");
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob(["\ufeff"+csv],{type:"text/csv;charset=utf-8"}));
    link.download="Воздухообмен квартир.csv";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000);
  };
  return {sync,flush,show(value){
    open=value;
    el("unsaved").hidden=!value||!dirty;
    box.hidden=el("draft").hidden=el("export").hidden=el("apply").hidden=!value;
    ++ticket;clearTimeout(timer);
    if(value)void connect();
    else void flush();
  }};
};

