#include "offices_copy.inc"   // the builder's file as it is, its TCP ports 198xx so that the running house (188xx) is never met
namespace house_build {
void try_controls(HouseBuild& h) { lay_player_controls(h); }
void try_head_stream(HouseBuild& h, NodusHeadlessGraph* canvas) {   // lay_head_transport's own line
    head_stream(h,canvas,"Native head hotbar",head_hotbar_port,sizeof(studio::machines::HotbarSlots),true,false,false,true,sizeof(std::int64_t));
}
// A head with only a picture and the hotbar: the picture comes in on a port of the test instead of the decoder.
void try_head(HouseBuild& house, const std::string& file) {
    HouseBuild peer; peer.library = house.library; peer.package = house.package; peer.home = house.home;
    peer.top = peer.house = nodus_headless_create();
    auto* canvas = peer.top;
    const NodusHeadlessFifoConfig tensors{8,2,0,nodus_headless_abstract_tensor_type_id(),2,16,0};
    const int t = peer.table(canvas, "Pictures"), row = peer.row(canvas, t, "sdl_transmitter", saved(studio::machines::SdlTransmitterSettings{}));
    port_in(canvas, "picture", t, contact(row,0), tensors);
    port_out(canvas, nodus_shell_display, t, contact(row,1), tensors);
    lay_hotbar(house, peer, canvas);
    if (!nodus_headless_save_file(canvas, file.c_str())) throw std::runtime_error("the head did not save");
    nodus_headless_destroy(canvas);
}
}
