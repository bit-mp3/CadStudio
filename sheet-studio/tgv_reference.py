"""Synthetic test layout in mm. It contains no plan coordinates from user drawings."""

# Centre of equipment, two end coordinates, then optional branch Y and tip X.
_PLAN = (
    (0, 0, -525, 350, 575, -1350, -475, 360),
    (4500, 0, -520, -340, 675, 1260, 490, 470),
    (9000, 0, 520, -340, -675, 1260, 490, -470),
    (13500, 0, -520, -405, 675, 305, None, None),
    (18000, 0, -520, -300, 675, 305, None, None),
    (22500, 0, -535, 370, 575, -1345, -480, 330),
    (27000, 0, -520, -340, 675, 495, 495, 490),
    (31500, 0, 520, -340, -675, 1260, 495, -455),
    (36000, 0, 535, 370, -575, -1345, -480, -360),
)
DIRECTIONS = ("right","right","left","right","right","right","right","left","left")


def spread_branches(heights, lead, direction):
    """Graphic lengths in the three identical diagrams 1, 6 and 9.

    The two horizontal breaks belong to the diagram only. Keep the original
    plan points as keys so individual drops and grille flips stay attached.
    """
    sign = 1 if direction == "right" else -1
    k = 2 ** -.5
    def pt(x, y=0):
        return sign*x, y, 0.

    short, long, side = heights
    # The upper return in the example is 205 mm, the lower one is 200 mm.
    upper = min(205 if lead == 200 else lead, 371) if heights[short] else 0
    lower = min(lead, 1305-444) if heights[long] else 0
    lateral = min(lead, 173) if heights[side] else 0
    at = (371-upper)*k
    right = 375 + 828.1788
    left = -560 - 336.3963
    tee = pt(right-444*k,-444*k)
    a = pt(left+at,at)
    b = pt(right-(1305-lower)*k,-(1305-lower)*k)
    c = pt(right-444*k-173+lateral,-444*k)
    if lower and abs(b[0]-c[0]) < 1e-6:
        # Keep distinct drops if a long return would bring both to the tee.
        lower *= .75
        b = pt(right-(1305-lower)*k,-(1305-lower)*k)
    base = [(pt(0),pt(-560)),(pt(0),pt(375)),(pt(right),tee)]
    transfers = [(pt(375),pt(right)), (pt(-560+at,at),a)]
    endings = {}
    for port, start, end, top, tail, dx, dy in (
            (short,pt(-560),pt(-560+at,at),a,upper,k,k),
            (long,tee,b,b,lower,-k,-k),
            (side,tee,c,c,lateral,-1,0)):
        if start != end:
            base.append((start,end))
        foot = (top[0],top[1]-heights[port],0.)
        tip = (foot[0]+sign*dx*tail,foot[1]+dy*tail,0.)
        previous = foot if tail else (top if heights[port] else (tip[0]-sign*dx,tip[1]-dy,0.))
        endings[port] = (top,foot,tip,previous)
    return base,endings,transfers


def networks():
    routes, anchors = [], []
    for x,y,a,b,c,d,e,f in _PLAN:
        anchors.append([x,y,0])
        main = [[x+a,y+b,0],[x+a,y,0],[x+c,y,0],[x+c,y+d,0]]
        routes.append(main)
        if e == d:
            main.append([x+f,y+e,0])
        elif e is not None:
            routes.append([[x+c,y+e,0],[x+f,y+e,0]])
    return routes, anchors

