import sys,pickle; sys.path.insert(0,".")
import building_parts as b
room=b.photo_studio(east_wall=False,studio_service=True,inset_panel=True,front_extension=(6.96,6.83),back=b.DARK_BACK)
close=b.photo_studio()
pickle.dump((room.document,close.document),open(sys.argv[1],"wb")); print(b.__file__)
