"""World-space clearances in mm for oriented boxes and flat-ended finite cylinders."""
from dataclasses import dataclass
from itertools import combinations, product
import math


EPS=1e-7
Z=(0.,0.,1.)


def plus(a,b):
    return tuple(x+y for x,y in zip(a,b))


def delta(a,b):
    return tuple(x-y for x,y in zip(a,b))


def mul(a,k):
    return tuple(k*x for x in a)


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def unit(a):
    length=math.hypot(*a)
    if length<EPS:
        raise ValueError("У элемента нет длины. Проверьте геометрию модели.")
    return mul(a,1/length)


def clamp(x):
    return min(1.,max(0.,x))


def segments(a,b,c,d):
    """Minimum distance and a closest pair on two finite straight segments."""
    v=delta(b,a)
    w=delta(d,c)
    r=delta(a,c)
    vv,ww,vw=dot(v,v),dot(w,w),dot(v,w)
    vr,wr=dot(v,r),dot(w,r)
    if vv<=EPS**2:
        s=0.
        t=clamp(wr/ww) if ww>EPS**2 else 0.
    elif ww<=EPS**2:
        s=clamp(-vr/vv)
        t=0.
    else:
        normal=cross(v,w)
        det=dot(normal,normal)
        s=clamp(dot(cross(w,r),normal)/det) if det>1e-24*vv*ww else 0.
        t=(vw*s+wr)/ww
        if t<0.:
            t=0.
            s=clamp(-vr/vv)
        elif t>1.:
            t=1.
            s=clamp((vw-vr)/vv)
    p,q=plus(a,mul(v,s)),plus(c,mul(w,t))
    return math.dist(p,q),p,q


@dataclass(frozen=True)
class Solid:
    system: str
    name: str
    ends: tuple
    radius: float
    center: tuple
    axes: tuple
    half: tuple
    low: tuple
    high: tuple

    def inside(self,p):
        u=delta(p,self.center)
        return tuple(dot(u,a) for a in self.axes)

    def world(self,p):
        result=self.center
        for a,t in zip(self.axes,p):
            result=plus(result,mul(a,t))
        return result

    def corners(self):
        return [self.world(tuple(h*s for h,s in zip(self.half,signs)))
                for signs in product((-1,1),repeat=3)]

    def support(self,normal):
        """One extreme point of this closed solid along a unit vector."""
        if self.axes:
            projections=(dot(normal,v) for v in self.axes)
            return self.world(tuple(math.copysign(h,t) if abs(t)>1e-14 else 0.
                                    for h,t in zip(self.half,projections)))
        axis=unit(delta(self.ends[1],self.ends[0]))
        t=dot(axis,normal)
        p=self.center if abs(t)<1e-14 else self.ends[int(t>0)]
        radial=delta(normal,mul(axis,t))
        length=math.hypot(*radial)
        return plus(p,mul(radial,self.radius/length)) if length>1e-14 else p


def solid(system,name,a,b,width,height=0,extra=0):
    """Height=0 denotes a circular section. Vertical ducts use the world X width."""
    axis=delta(b,a)
    center=mul(plus(a,b),.5)
    if not height:
        r=width*.5+extra
        x,y,z=unit(axis)
        thickness=(r*math.hypot(y,z),r*math.hypot(x,z),r*math.hypot(x,y))
        low=tuple(min(x,y)-h for x,y,h in zip(a,b,thickness))
        high=tuple(max(x,y)+h for x,y,h in zip(a,b,thickness))
        return Solid(system,name,(a,b),r,center,(),(),low,high)
    x=unit(axis)
    normal=cross(Z,x)
    y=unit(normal) if math.hypot(*normal)>EPS else (1.,0.,0.)
    axes=(x,y,unit(cross(x,y)))
    half=(math.hypot(*axis)*.5,width*.5+extra,height*.5+extra)
    box=tuple(sum(h*abs(t[i]) for h,t in zip(half,axes)) for i in range(3))
    return Solid(system,name,(a,b),0,center,axes,half,delta(center,box),plus(center,box))


def segment_box(a,b,box):
    """Piecewise quadratic distance. Breakpoints are the six infinite face planes."""
    origin=box.inside(a)
    direction=delta(box.inside(b),origin)
    breaks={0.,1.}
    for x,v,h in zip(origin,direction,box.half):
        if abs(v)>EPS:
            breaks.update(clamp((sgn*h-x)/v) for sgn in (-1,1))
    breaks=sorted(breaks)
    best=(math.inf,None,None)
    for left,right in zip(breaks,breaks[1:]):
        middle=(left+right)*.5
        den=num=0.
        for x,v,h in zip(origin,direction,box.half):
            along=x+middle*v
            if abs(along)>h:
                num+=v*(math.copysign(h,along)-x)
                den+=v*v
        t=max(left,min(right,num/den)) if den else middle
        p=plus(origin,mul(direction,t))
        q=tuple(min(h,max(-h,value)) for value,h in zip(p,box.half))
        distance=math.dist(p,q)
        if distance<best[0]:
            best=(distance,box.world(p),box.world(q))
            if distance<EPS:
                break
    return best


def boxes(a,b):
    # Separating axes handle full containment. Edge to face distances handle separated boxes.
    gap=-math.inf
    centers=delta(a.center,b.center)
    for axis in (*a.axes,*b.axes,*(cross(i,j) for i in a.axes for j in b.axes)):
        if math.hypot(*axis)<EPS:
            continue
        v=unit(axis)
        radius=sum(abs(dot(v,t))*h for box in (a,b) for t,h in zip(box.axes,box.half))
        gap=max(gap,abs(dot(centers,v))-radius)
    best=(math.inf,None,None)
    for first,second in ((a,b),(b,a)):
        vertices=first.corners()
        for i,p in enumerate(vertices):
            for bit in (1,2,4):
                if i&bit:
                    continue
                dist,left,right=segment_box(p,vertices[i|bit],second)
                if dist<best[0]:
                    best=(dist,left,right) if first is a else (dist,right,left)
                if dist<EPS:
                    return min(gap,0),best[1],best[2]
    return (gap,*best[1:]) if gap<=0 else best


def parallel_cylinders(a,b,axis):
    """A circular profile times a closed interval. No spherical extension at flat ends."""
    base=a.ends[0]
    aa=math.dist(*a.ends)
    lo,hi=sorted(dot(delta(p,base),axis) for p in b.ends)
    start=max(0.,lo)
    end=min(aa,hi)
    axial=max(lo-aa,-hi)
    along=(start+end)*.5
    point=plus(base,mul(axis,min(aa,max(0.,along))))
    v=delta(b.ends[0],base)
    lateral=delta(v,mul(axis,dot(v,axis)))
    other=plus(plus(base,lateral),mul(axis,min(hi,max(lo,along))))
    d=math.hypot(*lateral)
    radial=d-a.radius-b.radius
    if d>EPS:
        normal=mul(lateral,1/d)
        if radial>0:
            p,q=a.radius,b.radius
        else:
            p=min(a.radius,d)
            q=d-p
        point=plus(point,mul(normal,p))
        other=delta(other,mul(normal,q))
    value=max(radial,axial) if max(radial,axial)<0 else math.hypot(max(0.,radial),max(0.,axial))
    return value,point,other


def _weights(points):
    """Project the origin onto an affine point, edge, triangle or tetrahedron."""
    a=points[0]
    if len(points)==1:
        return (1.,)
    u=delta(points[1],a)
    if len(points)==2:
        den=dot(u,u)
        if den<EPS**2:
            return None
        s=-dot(a,u)/den
        return 1-s,s
    v=delta(points[2],a)
    n=cross(u,v)
    if len(points)==3:
        den=dot(n,n)
        if den<EPS**4:
            return None
        s=dot(cross(v,a),n)/den
        t=dot(cross(a,u),n)/den
        return 1-s-t,s,t
    w=delta(points[3],a)
    den=dot(n,w)
    if abs(den)<EPS**3:
        return None
    s=-dot(a,cross(v,w))/den
    t=-dot(a,cross(w,u))/den
    z=-dot(a,n)/den
    return 1-s-t-z,s,t,z


def _simplex(vertices):
    """Closest point in the convex hull, retaining the two witness points."""
    smallest=math.inf
    for size in range(len(vertices),0,-1):
        for face in combinations(vertices,size):
            weights=_weights([v[0] for v in face])
            if weights is None or min(weights)<0.:
                continue
            def interpolate(index):
                return tuple(sum(w*v[index][i] for w,v in zip(weights,face)) for i in range(3))
            vector=interpolate(0)
            length=math.hypot(*vector)
            if length<smallest:
                smallest=length
                result=(length,vector,interpolate(1),interpolate(2),list(face))
                if length<=EPS or size==4:
                    return result
    return result


def _ends(a,b,direction):
    # GJK distance on B-A. Witnesses bound the distance above, support planes
    # bound it below. A negative result estimates penetration, not cut length.
    lower=-math.inf
    vertices=[]
    for _ in range(64):
        p,q=a.support(direction),b.support(mul(direction,-1.))
        v=delta(q,p)
        lower=max(lower,dot(v,direction))
        if vertices and (upper-lower<EPS*.25 or any(v==item[0] for item in vertices)):
            break
        upper,closest,left,right,vertices=_simplex(vertices+[(v,p,q)])
        if upper<=EPS or len(vertices)==4:
            return min(lower,0.),left,right
        if upper-lower<EPS*.25:
            break
        direction=mul(closest,1/upper)
    # A rare unresolved contact is handled conservatively at the tolerance.
    return max(0.,min(upper,lower)),left,right


def distance(a,b,charge=None):
    if a.axes and b.axes:
        return boxes(a,b)
    if a.axes:
        value,q,p=segment_box(*b.ends,a)
    elif b.axes:
        value,p,q=segment_box(*a.ends,b)
    else:
        x=unit(delta(a.ends[1],a.ends[0]))
        y=unit(delta(b.ends[1],b.ends[0]))
        if math.hypot(*cross(x,y))<1e-12:
            return parallel_cylinders(a,b,x)
        value,p,q=segments(*a.ends,*b.ends)
    if value>EPS:
        direction=mul(delta(q,p),1/value)
        if any(not obj.axes and abs(dot(unit(delta(obj.ends[1],obj.ends[0])),direction))>1.e-12
               for obj in (a,b)):
            if charge:
                charge(35)
            return _ends(a,b,direction)
        p,q=plus(p,mul(direction,a.radius)),delta(q,mul(direction,b.radius))
    else:
        # A centerline can end exactly on a flat face.
        for cylinder,sign in ((a,1),(b,-1)):
            if cylinder.axes:
                continue
            for i,edge in enumerate(cylinder.ends):
                if math.dist(edge,p if cylinder is a else q)<=EPS:
                    if charge:
                        charge(35)
                    return _ends(a,b,mul(unit(delta(edge,cylinder.ends[1-i])),sign))
    return value-a.radius-b.radius,p,q


def conflicts(items,clearance,limit=250):
    """Broad phase sweep. Refuse an excessive job rather than returning a false all-clear."""
    result=[]
    checks=0
    def charge(cost):
        nonlocal checks
        checks+=cost
        if checks>180000:
            raise ValueError("Слишком много близких участков. Разделите модель на части.")
    count=0
    active=[]
    for b in sorted(items,key=lambda obj:obj.low[0]):
        active=[a for a in active if a.high[0]+clearance+EPS>=b.low[0]]
        for a in active:
            if a.system==b.system or any(a.high[i]+clearance+EPS<b.low[i]
                    or b.high[i]+clearance+EPS<a.low[i] for i in (1,2)):
                continue
            charge(30 if a.axes and b.axes else 1)
            gap,left,right=distance(a,b,charge)
            if gap>EPS and gap>=clearance-EPS:
                continue
            count+=1
            result.append(dict(first=a.system,second=b.system,a=a.name,b=b.name,gap=gap,
                               point=mul(plus(left,right),.5),overlap=gap<-EPS))
            if len(result)>2*limit:
                result.sort(key=lambda hit:hit["gap"])
                del result[limit:]
        active.append(b)
    result.sort(key=lambda hit:hit["gap"])
    return result[:limit],count
