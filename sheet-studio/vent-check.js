"use strict";

window.openVentCheck=async function(){
  const root=document.getElementById("route-review");
  const el=k=>document.getElementById("review-"+k);
  const apiCheck=(suffix,body)=>api("/api/ventilation/check"+suffix,body);
  const fmt=(n,d=2)=>n.toLocaleString("ru-RU",{maximumFractionDigits:d,useGrouping:false});
  const mm=n=>n>0&&n<.01?"< 0,01 мм":fmt(n)+" мм";
  const kinds={
    gap:["Зазоры","Зазор","Проверь, должен ли торец примыкать к соседней оси."],
    overlap:["Наложения","Наложение","Проверь, не проложен ли этот участок дважды."],
    height:["Высоты","Перепад Z","Торцы рядом на плане. Проверь, нужен ли переход по высоте."],
    wall:["Стены","Пересечение стены","Проверь высоту и проход. На плане показана проекция."],
    open:["Торцы","Свободный торец","Это может быть штатное окончание. Проверь назначение торца."]
  };
  root.innerHTML=`
    <header>
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
        <path d="M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6M6 12l4 4 8-8"/></svg>
      <h1>Проверка трасс</h1><span id="review-document"></span>
      <button id="review-close" aria-label="Закрыть проверку">×</button>
    </header>
    <div id="review-body">
      <button id="review-settings" hidden aria-controls="review-controls" aria-expanded="false"></button>
      <fieldset id="review-controls" aria-label="Параметры проверки">
        <div id="review-scopes" role="group" aria-label="Что проверить">
          <button data-scope="network" aria-pressed="true">Готовая вентиляция</button>
          <button data-scope="selection" aria-pressed="false">Выделенные оси</button>
        </div>
        <p id="review-help"></p>
        <div id="review-fields">
          <label>Зазор до, мм<input id="review-limit" inputmode="decimal" maxlength="6" autocomplete="off" value="20" aria-describedby="review-status"></label>
          <label>Стены на слое<select id="review-walls"><option value="">Не проверять стены</option></select></label>
          <button id="review-reload" title="Обновить список слоёв" aria-label="Обновить список слоёв">
            <svg width="17" height="17" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M17 3v6h-6M16.5 8A7 7 0 1 0 17 12"/></svg>
          </button>
        </div>
        <label id="review-ends-label"><input id="review-ends" type="checkbox">Показать свободные торцы</label>
      </fieldset>
      <section id="review-start" aria-label="Как работает проверка">
        <h2>Что найдёт проверка</h2>
        <div class="rv-guide">
          <svg width="82" height="32" viewBox="0 0 82 32" aria-hidden="true"><path d="M4 16h26m22 0h26"/><path class="rv-flag" d="M30 7v18m22 0V7M30 16h22" stroke-dasharray="3 2"/></svg>
          <div><b>Зазоры в стыках</b><p>Укажи максимальное расстояние между торцом и соседней осью.</p></div>
        </div>
        <div class="rv-guide">
          <svg width="82" height="32" viewBox="0 0 82 32" aria-hidden="true"><path d="M4 10h49M29 22h49"/><path class="rv-flag" d="M29 10h24v12H29z"/></svg>
          <div><b>Наложения и дубли</b><p>Проверяются совпадающие участки осей на одном слое.</p></div>
        </div>
        <div class="rv-guide">
          <svg width="82" height="32" viewBox="0 0 82 32" aria-hidden="true"><path d="M4 23h34M44 9h34"/><path class="rv-flag" d="M41 8v16m-4-12 4-4 4 4m-8 8 4 4 4-4"/></svg>
          <div><b>Перепады высоты</b><p>Торцы почти совпадают в плане, но у них разные отметки Z.</p></div>
        </div>
        <div class="rv-guide">
          <svg width="82" height="32" viewBox="0 0 82 32" aria-hidden="true"><path d="M4 16h74"/><path class="rv-wall" d="M36 2v28M46 2v28"/><circle class="rv-flag" cx="41" cy="16" r="10"/></svg>
          <div><b>Пересечения со стенами</b><p>Выбери слой стен, чтобы проверить проходы на плане.</p></div>
        </div>
      </section>
      <section id="review-results" hidden aria-label="Результаты проверки">
        <div class="rv-heading"><h2 id="review-count"></h2><span id="review-stats"></span></div>
        <p id="review-warn" hidden></p>
        <div id="review-details">
          <div id="review-map">
            <svg id="review-svg" viewBox="0 0 480 156" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Оси и место замечания на плане"></svg>
            <button id="review-fit" aria-pressed="false">Вся сеть</button>
          </div>
          <div id="review-place"><span id="review-point"></span><span id="review-id"></span></div>
          <div id="review-filters" role="group" aria-label="Виды замечаний"></div>
          <div id="review-list" role="group" aria-label="Список замечаний"></div>
          <p id="review-hint"></p>
        </div>
        <p id="review-empty" hidden></p>
      </section>
    </div>
    <div id="review-status" role="status" aria-live="polite"></div>
    <footer>
      <button id="review-cancel" title="Снять текущую команду AutoCAD">Снять команду</button>
      <button id="review-prev" hidden>Вид назад</button>
      <button id="review-show" hidden>На плане</button>
      <button id="review-run">Проверить</button>
    </footer>`;
  window.studioNano?.mount(el("controls"));
  let scope="network",current="",result=null,rows=[],kind="",selected=null,busy=false,fit=false,previous=null;
  function status(text,error=false){
    el("status").classList.toggle("rv-error",error);
    el("status").textContent=text;
  }
  window.checkStatus=status;
  function sync(){
    el("controls").disabled=busy;
    el("details").inert=busy;
    for(const k of ["run","show","prev","cancel","close","settings"])el(k).disabled=busy;
    el("show").hidden=!selected;
    el("prev").hidden=!previous;
    el("run").textContent=result?"Проверить снова":"Проверить";
    el("results").hidden=!result;
    el("start").hidden=!!result;
    root.setAttribute("aria-busy",String(busy));
  }
  function invalidate(){
    selected=null;result=null;rows=[];kind="";fit=false;
    el("limit").removeAttribute("aria-invalid");
    el("settings").hidden=true;el("controls").hidden=false;
    el("help").textContent=scope==="selection"?
      "Выдели в модели оси труб или воздуховодов. Для подачи и обратки используй разные слои.":
      "Оси притока и вытяжки CadStudio во всей модели. Выделять объекты не нужно.";
    for(const b of el("scopes").children)b.setAttribute("aria-pressed",b.dataset.scope===scope);
    status("Проверка не меняет геометрию чертежа.");
    sync();
  }
  function documentLabel(d){
    el("document").textContent=String(d.drawing||"").split(/[\\/]/).pop();
    el("document").title=el("document").textContent;
  }
  async function operation(message,action){
    if(busy)return;
    busy=true;sync();status(message);
    try{await action();}
    catch(e){status(e.message,true);}
    finally{busy=false;sync();}
  }
  async function reload(){
    invalidate();
    await operation("Читаю слои из модели…",async()=>{
      const d=await api("/api/cad");
      documentLabel(d);
      const old=current===d.document?el("walls").value:"";
      const {layers,document:key}=await apiCheck("-layers",{document:d.document});
      if(key!==d.document)throw Error("Чертёж сменился. Обнови слои.");
      current=key;
      el("walls").replaceChildren(new Option("Не проверять стены",""),...layers.map(n=>new Option(n,n)));
      el("walls").value=layers.includes(old)?old:"";
      status("Проверка не меняет геометрию чертежа.");
    });
  }
  function map(){
    if(!selected)return;
    const svg=el("svg"),issue=selected.item;
    const [x,y]=issue.point,all=[...result.paths,...result.walls];
    let left=x,right=x,top=y,bottom=y;
    if(fit)for(const row of all)for(const [a,b] of row.points){
      left=Math.min(left,a);right=Math.max(right,a);top=Math.max(top,b);bottom=Math.min(bottom,b);
    }
    const cx=(left+right)/2,cy=(top+bottom)/2;
    const gap=issue.kind==="gap";
    const scale=gap?Math.max(.001,issue.distance/62):Math.max(2,issue.kind==="height"?2:issue.distance/178);
    const units=fit?Math.max((right-left)/406,(top-bottom)/120,.01):
      scale;
    const offset=(!fit&&gap&&issue.other)?[(issue.other[0]-x)/2,(issue.other[1]-y)/2]:[0,0];
    const xy=([u,v])=>[240+((u-cx)-offset[0])/units,78-((v-cy)-offset[1])/units];
    const make=(tag,attrs)=>{
      const node=document.createElementNS(svg.namespaceURI,tag);
      for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);
      svg.append(node);
      return node;
    };
    svg.replaceChildren();
    const plot=(objects,base)=>{
      const paths=["",""];
      for(const obj of objects){
        const i=Number(issue.handles.includes(obj.handle));
        paths[i]+=obj.points.map((pt,j)=>(j?"L":"M")+xy(pt).map(v=>v.toFixed(2)).join(" ")).join("");
      }
      for(const [i,d] of paths.entries())if(d)make("path",{d,class:base+(i?" rv-active":"")});
    };
    plot(result.walls,"rv-wall");
    plot(result.paths,"rv-axis");
    if(fit){
      for(const row of rows){
        if(row===selected||kind&&kind!==row.item.kind)continue;
        const [u,v]=xy(row.item.point);
        const point=make("circle",{cx:u,cy:v,r:4.5,class:"rv-pin"});
        const title=document.createElementNS(svg.namespaceURI,"title");
        title.textContent="№ "+(row.index+1)+" · "+kinds[row.item.kind][1];
        point.append(title);
        point.onclick=()=>{
          choose(row);
          el("list").querySelector('[aria-pressed="true"]').scrollIntoView({block:"nearest"});
        };
      }
    }
    let [a,b]=xy(issue.point);
    if(issue.kind==="gap"&&issue.other){
      const [u,v]=xy(issue.other);
      make("path",{d:"M"+a+" "+b+"L"+u+" "+v,class:"rv-gap"});
      for(const [cx,cy] of [[a,b],[u,v]])make("circle",{cx,cy,r:3.3,class:"rv-dot"});
      if(!fit){
        for(const [cx,cy] of [[a,b],[u,v]])make("circle",{cx,cy,r:8,class:"rv-ring"});
      }
      a=(a+u)/2;b=(b+v)/2;
    }else make("circle",{cx:a,cy:b,r:3.5,class:"rv-dot"});
    if(fit||!gap)make("circle",{cx:a,cy:b,r:fit?10:13,class:"rv-ring"});
    if(!fit){
      const label=kinds[issue.kind][1]+(issue.distance?"   "+mm(issue.distance):"");
      make("text",{x:10,y:20,class:"rv-caption"}).textContent=label;
    }
    el("fit").textContent=fit?"К стыку":"Вся сеть";
    el("fit").setAttribute("aria-pressed",fit);
    svg.setAttribute("aria-label",kinds[issue.kind][1]+" на слое "+issue.system);
  }
  function choose(row){
    selected=row;
    const it=row.item;
    for(const button of el("list").children)button.setAttribute("aria-pressed",button.dataset.index===String(row.index));
    el("point").textContent=it.point.map((a,i)=>"XYZ"[i]+" "+fmt(a)).join("     ");
    el("id").textContent="№ "+(row.index+1);
    el("hint").textContent=kinds[it.kind][2];
    el("show").title="Приблизить место замечания в AutoCAD";
    map();
  }
  function list(){
    const items=rows.filter(r=>!kind||r.item.kind===kind);
    const fragment=document.createDocumentFragment();
    for(const row of items){
      const item=row.item,button=document.createElement("button");
      button.innerHTML='<span class="rv-number"></span><b></b><small></small><strong></strong>';
      button.dataset.index=row.index;
      button.dataset.kind=item.kind;
      button.firstElementChild.textContent=row.index+1;
      button.querySelector("b").textContent=kinds[item.kind][1];
      button.querySelector("small").textContent=item.system;
      button.querySelector("small").title=item.system;
      button.lastElementChild.textContent=item.distance?mm(item.distance):"";
      button.onclick=()=>{choose(row);status("Нажми «На плане», чтобы приблизить место в AutoCAD.");};
      fragment.append(button);
    }
    el("list").replaceChildren(fragment);el("list").scrollTop=0;
    for(const b of el("filters").children)b.setAttribute("aria-pressed",kind===b.dataset.kind);
    choose(items[0]);
  }
  function show(){
    const issues=result.issues;
    rows=issues.map((item,index)=>({item,index}));
    el("count").textContent=issues.length?"Замечания · "+issues.length:"Замечаний нет";
    el("stats").textContent="Звеньев "+result.segments+" · Стеновых линий "+result.walls.length;
    el("warn").hidden=!result.warnings.length;
    el("warn").textContent=result.warnings.join(" ");
    el("details").hidden=!rows.length;
    el("empty").hidden=!!rows.length;
    if(!rows.length){
      el("empty").textContent="По выбранным условиям на этих осях замечаний нет."+
        (result.walls.length?"":" Проверка стен не выполнялась.");
      return;
    }
    el("filters").replaceChildren();
    for(const k of ["",...Object.keys(kinds)]){
      const count=k?rows.filter(r=>r.item.kind===k).length:rows.length;
      if(!count)continue;
      const button=document.createElement("button");
      button.dataset.kind=k;button.textContent=(k?kinds[k][0]:"Все")+" "+count;
      button.onclick=()=>{kind=k;list();};
      el("filters").append(button);
    }
    list();
  }
  async function run(){
    if(busy)return;
    invalidate();
    const value=el("limit").value.trim();
    const tolerance=/^\d+(?:[,.]\d+)?$/.test(value)?Number(value.replace(",",".")):NaN;
    if(!(tolerance>=1&&tolerance<=100)){
      el("limit").setAttribute("aria-invalid","true");el("limit").focus();
      status("Укажи размер зазора от 1 до 100 мм.",true);return;
    }
    await operation("Читаю геометрию в AutoCAD…",async()=>{
      const d=await api("/api/cad");
      const wallLayer=el("walls").value;
      if(current&&d.document!==current&&wallLayer)throw Error("Чертёж сменился. Обнови список слоёв и выбери стены ещё раз.");
      documentLabel(d);
      const report=await apiCheck("",{document:d.document,scope,wallLayer,tolerance,openEnds:el("ends").checked});
      if(report.document!==d.document)throw Error("Чертёж сменился. Повтори проверку.");
      result=report;
      show();
      status(rows.length?"Выбери замечание. Кнопка «На плане» приблизит его в AutoCAD.":"Проверка завершена. После правок запусти её снова.");
    });
    if(result){
      el("settings").textContent="Параметры · "+(scope==="network"?"Вентиляция":"Выделение")+" · до "+mm(tolerance);
      fitControls();
      el("body").scrollTop=el("list").scrollTop=0;
    }
  }
  function fitControls(){
    if(!result)return;
    const controls=el("controls"),settings=el("settings"),body=el("body");
    // Measure the full layout, not the previously collapsed one. Never hide a field being edited.
    const editing=controls.contains(document.activeElement);
    controls.hidden=false;
    settings.hidden=true;
    const compact=body.scrollHeight>body.clientHeight+3;
    settings.hidden=!compact;
    controls.hidden=compact&&!editing;
    settings.setAttribute("aria-expanded",!controls.hidden);
  }
  let pendingFit;
  window.addEventListener("resize",()=>{
    if(!result||busy)return;
    cancelAnimationFrame(pendingFit);
    pendingFit=requestAnimationFrame(fitControls);
  });
  function locate(back){
    const target=back?previous:result;
    if(!target||(!back&&!selected))return;
    operation("Меняю масштаб вида…",async()=>{
      const {document,report}=target;
      const res=await apiCheck("-locate",back?{document,report,previous:true}:{document,report,index:selected.index});
      previous=res.canReturn?{document,report}:null;
      status(back?"Вернулся к предыдущему виду.":"Место замечания в центре вида. После правок проверь трассу заново.");
    });
  }
  for(const button of el("scopes").children)button.onclick=()=>{
    if(scope===button.dataset.scope)return;
    scope=button.dataset.scope;invalidate();
  };
  for(const id of ["ends","limit","walls"])el(id).oninput=invalidate;
  el("settings").onclick=()=>{
    const controls=el("controls");
    controls.hidden=!controls.hidden;
    el("settings").setAttribute("aria-expanded",!controls.hidden);
    el("body").scrollTop=0;
  };
  el("limit").onkeydown=e=>{if(e.key==="Enter")run();};
  el("fit").onclick=()=>{fit=!fit;map();};
  el("show").onclick=()=>locate(false);
  el("prev").onclick=()=>locate(true);
  el("reload").onclick=reload;
  el("run").onclick=run;
  el("close").onclick=()=>{if(!busy)window.closeUtility();};
  el("cancel").onclick=()=>operation("Снимаю команду…",()=>cancelCadCommand());
  document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!busy&&e.target.tagName!=="SELECT")window.closeUtility();});
  await reload();
};
