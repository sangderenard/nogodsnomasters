"""Surveyed room templates and the pond's fixed-resolution quadtree leaves."""

SIDE = 16
DEPTH = 12
SPACING = .60
LEAF = 4
CAPACITY = SIDE * SIDE * DEPTH


def quadrants(x=0, z=0, size=SIDE, key="P"):
    """Stable Morton addresses, on the same cell axes as the terrain solver."""
    if size == LEAF:
        yield {"key":key, "x":x, "z":z, "size":size}
        return
    half=size//2
    for i in range(4):
        yield from quadrants(x+(i&1)*half,z+(i>>1)*half,half,key+str(i))


def underground(center):
    # Keep the former 8^3 cells at x=6..13, z=8..15, y=4..11.
    origin=[float(a)-SPACING*b for a,b in zip(center,(10,DEPTH,12))]
    return dict(origin=origin,dimensions=(SIDE,DEPTH,SIDE),spacing=SPACING,
                quadrants=list(quadrants()))


def room_plans(region):
    """A cutaway seen from above. The south wall faces the first cylinder."""
    from room_parts import stud_wall_sheet
    materials=stud_wall_sheet()["materials"]
    s=region["spacing"]
    x0,y0,z0=region["origin"]
    plans=[]
    for name,label,level,colour in (("grotto","Aquarium grotto",7,(.12,.92,.84)),
                                    ("chip-lab","Chip lab",2,(.90,.60,.19))):
        # North of the cylinder, beyond the existing garage foundation and service corridor.
        low=(x0+5*s,y0+level*s,z0)
        high=(x0+15*s,y0+(level+4)*s,z0+6*s)
        depth,height,width=(b-a for a,b in zip(low,high))
        boxes=[]
        def box(kind,x,y,z,w,h,d):
            boxes.append(dict(kind=kind,center=[high[0]-z,low[1]+y,low[2]+x],half=[d/2,h/2,w/2]))
        # Project the slab edges, lintels and piers. No invisible collision slab.
        box("floor",width/2,.045,depth/2,width,.09,depth)
        for side in (.05,depth-.05):
            box("wall",width/2,height/2,side,width,height,.1)
        for side in (.05,width-.05):
            box("lintel",side,height-.12,depth/2,.10,.24,depth)
            for end in (.62,depth-.62):
                box("wall",side,height/2,end,.10,height,1.24)
        if name=="grotto":
            box("landing",.61,.24,1.9,1.02,.30,1.28)
            for i in range(3):
                box("stair",1.25+.28*i,.09+.05*(3-i),1.9,.28,.10*(3-i),1.28)
            box("viewing-glass",width-.04,1.23,depth/2,.055,1.95,depth-2.48)
            box("banquette",.53,.33,4.49,.74,.48,2.06)
            box("table",1.63,.54,4.48,.84,.08,1.28)
        else:
            box("airlock",.6,1.12,1.15,1.,2.06,1.8)
            box("clean-bench",.57,.55,4.18,.72,.92,2.6)
            box("process-bay",width-.67,1.04,1.32,1.,1.9,1.82)
            box("crystal-puller",width-.72,1.11,4.6,1.04,2.04,1.1)
        jobs=[dict(label=title,material=material,count=materials[material]) for title,material in
              (("Frame module","pine-framing"),("Interior lining","utility-plaster"),
               ("Finish panels","white-stucco"))]
        plans.append(dict(key=name,label=label,colour=colour,low=low,high=high,boxes=boxes,jobs=jobs))
    return plans
