"use strict";

// Shared review dialog. A preview is an expiring ticket, never a set of client-side write instructions.
window.modelTools=(()=>{
  let serial=0;
  const tr=value=>window.studioLanguage?.translate(value)||value;
  const actionName=value=>{
    // The part after the separator can be a user-defined room or system.
    const split=value.indexOf(" · ");
    return split<0?tr(value):tr(value.slice(0,split))+value.slice(split);
  };
  const call=(action,body={})=>api("/api/model/"+action,body);
  const number=(value,places=2)=>value==null?"·":Number(value).toLocaleString(document.documentElement.lang||"ru",{maximumFractionDigits:places});
  const when=stamp=>new Date(stamp.replace(" ","T")+"Z").toLocaleString(document.documentElement.lang||"ru",
    {day:"2-digit",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit",second:"2-digit"});
  function el(tag,text,css){
    const node=document.createElement(tag);
    if(css)node.className=css;
    if(text!=null)node.textContent=String(text);
    return node;
  }
  function literal(tag,text,css){
    const node=el(tag,text,css);
    node.setAttribute("translate","no");
    return node;
  }
  function button(label,fn,css="secondary"){
    const node=el("button",label,css);
    node.type="button";
    if(fn)node.addEventListener("click",fn);
    return node;
  }
  function input(value="",decimal=false){
    const field=el("input");
    field.autocomplete="off";field.value=value;
    if(decimal){field.inputMode="decimal";field.dir="ltr";}
    return field;
  }
  function select(rows,value){
    const field=el("select");
    for(const [key,name,personal] of rows){
      const option=(personal?literal:el)("option",name);
      option.value=key;
      field.append(option);
    }
    if(value!=null)field.value=String(value);
    return field;
  }
  function field(name,widget){
    const row=el("label",null,"md-field");
    row.append(el("span",name),widget);
    return row;
  }
  function row(...children){
    const box=el("div",null,"md-row");
    box.append(...children);
    return box;
  }
  function note(text,alert=false){return el("p",text,alert?"md-warning":"md-note");}
  function roles(value){
    return select([["supply","Приток"],["exhaust","Вытяжка"],["unknown","Не задано"]],value);
  }
  const opened=()=>!!document.querySelector(".md-dialog[open]");
  function popup(title,body,ok,submit,options={}){
    const dlg=el("dialog",null,"md-dialog");
    const id="md-question-"+(++serial);
    const heading=el("h2",title);
    heading.id=id;
    dlg.setAttribute("aria-labelledby",id);
    const form=el("form"),content=el("div",null,"md-body");
    content.append(...body);
    const footer=el("div",null,"md-actions");
    const error=el("p",null,"md-error");
    error.setAttribute("role","alert");
    const cancel=button(options.cancel||"Отмена",()=>dlg.close());
    const apply=button(ok,null,options.danger?"md-danger":"primary");
    apply.type="submit";
    cancel.dataset.dismiss="";apply.dataset.confirm="";
    if(options.name)dlg.id=options.name;
    footer.append(cancel,apply);
    form.append(heading,content,error,footer);
    dlg.append(form);
    document.body.append(dlg);
    let resolve,value=null,pending=false;
    const finished=new Promise(done=>{resolve=done;});
    dlg.addEventListener("cancel",e=>{if(pending)e.preventDefault();});
    dlg.addEventListener("close",()=>{dlg.remove();resolve(value);},{once:true});
    form.onsubmit=async event=>{
      event.preventDefault();
      if(pending)return;
      pending=true;
      error.textContent="";
      content.inert=cancel.disabled=apply.disabled=true;
      dlg.setAttribute("aria-busy","true");
      try{
        const answer=await submit();
        if(answer===null)return;
        value=answer??true;
        dlg.close();
      }catch(e){error.textContent=e.message||tr("Проверьте параметры модели.");}
      finally{
        pending=false;
        content.inert=cancel.disabled=apply.disabled=false;
        dlg.setAttribute("aria-busy","false");
        if(dlg.open)apply.focus({preventScroll:true});
      }
    };
    dlg.showModal();
    if(options.danger)cancel.focus();
    else (options.focus||content.querySelector("input:not(:disabled),select:not(:disabled)")||apply).focus();
    return finished;
  }
  const stats=[["systems","Системы"],["length","Трассы, м",3],["area","Площадь, м²"],["watts","Нагрузка, Вт"],
    ["sections","Секции"],["materials","Позиции"],["assignments","Ручные связи"],["conflicts","Коллизии"],["remarks","Замечания"]];
  function summary(plan){
    const table=el("table",null,"md-compare");
    const head=table.createTHead().insertRow();
    for(const title of ["Показатель","Было","Стало"])head.append(el("th",title));
    const body=table.createTBody();
    for(const [k,title,d] of stats){
      const line=body.insertRow();
      const old=plan.before?.[k],now=plan.after[k];
      const changed=old!=null&&old!==now;
      const warning=changed&&(k==="assignments"?old>now:(k==="conflicts"||k==="remarks")&&old<now);
      line.append(el("th",title),el("td",number(old,d)),el("td",number(now,d),warning?"md-risk":changed?"md-change":""));
    }
    const parts=[literal("strong",plan.title+" · "+(plan.drawing||tr("Локальная копия"))+" · #"+plan.id.slice(0,6)),
      literal("p",actionName(plan.action),"md-note")];
    if(plan.labels.length)parts.push(literal("p",plan.labels.join("  /  "),"md-systems"));
    if(plan.changes.length){
      parts.push(note(plan.operation==="sync"?"Изменятся только расходы. Автоматические сечения будут пересчитаны.":
        "Проверьте изменения расходов по точкам.",true));
      const list=el("ul",null,"md-diff");
      for(const item of plan.changes){
        list.append(literal("li",item.id+" · "+item.name+"   "+number(item.before,6)+" → "+number(item.after,6)+" "+tr(item.unit)));
      }
      parts.push(list);
    }
    parts.push(table);
    if(plan.before&&plan.before.assignments>plan.after.assignments)
      parts.push(note("Часть ручных связей будет снята. Проверьте назначения после сохранения.",true));
    return parts;
  }
  async function review(raw){
    const plan=await call("preview",raw);
    return popup("Проверка изменений",summary(plan),raw.operation==="remove"?"Исключить":"Сохранить",
      ()=>call("commit",{ticket:plan.ticket,confirm:true}),{danger:raw.operation==="remove",name:"md-preview"});
  }
  async function offer(calc,preferred=null){
    const info=await call("targets",calc);
    const list=select([["","Новая модель"],...info.rows.map(r=>[r.id,r.title+" · v"+r.rev+
      " · #"+r.id.slice(0,6)+" · "+when(r.updated),true])],
      info.rows.some(r=>r.id===preferred)?preferred:info.rows.length===1?info.rows[0].id:"");
    const title=input(info.drawing?.replace(/\.dwg$/i,"")||"");
    title.maxLength=80;
    const create=field("Название модели",title);
    const slot=el("div",null,"md-stack");
    const label=input(info.label);label.maxLength=54;
    const role=roles(info.role);
    const material=input(info.material);material.maxLength=60;
    const cover=input(0,true);
    const props=el("div",null,"md-stack");
    props.append(field("Название системы",label));
    if(info.medium==="air")props.append(field("Направление воздуха",role));
    const extra=row(field("Материал",material));
    if(info.medium!=="heat")extra.append(field("Добавка к радиусу, мм",cover));
    props.append(extra);
    const explanation=note("В добавке укажите толщину стенки и изоляции для проверки зазоров.");
    if(info.medium!=="heat")props.append(explanation);
    const target=()=>info.rows.find(r=>r.id===list.value);
    let replacement;
    function populate(){
      const item=target();
      create.hidden=!!item;
      title.required=!item;
      slot.replaceChildren();
      const match=item?.match;
      const options=match?[]:[["","Добавить отдельно"]];
      for(const old of item?.items||[]){
        if(info.bound&&old.id!==match)continue;
        options.push([old.id,tr("Обновить")+" "+old.id+" · "+old.label,true]);
      }
      replacement=select(options,match||"");
      if(item&&options.length>1||match)slot.append(field("Действие",replacement));
      const warning=note("Будет обновлён снимок расчёта. Ручные параметры модели сохранятся.",true);
      slot.append(warning,props);
      const change=()=>{
        props.hidden=!!replacement.value;
        warning.hidden=!replacement.value;
        label.required=!replacement.value;
      };
      replacement.onchange=change;
      change();
    }
    list.onchange=populate;
    populate();
    const parts=[note(info.bound?"Доступны модели того же чертежа.":"Локальные расчёты объединяются без привязки к DWG."),
      literal("strong",info.label+(info.drawing?" · "+info.drawing:"")),field("Модель",list),create,slot];
    return popup("Добавить в модель",parts,"Проверить",()=>{
      const item=target();
      const raw={operation:"add",calculation:calc,replace:replacement.value};
      if(item){raw.id=item.id;raw.rev=item.rev;}else raw.title=title.value;
      if(!raw.replace){
        raw.props={label:label.value,material:material.value,cover:cover.value};
        if(info.medium==="air")raw.props.role=role.value;
      }
      return review(raw);
    },{name:"md-add",focus:info.rows.length?list:title});
  }
  async function drafts(medium){
    const callDrafts=query=>api("/api/network/recent",{...query,medium});
    const {rows}=await callDrafts({});
    if(!rows.length)throw Error(tr("В этом разделе пока нет черновиков."));
    const choices=select(rows.map(r=>[r.id,r.name+" · "+when(r.updated),true]));
    return popup("Черновики",[note("Последние 15 успешных пересчётов из разных окон. Откроется независимая копия без связи с DWG."),
      field("Сохранённый расчёт",choices)],"Открыть копию",()=>callDrafts({id:Number(choices.value)}),{name:"md-drafts"});
  }
  let add,draft,pending=false,locked=true,blocked=true;
  function sync(stale,busy){
    locked=!!stale;blocked=!!busy;
    if(add)add.disabled=pending||locked;
    if(draft)draft.disabled=pending||blocked;
  }
  function mount(medium,open,payload,status){
    const tools=document.querySelector("#network-root .net-head .net-tools");
    let lastId;
    async function run(action){
      if(pending||blocked||action==="add"&&locked)return;
      pending=true;sync(locked,blocked);
      let restored;
      try{
        if(action==="draft")restored=await drafts(medium);
        else if(action==="show")await api("/api/window/utility",{tool:"model",last:lastId});
        else{
          const answer=await offer(structuredClone(payload()),lastId);
          if(answer){
            lastId=answer.id;
            show.hidden=false;
            status(tr("Модель сохранена.")+" "+answer.view.title+" · v"+answer.rev);
          }
        }
      }catch(e){status(e.message,true);}
      finally{pending=false;sync(locked,blocked);}
      if(restored)await open({origin:"manual",model:restored.model});
    }
    add=button("В модель",()=>run("add"));
    add.id="net-model-add";
    draft=button("Черновики",()=>run("draft"));
    draft.id="net-drafts";
    const show=button("Открыть модель",()=>run("show"),"primary");
    show.id="net-model-show";show.hidden=true;
    tools.append(add,draft,show);
    const previous=window.networkCanClose;
    window.networkCanClose=async()=>!pending&&!opened()&&await previous();
    sync(true,true);
  }
  return {el,literal,tr,actionName,number,when,call,button,input,field,row,select,note,roles,popup,review,mount,sync,opened,offer};
})();
