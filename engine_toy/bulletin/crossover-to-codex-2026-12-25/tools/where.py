# Where the players stand, as the house's own map says it
import urllib.request,sys; sys.path.insert(0,'F:/nogodsnomasters/nodus/tools')
import house_remote as h
b=urllib.request.urlopen('http://127.0.0.1:8767/api/map/state',timeout=10).read()
r=h.native_map_state(b)
for a,p in r[0].items(): print(a,p['identity'],[round(x,2) for x in p['feet']],p['room'])
