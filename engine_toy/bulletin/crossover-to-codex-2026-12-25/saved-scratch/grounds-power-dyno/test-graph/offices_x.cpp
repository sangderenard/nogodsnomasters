#include "offices_copy.inc"   // the builder's file as it is, its TCP ports 198xx so that the running house (188xx) is never met
namespace house_build {
void try_controls(HouseBuild& h) { lay_player_controls(h); }
void try_head_stream(HouseBuild& h, NodusHeadlessGraph* canvas) {   // lay_head_transport's own line
    head_stream(h,canvas,"Native head hotbar",head_hotbar_port,sizeof(studio::machines::HotbarSlots),true,false,false,true,sizeof(std::int64_t));
    head_codec(h,canvas,"Native head carried packet",false,false);
    head_stream(h,canvas,"Native head carried",head_carried_port,-1,true,false,false,false,sizeof(studio::machines::InventoryOrder));
    h.cable("@Native head carried packet.frame_tensor_packet:tensor out > @Native head carried.tcp_byte_stream:send",
            "bytes 8 slots 1 keep 1 type abstract-tensor empty skip");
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
    // The shell's other ports, each through a splitter with one reader to a port that stands for the house.
    const auto through = [&](const char* name, int size, const char* in, const char* out) {
        peer.split_table(canvas, name, std::uint32_t(size), false, false);
        const int t = nodus_headless_find_place(canvas, (std::string("@") + name).c_str(), nullptr); int row = -1;
        for (int r = 0; r < nodus_headless_get_module_row_count(canvas, t); ++r) { GP_CanvasModuleRowInfo info{}; char id[512]{};
            if (nodus_headless_get_module_row(canvas, t, r, &info, id, sizeof(id)) && std::string(id).starts_with("port_split")) row = r; }
        port_in(canvas, in, t, contact(row,0), fifo(size, 8)); port_out(canvas, out, t, contact(row,1), fifo(size, 64)); };
    through("Input", sizeof(NodusShellInputV2), nodus_shell_input_v2, "house_input");
    through("Info", sizeof(NodusShellDisplayInfo), nodus_shell_display_info, "house_info");
    through("Wheel", sizeof(double), nodus_shell_wheel, "house_wheel");
    through("Pointer", sizeof(NodusShellPointer), "house_pointer", nodus_shell_pointer);
    lay_hotbar(house, peer, canvas);
    lay_carried_view(house, peer, canvas);
    if (!nodus_headless_save_file(canvas, file.c_str())) throw std::runtime_error("the head did not save");
    nodus_headless_destroy(canvas);
}
}
