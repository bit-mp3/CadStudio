"use strict";

// An orthographic preview in model millimetres. All engineering results come from the server.
window.modelScene=function modelScene(svg,onChoose){
  const ns="http://www.w3.org/2000/svg";
  const {tr,number}=window.modelTools;
  let plan=false,turn=0,scene=null,hidden=new Set(),focus=null;
  let zoom=1,center=[0,0],extent=[1,1],bounds=null,drag=null;
  const colors={air:"#61d7ce",water:"#76b2ff",drain:"#ffc36b",heat:"#ff9381"};
  function shape(tag,attrs={},text){
    const node=document.createElementNS(ns,tag);
    for(const [key,value] of Object.entries(attrs))node.setAttribute(key,value);
    if(text!=null){node.setAttribute("translate","no");node.textContent=text;}
    return node;
  }
  function project([x,y,z=0]){
    const a=turn*Math.PI/2+(plan?0:Math.PI/6);
    const u=x*Math.cos(a)-y*Math.sin(a),v=x*Math.sin(a)+y*Math.cos(a);
    return plan?[u,-v,z]:[u,-v*.5-z*.8660254,-v*.8660254+z*.5];
  }
  function points(coords){return coords.map(p=>project(p).slice(0,2).join(",")).join(" ");}
  const average=pts=>pts[0].map((v,i)=>pts.reduce((s,p)=>s+p[i],0)/pts.length);
  const mid=(a,b)=>a.map((v,i)=>(v+b[i])/2);
  function frame(){
    const width=Math.max(svg.clientWidth,1),height=Math.max(svg.clientHeight,1);
    const unit=Math.max(extent[0]/width,extent[1]/height)/zoom;
    return {width:width*unit,height:height*unit,unit};
  }
  function camera(){
    const {width,height}=frame();
    svg.setAttribute("viewBox",[center[0]-width/2,center[1]-height/2,width,height].join(" "));
    svg.dataset.zoom=String(Math.round(100*zoom));
  }
  function fit(){
    zoom=1;
    if(bounds)center=[(bounds[0]+bounds[2])*.5,(bounds[1]+bounds[3])*.5];
    camera();
  }
  function scale(ratio){
    zoom=Math.min(25,Math.max(.5,zoom*ratio));camera();
  }
  function aim(item){
    if(!item||!bounds){fit();return;}
    const target=project(item.point);
    zoom=item.type==="conflict"?3.2:item.type==="room"?1.35:2;
    center=target.slice(0,2);
    camera();
  }
  function marker(p,r,fill,stroke,width=1){
    return shape("circle",{cx:p[0],cy:p[1],r,fill,stroke,"stroke-width":width,"vector-effect":"non-scaling-stroke"});
  }
  function path(a,b,stroke,width,attrs={}){
    return shape("line",{x1:a[0],y1:a[1],x2:b[0],y2:b[1],stroke,"stroke-width":width,...attrs});
  }
  function label(x,y,size,text,fill="#f3f8ff"){
    return shape("text",{x,y,"font-size":size,fill,"text-anchor":"middle","paint-order":"stroke",
      "stroke-width":size*.24,stroke:"#202e40","stroke-linejoin":"round","pointer-events":"none"},text);
  }
  function highlight(hit,r){
    return hit?.refs?.has(r.key+"."+r.part);
  }
  function positionLabel(polygon,origin,title,paths,px){
    // Work in screen projection. Keep the two lines inside the floor and away from pipe silhouettes.
    const xs=polygon.map(p=>p[0]),ys=polygon.map(p=>p[1]);
    const x0=Math.min(...xs),y0=Math.min(...ys);
    const width=Math.max(...xs)-x0,height=Math.max(...ys)-y0;
    const candidates=[origin];
    for(let i=1;i<=7;i++)for(let j=1;j<=7;j++)candidates.push([x0+width*i/8,y0+height*j/8]);
    candidates.sort((a,b)=>Math.hypot(a[0]-origin[0],a[1]-origin[1])-Math.hypot(b[0]-origin[0],b[1]-origin[1]));
    function inside(x,y){
      let flag=false;
      for(let i=0,j=polygon.length-1;i<polygon.length;j=i++){
        const [u,v]=polygon[j],[a,b]=polygon[i];
        if((v>y)!==(b>y)&&x<u+(a-u)*(y-v)/(b-v))flag=!flag;
      }
      return flag;
    }
    function intersects(x,y,hx,hy,[a,b,r]){
      const dx=b[0]-a[0],dy=b[1]-a[1];
      return Math.abs(a[0]+dx/2-x)<=hx+r+Math.abs(dx/2)&&
        Math.abs(a[1]+dy/2-y)<=hy+r+Math.abs(dy/2)&&
        Math.abs((x-a[0])*dy-(y-a[1])*dx)<=(hx+r)*Math.abs(dy)+(hy+r)*Math.abs(dx);
    }
    for(const full of [true,false]){
      const hx=Math.max(title.length*3.65,24)*px,hy=(full?15:8)*px;
      for(const [x,y] of candidates){
        if(!inside(x-hx,y-hy)||!inside(x+hx,y-hy)||!inside(x-hx,y+hy)||!inside(x+hx,y+hy))continue;
        if(paths.some(p=>intersects(x,y,hx,hy,p)))continue;
        return [x,y,full];
      }
    }
  }
  function paint(reset=true){
    svg.replaceChildren();
    if(!scene)return;
    const visible=x=>!hidden.has(x.key);
    const rooms=scene.rooms.filter(visible),routes=scene.routes.filter(visible),devices=scene.devices.filter(visible);
    const vertices=[...routes.flatMap(r=>r.xyz),...rooms.flatMap(r=>r.path.map(p=>[...p,r.z])),
      ...devices.flatMap(d=>d.box.flatMap(p=>[[...p,d.z],[...p,d.z+d.height]]))].map(project);
    if(!vertices.length){
      bounds=null;
      extent=[500,220];center=[0,0];zoom=1;
      svg.append(label(0,0,15,tr("Нет видимых систем")));
      camera();
      return;
    }
    const xs=vertices.map(p=>p[0]),ys=vertices.map(p=>p[1]);
    bounds=[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)];
    const broad=Math.max(200,...routes.map(r=>r.width+2*r.cover));
    extent=[(bounds[2]-bounds[0]+broad)*1.14,(bounds[3]-bounds[1]+broad)*1.12];
    const px=Math.max(extent[0]/Math.max(svg.clientWidth,100),extent[1]/Math.max(svg.clientHeight,90));
    const groups=[];
    const floors=shape("g"),overlay=shape("g");
    const alone=focus?.refs?.size>0;
    const paths=routes.map(r=>[...r.xyz.map(project),Math.max(px*3,r.width/2+r.cover)]);
    for(const r of rooms){
      const pts=r.path.map(p=>[...p,r.z]);
      const active=r.id===focus?.room;
      const group=shape("g",{"data-room":r.id,class:"ms-pick"});
      group.append(shape("title",{},r.name+" · "+number(r.area)+" "+tr("м²")));
      group.append(shape("polygon",{points:points(pts),stroke:active?"#ffffff":"#9db3c7",
        "stroke-width":active?2:1,fill:active?"#4a6d8d":"#344d66","fill-opacity":active ? .9 : .62,
        "vector-effect":"non-scaling-stroke"}));
      if(!plan){
        for(const p of pts){
          group.append(path(project(p),project([p[0],p[1],r.z+r.height*1000]),"#658198",1,{
            "stroke-dasharray":"3 5","vector-effect":"non-scaling-stroke",opacity:.75}));
        }
      }
      const top=r.name.length>21?r.name.slice(0,20)+"…":r.name;
      if(rooms.length<16||active){
        const pos=positionLabel(pts.map(project),project([...r.point,r.z]),top,paths,px);
        if(pos){
          const [x,y,full]=pos;
          group.append(label(x,y+(full?-2:4)*px,px*12,top));
          if(full)group.append(label(x,y+px*11,px*10,number(r.area)+" "+tr("м²"),"#c1d3e4"));
        }
      }
      floors.append(group);
    }
    for(const d of devices){
      const selected=highlight(focus,d)||focus?.room===d.room;
      const base=d.box.map(p=>[...p,d.z]),top=d.box.map(p=>[...p,d.z+d.height]);
      const group=shape("g",{"data-device":d.id,class:"ms-pick",opacity:alone&&!selected ? .38 : 1});
      group.append(shape("title",{},d.name+" · "+d.count+" · "+number(d.power,0)+" "+tr("Вт")));
      const edge=selected?"#fff0d6":colors.heat;
      if(!plan){
        for(let i=0;i<4;i++){
          const j=(i+1)%4;
          group.append(shape("polygon",{points:points([base[i],base[j],top[j],top[i]]),fill:"#9d5048",stroke:edge,
            "stroke-width":1,"vector-effect":"non-scaling-stroke"}));
        }
        for(let i=1;i<Math.min(d.count,50);i++){
          const mix=(a,b)=>a.map((v,j)=>v+(b[j]-v)*i/d.count);
          const f=project(mix(base[0],base[1])),b=project(mix(base[3],base[2]));
          const j=f[2]>b[2]?0:3,k=j===0?1:2;
          group.append(path(project(mix(base[j],base[k])),project(mix(top[j],top[k])),edge,.7,{"vector-effect":"non-scaling-stroke"}));
        }
      }
      group.append(shape("polygon",{points:points(top),fill:edge,stroke:edge,"stroke-width":1.5,"vector-effect":"non-scaling-stroke"}));
      groups.push([project(d.center)[2],group]);
    }
    for(const r of routes){
      const a=project(r.xyz[0]),b=project(r.xyz[1]);
      const selected=highlight(focus,r);
      const measured=r.width+2*r.cover;
      const width=Math.max(px*(r.medium==="air"?4.3:2.7),measured);
      const group=shape("g",{"data-route":r.key+"."+r.part,class:"ms-pick",opacity:alone&&!selected ? .32 : 1});
      group.append(shape("title",{},r.key+" · "+r.part+" · "+r.size+" · "+number(r.length,3)+" "+tr("м")));
      const line={"stroke-linecap":"round"};
      const accent=colors[r.medium];
      group.append(path(a,b,selected?"#fff6ca":"#122135",width+px*(selected?4.7:1.9),line));
      group.append(path(a,b,accent,width,line));
      if(width>px*5){
        group.append(path(a,b,"#18354b",Math.max(1,width-px*2.7),{...line,opacity:.6}));
      }
      if(Math.hypot(a[0]-b[0],a[1]-b[1])<px){
        group.append(marker(a,Math.max(px*4,width/2),"#15243a",accent,2));
      }
      group.append(path(a,b,"transparent",Math.max(px*14,width),{...line,"pointer-events":"stroke"}));
      groups.push([selected?Infinity:mid(a,b)[2],group]);
    }
    for(const t of scene.terminals.filter(visible)){
      const p=project(t.point);
      const selected=focus?.terminal===t.id;
      if(selected&&t.room){
        const room=rooms.find(x=>x.id===t.room);
        if(room)overlay.append(path(p,project([...room.point,room.z]),"#ffe0a6",1.3,{"stroke-dasharray":"6 5","vector-effect":"non-scaling-stroke"}));
      }
      const point=marker(p,px*(selected?5.5:3.4),selected?"#fff":"#182638",colors[t.medium],1.7);
      point.dataset.terminal=t.id;
      point.setAttribute("class","ms-pick");
      point.setAttribute("translate","no");
      point.append(shape("title",{},t.id+" · "+window.studioLanguage.terminalName(t)));
      overlay.append(point);
    }
    const dots=scene.conflicts.map((item,i)=>({item,i})).filter(({item})=>!hidden.has(item.first)&&!hidden.has(item.second));
    for(const {item,i} of dots.slice(0,35)){
      const p=project(item.point),active=focus?.conflict===i;
      if(focus&& !active)continue;
      const node=shape("g",{"data-conflict":i,class:"ms-pick"});
      const fill=item.overlap?"#fb725f":"#ffd284";
      const r=px*(active?6:9);
      node.append(shape("title",{},item.first+" · "+item.second+" · "+number(item.gap,1)+" "+tr("мм")));
      node.append(marker(p,r,"#182638",fill,1.8));
      node.append(label(p[0],p[1]+r*.38,r*1.1,String(i+1),fill));
      overlay.append(node);
    }
    if(focus){
      const p=project(focus.point);
      const r=px*(focus.type==="conflict"?8:12);
      const color=focus.type==="conflict"?"#ffbd91":"#fff";
      overlay.append(marker(p,r*1.35,"none",color,1.2));
      for(const [dx,dy] of [[0,1],[0,-1],[1,0],[-1,0]]){
        overlay.append(path([p[0]+dx*r,p[1]+dy*r],[p[0]+dx*r*1.9,p[1]+dy*r*1.9],
          color,1.6,{"vector-effect":"non-scaling-stroke","pointer-events":"none"}));
      }
    }
    groups.sort(([a],[b])=>a-b);
    svg.append(floors,...groups.map(g=>g[1]),overlay);
    if(reset)aim(focus);else camera();
  }
  svg.addEventListener("pointerdown",e=>{
    if(e.button!==0||!bounds)return;
    drag={x:e.clientX,y:e.clientY,center,unit:frame().unit,element:e.target.closest(".ms-pick"),moved:false};
    svg.setPointerCapture(e.pointerId);
  });
  svg.addEventListener("pointermove",e=>{
    if(!drag||!svg.hasPointerCapture(e.pointerId))return;
    if(!drag.moved&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<4)return;
    drag.moved=true;
    center=[drag.center[0]-(e.clientX-drag.x)*drag.unit,drag.center[1]-(e.clientY-drag.y)*drag.unit];
    camera();
  });
  svg.addEventListener("pointerup",e=>{
    if(!drag)return;
    const hit=drag.moved?null:drag.element;
    drag=null;
    if(svg.hasPointerCapture(e.pointerId))svg.releasePointerCapture(e.pointerId);
    if(hit)onChoose(hit.dataset);
  });
  svg.addEventListener("pointercancel",()=>{drag=null;});
  svg.addEventListener("wheel",e=>{
    if(!e.ctrlKey&&!e.metaKey)return;
    e.preventDefault();scale(e.deltaY<0?1.2:1/1.2);
  },{passive:false});
  svg.addEventListener("keydown",e=>{
    if(e.altKey||e.ctrlKey||e.metaKey)return;
    if(e.key==="+"||e.key==="=")scale(1.3);
    else if(e.key==="-")scale(1/1.3);
    else if(e.key==="Home")fit();
    else if(["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key)){
      const dx=Number(e.key==="ArrowRight")-Number(e.key==="ArrowLeft");
      const dy=Number(e.key==="ArrowDown")-Number(e.key==="ArrowUp");
      center=[center[0]+dx*frame().width*.08,center[1]+dy*frame().height*.08];
      camera();
    }else return;
    e.preventDefault();
  });
  let timer;
  new ResizeObserver(()=>{
    clearTimeout(timer);
    timer=setTimeout(()=>{if(svg.isConnected)paint(false);},75);
  }).observe(svg);
  return {
    render(data,mask){scene=data;hidden=mask;focus=null;paint();},
    show(item){focus=item;paint();},
    plan(value){plan=value;paint();},
    rotate(){turn=(turn+1)%4;paint();},
    scale,fit,mid,average
  };
};
