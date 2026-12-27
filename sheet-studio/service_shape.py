"""Shared projection/geometry for a diagram preview and its CAD block. Lengths in mm."""
import math


def point(x,y):
    return [float(x),float(y),0.]


def line(a,b,**tags):
    return dict(shape="line",a=a,b=b,**tags)


def circle(center,radius,**tags):
    return dict(shape="circle",a=center,radius=radius,**tags)


def label(p,value,height,**tags):
    return dict(shape="text",a=p,value=value,height=height,**tags)


def symbol(kind,at,size):
    """Schematic blocks: connection centre at the insertion point."""
    def pos(x,y):
        return point(at[0]+x*size,at[1]+y*size)
    def path(*points):
        return [line(pos(*a),pos(*b)) for a,b in zip(points,points[1:])]
    def rect(x,y):
        return path((-x,-y),(x,-y),(x,y),(-x,y),(-x,-y))
    if kind=="riser":
        return [circle(at,size),circle(at,size*.5)]+path((-1.4,0),(1.4,0))+path((0,-1.4),(0,1.4))
    if kind=="wc":
        return rect(.8,.35)+[circle(pos(0,-1),size*.63)]
    if kind=="bath":
        return rect(1.45,.75)+[circle(pos(-1,0),size*.2)]
    if kind in ("basin","sink"):
        return rect(1,.68)+[circle(at,size*.31)]+(path((.64,-.68),(.64,.68)) if kind=="sink" else [])
    if kind in ("shower","drain","rain"):
        return rect(.88,.88)+path((-.88,-.88),(.88,.88))+path((-.88,.88),(.88,-.88))+[circle(at,size*.22)]
    if kind in ("washer","dish"):
        return rect(.92,.92)+[circle(at,size*.56)]+path((-.92,.72),(.92,.72))
    if kind=="tap":
        return path((-.9,0),(.9,0),(1,-.38))+path((0,0),(0,.7))+path((-.4,.7),(.4,.7))
    if kind=="radiator":
        return rect(1.6,.65)+[line(pos(x,-.65),pos(x,.65)) for x in (-1.2,-.8,-.4,0,.4,.8,1.2)]
    return [circle(at,size*.78)]+path((-.48,0),(.48,0))


def axes(result,view):
    if view not in ("plan","axon"):
        raise ValueError("Выберите план или аксонометрию.")
    root=result["segments"][0]["xyz"][0]
    sign=1 if result.get("projection","right")=="right" else -1
    def project(p):
        x,y,z=[b-a for a,b in zip(root,p)]
        return point(x,y) if view=="plan" else point((x-sign*y)*math.sqrt(3)/2,z+.5*(x+sign*y))
    return [(row,project(row["xyz"][0]),project(row["xyz"][1])) for row in result["segments"]]


def bounds(entities):
    coords=[]
    for e in entities:
        x,y,_=e["a"]
        r=e.get("radius",0)
        coords.extend(((x-r,y-r),(x+r,y+r)))
        if e["shape"]=="line":
            coords.append(e["b"][:2])
        elif e["shape"]=="text":
            coords.append((x+e["height"]*len(e["value"])*.74,y+e["height"]*1.25))
    return [min(p[0] for p in coords),min(p[1] for p in coords),
            max(p[0] for p in coords),max(p[1] for p in coords)]


def crosses(box,p,q):
    """Clip the segment to a label rectangle."""
    lo,hi=0.,1.
    for i in range(2):
        direction=q[i]-p[i]
        if abs(direction)<1e-10:
            if not box[i]<=p[i]<=box[i+2]:
                return False
            continue
        a,b=sorted(((box[i]-p[i])/direction,(box[i+2]-p[i])/direction))
        lo,hi=max(lo,a),min(hi,b)
        if hi<lo:
            return False
    return True


def diagram(result,view,scale=None,*,tr=str):
    spans=axes(result,view)
    px=[p[0] for _,a,b in spans for p in (a,b)]
    py=[p[1] for _,a,b in spans for p in (a,b)]
    extent=max(600,max(px)-min(px),max(py)-min(py))
    h=2.5*scale if scale else extent/45
    origin=point(0,0)
    root=result["topology"]["root"]
    ends={item["id"]:item for item in result["ends"]}
    nodes={root:origin}
    shapes,notes,boxes=[],[],[]
    for row,a,b in spans:
        node=row["end"]
        nodes[node]=b
        style="bad" if row["issues"] else "main" if row["critical"] else "plain"
        tags=dict(edge=row["id"],style=style)
        length=math.dist(a,b)
        mid=point((a[0]+b[0])/2,(a[1]+b[1])/2)
        if length>1e-6:
            shapes.append(line(a,b,**tags))
            arrow=-1 if result["reverse"] else 1
            if length>3.5*h:
                dx,dy=(b[0]-a[0])/length*arrow,(b[1]-a[1])/length*arrow
                for direction in (-1,1):
                    end=point(mid[0]-h*(.65*dx+direction*.24*dy),mid[1]-h*(.65*dy-direction*.24*dx))
                    shapes.append(line(mid,end,**tags))
        else:
            shapes.append(circle(mid,h*.58,**tags))
        suffix=""
        if row.get("slope") is not None:
            suffix=f"  i={row['slope']:.4f}".rstrip("0").rstrip(".")
        elif row["vertical"]:
            suffix="  "+result["riser"]
        notes.append((mid,f"{row['index']}  {row['size']}{suffix}",tags))
    for node,p in nodes.items():
        boxes.append((p[0]-h,p[1]-h,p[0]+h,p[1]+h))
        tags=dict(node=node,style="node")
        if node==root or node in ends:
            end=ends.get(node)
            kind=end["kind"] if end else "riser"
            for item in symbol(kind,p,h*.82):
                shapes.append(dict(item,**tags))
            if end:
                value=end["name"] if kind=="custom" else tr(end["name"])
            else:
                code=result["code"]
                value=tr(code)+result["system"][len(code):]+"  "+result["riser"]
            if end and end["count"]>1:
                value+=f" ×{end['count']}"
            if end and result["medium"]=="drain":
                value+=f"  {end['z']:+.3f}"
            elif end and result["medium"]=="water":
                value+=f"  {end['flow']:.3g} "+tr("л/с")
            elif not end and "outlet" in result:
                value+=f"  {result['outlet']:+.3f}"
            notes.insert(0,(p,node+"  "+value,tags))
        else:
            shapes.append(circle(p,h*.18,**tags))
    # Keep labels away from symbols and earlier text. A short leader appears
    # only if the closest four positions were occupied.
    lines=[(item["a"],item["b"]) for item in shapes if item["shape"]=="line"]
    for p,value,tags in notes:
        width=max(1,len(value)*.74)*h
        for offset in range(0,len(boxes)+2):
            for side,up in ((1,1),(-1,1),(1,-1),(-1,-1)):
                x=p[0]+1.05*h if side==1 else p[0]-1.05*h-width
                y=p[1]+h*(.43+offset*1.6) if up==1 else p[1]-h*(1.55+offset*1.6)
                box=(x-h*.1,y-h*.15,x+width,y+1.25*h)
                if (not any(a<box[2] and c>box[0] and b<box[3] and d>box[1] for a,b,c,d in boxes)
                        and not any(crosses(box,a,b) for a,b in lines)):
                    break
            else:
                continue
            break
        boxes.append(box)
        if offset:
            edge=point(x if side==1 else x+width,y+h*.45)
            if not any(crosses(b,p,edge) and not (b[0]<=p[0]<=b[2] and b[1]<=p[1]<=b[3]) for b in boxes[:-1]):
                shapes.append(line(p,edge,**dict(tags,style="leader")))
                lines.append((p,edge))
        shapes.append(label(point(x,y),value,h,**tags))
    return dict(view=view,entities=shapes,box=bounds(shapes),height=h)
