"""Parametric enclosure concept for the unchanged 85 x 80 mm T85L assembly.
Run: python enclosure/case.py
Requires CadQuery (local). Generates only mechanical fit-study files.
"""
from pathlib import Path
import json
import cadquery as cq

OUT = Path(__file__).resolve().parent
# Coordinates in the frozen enclosure STEP frame; board bottom is Z=0.
CX, CY = 16.0, -5.0
W, D, WALL = 93.70, 88.30, 2.0
SEAM = 8.40
BOTTOM = -40.40   # 18 mm extra lower space compared with frozen shell
ROOF = 42.80     # 22 mm extra space above frozen roof
TRAY_Z = 18.20
XMIN, XMAX = CX-W/2, CX+W/2
YMIN, YMAX = CY-D/2, CY+D/2
POSTS = ((15.24,10.87),(13.97,59.13),(66.04,26.11),
         (66.04,54.05),(80.75,8.80),(80.75,61.20))
TRAY_POSTS = ((16,17),(70,17),(16,57),(70,57))

def block(x0,x1,y0,y1,z0,z1):
    return cq.Workplane("XY").box(x1-x0,y1-y0,z1-z0,
      centered=(True,True,False)).translate(((x0+x1)/2,(y0+y1)/2,z0))

def shell(z0,z1,bottom):
    outer=block(XMIN,XMAX,YMIN,YMAX,z0,z1)
    # cavity is open at the joining face; overlap cut is intentional
    zi0,zi1=(z0+WALL,z1+1) if bottom else (z0-1,z1-WALL)
    return outer.cut(block(XMIN+WALL,XMAX-WALL,YMIN+WALL,YMAX-WALL,zi0,zi1))

def left(y0,y1,z0,z1):
    return block(XMIN-1,XMIN+WALL+1,y0,y1,z0,z1)
def right(y0,y1,z0,z1):
    return block(XMAX-WALL-1,XMAX+1,y0,y1,z0,z1)

def cyl(x,y,z0,h,r):
    return cq.Workplane("XY").circle(r).extrude(h).translate((x,y,z0))

def boardxy(x,y):
    return x-26.50,35.00-y

def add_boss(shape,x,y,z0,z1,r=2.8):
    return shape.union(cyl(x,y,z0,z1-z0,r)).cut(cyl(x,y,z0,z1-z0+0.05,1.1))

base=shell(BOTTOM,SEAM,True)
lid=shell(SEAM,ROOF,False)
# Measured existing cable aperture envelopes.
ports=(right(-17.25,17.25,0.80,15.94),
       left(-4.12,25.65,0.20,10.20),
       left(-21.20,-5.07,0.60,6.05),
       left(2.00,20.30,-14.75,-6.25))
for cut in ports:
    base=base.cut(cut)
    lid=lid.cut(cut)
# Additional removable GNSS harness and a lower passive-dock access reserve.
# A mating connector/dock model is required to validate this aperture.
base=base.cut(right(-17.25,17.25,BOTTOM+6,BOTTOM+21))
lid=lid.cut(left(1.0,11.0,20.0,27.0))
# Existing FD3 location; leave vertical service/strain-relief access.
lid=lid.cut(block(6.30,21.70,-44.10,-33.80,ROOF-WALL-1,ROOF+1))
# Two removable antenna grommet openings: GNSS and optional LTE.
for x,y in ((-12.0,28.0),(42.0,28.0)):
    lid=lid.cut(cyl(x,y,ROOF-WALL-1,WALL+2,2.5))
# Adjustable support elevations from the frozen case; these are fit-study
# cylinders rather than a qualified vehicle mount. Keep dock bay clear by
# removing/replacing supports after actual adapter geometry is available.
for index,(x,y) in enumerate(POSTS):
    sx,sy=boardxy(x,y)
    top=0.0 if index>=4 else -14.25
    if index in (2,3):
        top=0.0
    base=add_boss(base,sx,sy,BOTTOM+WALL-0.25,top)
# Lid-supported communications tray. Modules mount to the separate tray.
tray=block(-14.50,45.50,-26.0,20.0,TRAY_Z,TRAY_Z+1.6)
for x,y in TRAY_POSTS:
    sx,sy=boardxy(x,y)
    tray=tray.cut(cyl(sx,sy,TRAY_Z-1,3,1.2))
    # Suspension bosses touch lid ceiling; pilot holes are adjustable.
    lid=add_boss(lid,sx,sy,TRAY_Z+1.6,ROOF-WALL+0.25,2.8)
# Use the lid seam and housing support rails; fastener design is subject to
# physical fit with the original PCB stack.
parts={"T85N-Lower":base,"T85N-Lid":lid,"T85N-Comms-Tray":tray}
report={}
for name,model in parts.items():
    shape=model.val()
    solids=shape.Solids()
    if not shape.isValid() or len(solids)!=1 or shape.Volume()<=0:
        raise RuntimeError(f"{name}: invalid or disconnected solid")
    bb=shape.BoundingBox()
    report[name]={"solid_count":len(solids),"volume_mm3":round(shape.Volume(),2),
                  "bounds_mm":[round(bb.xlen,2),round(bb.ylen,2),round(bb.zlen,2)]}
    cq.exporters.export(model,str(OUT/f"{name}.step"))
    cq.exporters.export(model,str(OUT/f"{name}.stl"),tolerance=0.08,angularTolerance=0.12)
(OUT/"geometry.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
print(json.dumps(report,indent=2))
