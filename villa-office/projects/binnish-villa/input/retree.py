"""retree.py <concept dir>: put the corrected existing olives into a concept, dropping clashes."""
import json,sys,math
sys.path.insert(0,'/home/user/Tilal/villa-office/tools')
import vlib
from shapely.geometry import Point,LineString
from shapely.ops import unary_union
d=sys.argv[1]; m=vlib.load(d); L=m['landscape']; main=json.load(open('model/site.json'))
s=json.load(open(d+'/model/site.json')); s['neighbours']=main['neighbours']; json.dump(s,open(d+'/model/site.json','w'),ensure_ascii=False,indent=1)
new=[t for t in L['trees'] if t['species']!='olive_old']
b=unary_union([vlib.outer(m,f) for f in vlib.floors(m)]+[vlib.shape(r) for f in vlib.floors(m) for r in vlib.rooms(f,True)])
hard=unary_union([vlib.shape(q) for k in('paving','water') for q in L.get(k,[])])
feat=unary_union([LineString([q['a'],q['b']]) if 'a' in q else vlib.shape(q) for q in m['facade'].get('features',[])]) if m['facade'].get('features') else Point(-99,-99)
keep=[];lost=0
for x,y,c in json.load(open('input/existing.json'))['trees_xy_canopy']:
    p=Point(x,y)
    if p.distance(b)<max(1.6,.36*c) or p.distance(hard)<.5 or p.distance(feat)<.8: lost+=1; continue
    if any(math.dist((x,y),(t['x'],t['y']))<2.4 for t in keep+new): continue
    keep.append(dict(species='olive_old',x=x,y=y,canopy=c))
L['trees']=keep+new; json.dump(L,open(d+'/model/landscape.json','w'),ensure_ascii=False,indent=1)
print('kept',len(keep),'moved',lost,'new',len(new))
