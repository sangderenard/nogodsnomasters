#include "tools/house_build/build_objects.cpp"
namespace house_build { void try_inventory(HouseBuild& h) { lay_inventory(h); } void try_objects(HouseBuild& h) { lay_wall_press(h); lay_control_desk(h); lay_edit_asker(h); } }
namespace house_build { void try_map(HouseBuild& h) { lay_house_map(h); } void try_desk(HouseBuild& h) { lay_control_desk(h); }
void try_photo_rack(HouseBuild& h) { lay_photo_rack(h, photo_rack_board(h)); } }
