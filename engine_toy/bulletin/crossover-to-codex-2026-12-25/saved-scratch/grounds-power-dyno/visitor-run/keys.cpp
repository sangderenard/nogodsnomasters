// The number keys through the real antenna receiver, joystick reader and Game I/O chip, in the press graph: the package's real walker, inventory, ground, wall press and
// Room edit card with its chip, each laid by the builder's own function. This program is only the host: it ticks its graph,
// puts the player's controls on ports and reads the rows' saved states.
#include "frame_tensor_packet_tool.h"
#include "tcp_byte_stream_tool.h"
#include <optional>
#include "tools/house_build/house_build.h"
#include "house/wall_press.h"
#include "house/walk_collide.h"
#include "house/inventory.h"
#include "house/house_map.h"
#include "house/pond_ground.h"
#include "tool_api.h"
#include "port_empty.h"
#include "nodus_shell_contract.h"
#include "house/machine_signals.h"
#include <array>
#include <chrono>
#include <thread>
#include <filesystem>
#include <cstdio>
#include <cmath>
#include <fstream>
#include <functional>
#include <set>
namespace house_build { void try_controls(HouseBuild&); void try_finish(HouseBuild&); void try_head_stream(HouseBuild&, NodusHeadlessGraph*); void try_head(HouseBuild&, const std::string&); void try_objects(HouseBuild&); void try_sockets(HouseBuild&); void try_ground(HouseBuild&); void try_walker(HouseBuild&); void try_inventory(HouseBuild&); }
using namespace studio; using namespace studio::machines; using signals::PlayerControl;
struct Place { NodusHeadlessGraph* g{}; int t = -1; };
static Place find(NodusHeadlessGraph* top, const std::string& name) {
    Place p; p.t = nodus_headless_find_place(top, ("@" + name).c_str(), &p.g);
    if (p.t < 0) throw std::runtime_error("no place " + name);
    return p;
}
static int row_named(const Place& p, const std::string& name) {
    for (int r = 0; r < nodus_headless_get_module_row_count(p.g, p.t); ++r) {
        GP_CanvasModuleRowInfo info{}; char tool[512]{};
        nodus_headless_get_module_row(p.g, p.t, r, &info, tool, sizeof(tool));
        std::string n = tool;
        if (n.find(name) != std::string::npos) return r;
    }
    throw std::runtime_error("no row " + name);
}
template <class S> S state(const Place& p, int r) {
    size_t n{}; nodus_headless_get_row_state(p.g, p.t, r, nullptr, 0, &n);
    std::vector<std::uint8_t> b(n);
    if (!n || !nodus_headless_get_row_state(p.g, p.t, r, b.data(), b.size(), &n)) throw std::runtime_error("no state");
    MemoryInputArchive in(b); S s;
    if (!s.deserialize(in)) throw std::runtime_error("state refused");
    return s;
}
constexpr std::size_t kShot = sizeof(ActorShotRequest);
int main(int argc, char** argv) try {
    using namespace house_build;
    setvbuf(stdout, nullptr, _IONBF, 0);
    const int part = argc > 4 ? std::atoi(argv[4]) : 0;
    const double stand = argc > 3 ? std::atof(argv[3]) : 1.5;     // the eye, this far before the wall
    HouseBuild h;
    h.package = argv[1]; h.library = argv[2]; h.home = argv[2];
    const std::set<std::string> leave{"map_chip", "map_video_lab_vcr", "map_walk_ai", "map_projectile_trigger", "map_projectile_trigger_board",
        "map_view_rack", "map_data_dish", "map_avatar_learning", "map_hal_panel", "map_curtain_solver", "map_desk_timing", "house_power_kernel",
        "map_photo_desk", "map_photo_rack", "map_pond_float", "map_compute_rack", "map_antenna_driver", "map_video_matrix", "map_video_lab_tv", "map_native_head_peer", "map_compute_board", "pond_structure_cards"};
    std::ifstream scene(h.package / "studio-property.sdl.txt");
    for (std::string line; std::getline(scene, line);) {
        std::istringstream s(line); std::string key, rest;
        if (!(s >> key)) continue;
        std::getline(s >> std::ws, rest);
        if (leave.contains(key) || (key == "map_socketed_board" && rest.find("edit-clearance") == std::string::npos)) continue;
        h.lines.emplace(key, rest); h.ordered.emplace_back(key, rest);
    }
    h.top = nodus_headless_create();
    h.house = h.machine(h.top, "house");
    std::string walker, inventory;
    h.lines_of("map_walk_board").front() >> std::quoted(walker);
    h.lines_of("map_inventory_board").front() >> std::quoted(inventory);
    const auto say = [](const char* what) { std::printf("laid: %s\n", what); };
    // No House Map here, and nobody but the window's player.
    const auto occupancy = h.lines.find("map_occupancy")->second; h.lines.erase("map_occupancy"); h.lines.erase("map_compute_rack");
    try_ground(h); say("ground"); try_sockets(h); say("Room edit card"); 
    // In the house other builders have already given this machine a port; without one it has no boundary table.
    if (nodus_headless_declare_canvas_port(h.machine(h.house, walker.substr(0, walker.rfind('/'))), "scratch", 1, 1) < 0) throw std::runtime_error("no boundary");
    try_walker(h); say("walker");
        std::string dish; h.lines_of("map_av_dish").front() >> std::quoted(dish);
    auto* const radio = h.machine(h.house, dish.substr(0, dish.rfind('/')));
    if (nodus_headless_declare_canvas_port(radio, "scratch", 1, 1) < 0) throw std::runtime_error("no boundary");
    try_controls(h); say("joystick reader, Game I/O chip, antenna receiver");
    const char* head_key = "map_native_head_peer";
    if (part == 4) { try_head_stream(h, h.machine(h.house, dish.substr(0, dish.rfind('/')))); h.lines.emplace(head_key, ""); }
    {   // The two lanes of the data dish the inventory is cabled to, as lay_data_dish lays them, on ports of this program's own.
        const std::string dish = "scratch/dish.board"; auto* c = h.machine(h.house, "scratch/dish"); h.lines.emplace("map_data_dish", "\"" + dish + "\"");
        using Codec = nodus::gpu::FrameTensorPacketTool;
        const int k = h.table(c, "Belongings packet"); h.row(c, k, "frame_tensor_packet", saved(Codec(0, 0, 64u << 20, Codec::Mode::encode)));
        const auto lane = [&](const char* label, int port, int bytes, bool out) {
            nodus::net::TcpByteStreamConfig config; config.id = "tcp_byte_stream"; config.port = std::uint16_t(port); config.maximum_frame_bytes = bytes < 0 ? 64u << 20 : std::size_t(bytes);
            config.pending_frames = out ? 1 : 4; (out ? config.send_bytes : config.receive_bytes) = bytes;
            const int t = h.table(c, dish + "/network/" + label); h.row(c, t, "tcp_byte_stream", saved(config)); nodus_headless_set_module_empty_input(c, t, 1); };
        lane("data_belongings", 19870, -1, true); lane("belongings_ask", 19871, 32, false);
        h.cable("@Belongings packet.frame_tensor_packet:tensor out > @" + dish + "/network/data_belongings.tcp_byte_stream:send", "bytes 8 slots 1 keep 1 type abstract-tensor dtype 16 empty skip");
    }
    h.lines.emplace("map_occupancy", occupancy); try_inventory(h); h.lines.erase("map_occupancy"); say("inventory"); h.lines.erase("map_data_dish"); h.lines.erase(head_key); try_objects(h); say("wall press, asker");
    try_finish(h); h.report_doubled_cables();
    const auto press = find(h.top, "Wall press"), walk = find(h.top, walker), inv = find(h.top, inventory), ground = find(h.top, "Pond ground");
    const int press_row = row_named(press, "wall_press"), walk_row = row_named(walk, "walk_collide"), inv_row = row_named(inv, "inventory"),
              ground_row = row_named(ground, "pond_ground");
    { const auto card = find(h.top, "clinical_lab/resident_rack/edit_clearance/edit-clearance.clearance");
      std::printf("card rows:");
      for (int r = 0; r < nodus_headless_get_module_row_count(card.g, card.t); ++r) {
        GP_CanvasModuleRowInfo info{}; char tool[512]{}; nodus_headless_get_module_row(card.g, card.t, r, &info, tool, sizeof(tool));
        if (*tool) std::printf(" %.40s", tool); }
      std::printf("\n"); }

    // Ports of this program: what the Game I/O board, the map machine and the camera would hold in the house.
    const auto contact = [](int row, int pin) { return GP_CANVAS_ROW_PORT_CONTACT_BASE + row * GP_CANVAS_ROW_PORT_STRIDE + pin; };
    const auto expose = [&](const Place& p, int row, int pin, const char* name, bool in, NodusHeadlessFifoConfig f) {
        const int port = nodus_headless_declare_canvas_port(p.g, name, in ? 1 : 0, 1), root = nodus_headless_canvas_root_module(p.g);
        const GP_CanvasEdgeDesc e = in ? GP_CanvasEdgeDesc{root, port, p.t, contact(row, pin)} : GP_CanvasEdgeDesc{p.t, contact(row, pin), root, port};
        const int id = nodus_headless_add_edge(p.g, &e, 0);
        if (root < 0 || port < 0 || id < 0 || !nodus_headless_configure_edge_fifo(p.g, id, &f)) throw std::runtime_error(std::string("port ") + name);
        // As the house's cables: the player's control wakes the walker, a pull does not hold the inventory back.
        if (in && !nodus_headless_set_port_empty(p.g, p.t, contact(row, pin), std::string(name) == "player" ? nodus::kPortEmptyAny : nodus::kPortEmptySkip)) throw std::runtime_error("port readiness");
    };
    const auto bytes = [](std::size_t n, int slots) { return NodusHeadlessFifoConfig{int32_t(n), slots, 0, -1, 2, 0, 0}; };
    const auto seated = state<WalkCollideSettings>(walk, walk_row);
    const int tail = WalkCollideTool::first_drive + 2 * int(seated.driven.size()) + 9 + (seated.separate_bake ? 4 : 0) + 2 * int(seated.actors.size()) +
                     (!seated.actors.empty() || seated.keyed_live_actors);        // walk_collide.h: aim_pin()
    const int fire_pin = tail + 1 + 1 + 3;                                        // walk_collide.h: live_fire_pin()
    expose(inv, inv_row, 11, "admitted_fire", true, bytes(sizeof(AdmittedFire), 8));
    // The inventory reads pulls only while its shot wire has room; the house cables it to the projectile trigger.
    expose(inv, inv_row, 12, "shots", false, bytes(kShot, 64));
    if (part != 4) expose(inv, inv_row, 17, "watched", true, bytes(8, 2));
    if (part != 4) expose(inv, inv_row, 18, "slots", false, bytes(sizeof(HotbarSlots), 8));
    expose(walk, walk_row, fire_pin, "live_fire", false, bytes(sizeof(LiveFireIntent), 8));
    expose(walk, walk_row, 7, "camera", false, {8, 4, 0, nodus_headless_abstract_tensor_type_id(), 2, 16, 0});

    std::vector<std::int64_t> held_state; std::vector<double> seen;   // eye, heading, then 16 of every pose
    double now = 0.; long orders = 0, refused = 0, late = 0; auto due = std::chrono::steady_clock::now(); int failed = 0;
    NodusShellInputV2 next{}; next.devices.mouse_captured = 1;
    const auto press_key = [&](int code) { next.devices.keys[code >> 6] |= std::uint64_t(1) << (code & 63); };
    const auto use = [&] { press_key(signals::key_e); };
    const auto pull = [&] { next.mouse_presses[0] = 1; };
    const auto number = [&](int n) { press_key(signals::key_1 + (n + 9) % 10); };
    long shots = 0, bars = 0; HotbarSlots bar{};
    const auto step = [&](double seconds, const std::function<void()>& each = {}) {
        const long n = std::lround(seconds * 60.);
        for (long i = 0; i < n; ++i) {
            if (!nodus_headless_canvas_port_publish(radio, nodus_shell_input_v2, &next, sizeof(next))) ++refused;
            next = {}; next.devices.mouse_captured = 1;
            if (!nodus_headless_step(h.top, 1. / 60.)) ++failed;
            std::this_thread::sleep_until(due += std::chrono::microseconds(16667));   // Free tables run in wall time
            if (due < std::chrono::steady_clock::now() - std::chrono::milliseconds(200)) { due = std::chrono::steady_clock::now(); ++late; }
            now += 1. / 60.;
            std::size_t used{};
            for (std::uint64_t t{}; nodus_headless_canvas_port_consume(walk.g, "camera", &t, sizeof(t), &used) && used == 8;) {
                NodusTensorDesc d{};
                if (nodus_tensor_describe(t, &d) == NODUS_OK) { seen.resize(d.shape[0]); nodus_tensor_read(t, 0, seen.data(), std::int64_t(seen.size() * 8)); }
                nodus_tensor_destroy(t);
            }
            for (std::uint64_t t{}; nodus_headless_canvas_port_consume(inv.g, "inventory_state", &t, sizeof(t), &used) && used == 8;) {
                NodusTensorDesc d{};
                if (nodus_tensor_describe(t, &d) == NODUS_OK) { held_state.resize(d.shape[0]); nodus_tensor_read(t, 0, held_state.data(), std::int64_t(held_state.size() * 8)); }
                nodus_tensor_destroy(t);
            }
            // The map machine's part: a pull of its local player's is admitted as that occupant's.
            for (LiveFireIntent f{}; nodus_headless_canvas_port_consume(walk.g, "live_fire", &f, sizeof(f), &used) && used == sizeof(f);) {
                const AdmittedFire a{0, f.eye, f.direction};
                std::printf("  %.2f s: the walker sent a pull, eye %.2f %.2f %.2f direction %.2f %.2f %.2f\n", now, f.eye[0], f.eye[1], f.eye[2], f.direction[0], f.direction[1], f.direction[2]);
                nodus_headless_canvas_port_publish(inv.g, "admitted_fire", &a, sizeof(a));
            }
            for (GroundState s{}; nodus_headless_canvas_port_consume(ground.g, "ground_state", &s, sizeof(s), &used) && used == sizeof(s);) orders += s.changed > 0;
            for (std::array<std::uint8_t, kShot> shot; nodus_headless_canvas_port_consume(inv.g, "shots", shot.data(), kShot, &used) && used == kShot;) ++shots;
            for (HotbarSlots b{}; nodus_headless_canvas_port_consume(inv.g, "slots", &b, sizeof(b), &used) && used == sizeof(b);) { bar = b; ++bars; }
            if (each) each();
        }
    };
    const auto stand_at = [&](double x, double y, double z, double yaw, double pitch) {
        WalkEdit e{WalkEdit::actor}; e.values = {x, y, z, yaw, pitch, 1.65};
        nodus_headless_canvas_port_publish(walk.g, "walk_edit", &e, sizeof(e));
        step(.25);
        std::printf("%.2f s player at %.2f %.2f %.2f, looking %.2f %.2f %.2f\n", now, seen[0], seen[1], seen[2], seen[3], seen[4], seen[5]);
    };
    const auto wall = [&] {
        for (auto& w : state<WallPressSettings>(press, press_row).walls) if (w.key == "rumpus_room/front") return w;
        throw std::runtime_error("no rumpus_room/front");
    };
    const auto tool = state<WallPressSettings>(press, press_row).tool;
    const auto hand = [&](const char* when) {
        if (held_state.size() < 3) { std::printf("%.2f s %s: no inventory state yet\n", now, when); return; }
        const auto items = std::size_t(held_state[0]), actors = std::size_t(held_state[1]), width = std::size_t(held_state[2]);
        const auto* f = held_state.data() + 3;              // held_by, installed, released, tool, requires_tool, wear, selected, slots
        std::printf("%.2f s %s: Room editor held by %lld, slots", now, when, (long long)f[tool]);
        for (std::size_t k = 0; k < width; ++k) std::printf(" %lld", (long long)f[6 * items + actors + k]);
        std::printf(", selected slot %lld\n", (long long)f[6 * items]);
    };
    const auto look = [&](const char* when) {
        const auto w = wall();
        const double part = seen.at(6 + 16 * 1676 + 14);
        const auto g = state<GroundSetup>(ground, ground_row);
        double face = 0.; int walls = 0;
        if (!g.saved_model.empty()) {
            GroundModel m;
            if (!unpack_ground_model(g.saved_cells, g.saved_model, m)) throw std::runtime_error("the ground's model did not read");
            for (auto& k : m.walls) { ++walls; face = k.high[2]; }
            std::printf("%.2f s %s: out %.4f m, told %.4f; main part at %.4f; ground: %d walls, face z %.4f, spoil %.4f cells, %zu cells\n", now, when,
                        w.moved, w.told, part, walls, face, m.spoil, m.cells.size());
        } else std::printf("%.2f s %s: out %.4f m, told %.4f; main part at %.4f; ground: as surveyed\n", now, when, w.moved, w.told, part);
        return w.moved;
    };
    const double quarter = 1.5707963267948966;
    step(2.);
    { const auto w = wall(); std::printf("tool index %lld; wall z %.3f, may go out %.2f in %.2f at %.4f m/s\n", (long long)tool, w.plane, w.forward, w.inward, w.speed); }
    const std::int64_t me = 1; nodus_headless_canvas_port_publish(inv.g, "watched", &me, sizeof(me));
    const auto items = [&] { return std::size_t(held_state.at(0)); };
    const auto show = [&](const char* when) {
        std::printf("%.2f s %s: chosen slot %lld, slots", now, when, (long long)bar.selected);
        for (auto k : bar.shown) std::printf(" %lld", (long long)k);
        std::printf("; %ld slot records so far\n", bars);
    };
    std::vector<std::array<double, 3>> centers;
    for (auto& line : h.lines_of("inventory_part")) { std::string id, name; double pose{}, bench{}; std::array<double, 3> c{};
        line >> std::quoted(id) >> std::quoted(name) >> pose >> bench >> c[0] >> c[1] >> c[2]; centers.push_back(c); }
    const auto held = [&](std::size_t item) { return held_state.at(3 + item) == 1; };
    int wrong = 0;
    const auto check = [&](bool ok, const char* what) { std::printf("%s  %s\n", ok ? "PASS" : "FAIL", what); wrong += !ok; };
    // Taken with E, standing where the ray reaches it, from the places round it.
    const auto take = [&](std::size_t item, double eye_height, const char* what) {
        const auto c = centers.at(item);
        for (double r : {.75, .55, .95, 1.2}) for (int a = 0; a < 12 && !held(item); ++a) {
            const double x = c[0] + r * std::cos(a * .5235987756), z = c[2] + r * std::sin(a * .5235987756);
            const double dx = c[0] - x, dy = c[1] - eye_height, dz = c[2] - z;
            stand_at(x, eye_height, z, std::atan2(dz, dx), std::atan2(dy, std::hypot(dx, dz)));
            use(); step(.4);
        }
        check(held(item), what);
        return held(item);
    };
    const auto move_wall = [&](double forward) {        // one pull: does the wall move, and does another stop it
        stand_at(21.3, 1.65, 4.48 - stand, quarter, 0.);
        const double from = wall().moved; pull(); step(2.);
        const double to = wall().moved; pull(); step(.5);
        const double stopped = wall().moved; step(1.);
        std::printf("  front wall %.4f -> %.4f m; stopped at %.4f, 1 s later %.4f\n", from, to, stopped, wall().moved);
        return std::pair{to - from, std::abs(wall().moved - stopped)};
    };
    if (!part) { step(.2); std::printf("laid and ticked; failed ticks: %d\n", failed); return failed != 0; }
    std::printf("camera record %zu numbers, refused input %ld, inventory state %zu\n", seen.size(), refused, held_state.size());
    if (seen.empty()) {
        const auto rx = find(h.top, dish + "/receiver"); std::string stick, io; h.lines_of("map_joystick_reader").front() >> std::quoted(stick) >> std::quoted(io);
        const auto g = find(h.top, io), j = find(h.top, stick);
        for (const auto& [p, n] : {std::pair{rx, "receiver"}, {j, "joystick"}, {g, "game io"}, {walk, "walker"}}) {
            int32_t mode = -1; nodus_headless_get_module_exec_mode(p.g, p.t, &mode);
            std::printf("  %s: mode %d", n, mode);
            for (int r = 0; r < nodus_headless_get_module_row_count(p.g, p.t); ++r) { GP_CanvasModuleRowInfo info{}; char t[512]{}; nodus_headless_get_module_row(p.g, p.t, r, &info, t, sizeof(t)); std::printf(" | %.60s", t); }
            std::printf("\n"); }
        return 3; }
    step(.5); show("start");
    if (part != 4) check(bar.actor == 1 && bar.selected == 1, "slot 1 is chosen from the start");
    if (part == 4) {
        using clock = std::chrono::steady_clock;
        const auto ms = [](clock::time_point a) { return std::chrono::duration<double, std::milli>(clock::now() - a).count(); };
        const std::string file = "F:/scratch/hl/hotbar-head.canvas";
        auto t0 = clock::now(); if (argc > 5) try_head(h, file);
        std::printf("the head laid with every item's picture in %.0f ms, %.2f MB saved\n", ms(t0), std::filesystem::file_size(file) / 1048576.);
        std::vector<std::uint8_t> plain(1280 * 720 * 4), out(plain.size());
        std::ifstream("F:/scratch/hl/frame.rgba", std::ios::binary).read((char*)plain.data(), plain.size());
        std::optional<NodusShellInputV2> hand_in; long heard = 0;
        NodusHeadlessGraph* head = nullptr; long frames = 0; std::uint64_t got = 0;
        const auto join = [&] { head = nodus_headless_create(); if (!nodus_headless_load_file(head, file.c_str())) throw std::runtime_error("the head did not load"); };
        const auto beat = [&] {                                  // the head's tick, after the house's
            if (!head) return;
            const std::uint64_t shape[]{720, 1280, 4}; auto p = nodus_tensor_create(NODUS_DTYPE_U8, 3, shape);
            nodus_tensor_write(p, 0, plain.data(), plain.size());
            if (!nodus_headless_canvas_port_publish(head, "picture", &p, 8)) nodus_tensor_destroy(p);
            if (hand_in) { nodus_headless_canvas_port_publish(head, nodus_shell_input_v2, &*hand_in, sizeof(NodusShellInputV2)); hand_in.reset(); }
            if (!nodus_headless_step(head, 1. / 60.)) ++failed;
            std::size_t used{};
            for (NodusShellInputV2 i{}; nodus_headless_canvas_port_consume(head, "house_input", &i, sizeof(i), &used) && used == sizeof(i);) ++heard;
            for (std::uint64_t t{}; nodus_headless_canvas_port_consume(head, nodus_shell_display, &t, 8, &used) && used == 8;) { if (got) nodus_tensor_destroy(got); got = t; ++frames; }
        };
        const auto picture = [&](const char* name) {              // what the window would show; counts what differs from the frame
            nodus_tensor_read(got, 0, out.data(), out.size());
            if (name) std::ofstream(std::string("F:/scratch/hl/") + name, std::ios::binary).write((const char*)out.data(), out.size());
            long n = 0; for (std::size_t i = 0; i < out.size(); i += 4) n += std::memcmp(&out[i], &plain[i], 3) != 0; return n;
        };
        join(); step(4., beat);
        check(frames > 150, "pictures pass through the head"); const long empty = picture("hotbar-empty.rgba");
        check(empty > 10000, "the head has asked and the empty bar is drawn");
        take(tool, 4.65, "E takes the Room editor"); take(388, 4.65, "E takes the shovel"); take(365, 4.65, "E takes the 9 mm pistol");
        step(1., beat); picture("hotbar-three.rgba"); const auto three = out;
        number(2); step(.5, beat); picture("hotbar-key2.rgba"); check(out != three, "key 2 changes the drawn bar");
        const auto last = out;
        nodus_headless_destroy(head); head = nullptr; step(1.);
        join(); step(4., beat); picture(nullptr); check(out == last, "a head that comes later is shown the same bar, nothing having changed");
        // The page of what is carried, by the head's own keys and mouse.
        const auto shell = [&](int key, double dx, double dy, bool click) { NodusShellInputV2 i{}; i.devices.mouse_captured = 1; i.devices.mouse_dx = dx; i.devices.mouse_dy = dy; i.mouse_presses[0] = click;
            if (key) i.devices.keys[key >> 6] |= std::uint64_t(1) << (key & 63); hand_in = i; step(.1, beat); };
        const auto in_hand = [&] { const auto* f = held_state.data() + 3; const auto n = std::size_t(held_state[0]), actors = std::size_t(held_state[1]); return f[6 * n + actors + std::size_t(f[6 * n]) - 1] - 1; };
        shell(26, 0, 0, false); check(heard == 1, "closed, a key goes on to the house"); shell(0, 0, 0, false); heard = 0;
        shell(12, 0, 0, false); shell(0, 0, 0, false); step(.3, beat); picture("carried.rgba"); check(out != last, "I opens the page"); check(heard == 1, "the house is told only that every key is let go");
        const std::int64_t first = std::min({std::int64_t(tool), std::int64_t(365), std::int64_t(388)}), was = in_hand();
        shell(0, -640 + 112 + 60, -360 + 34 + 60, false); shell(0, 0, 0, true); step(.5, beat); picture("carried-first.rgba");
        std::printf("  in the hand: item %lld, then %lld; the first tile is item %lld\n", (long long)was, (long long)in_hand(), (long long)first);
        check(was != first && in_hand() == first, "a click on the first tile has it in the hand");
        shell(0, 176, 0, false); shell(0, 0, 0, true); step(.5, beat); check(in_hand() != first, "and one on the second, that one");
        shell(12, 0, 0, false); shell(0, 0, 0, false); step(.3, beat); picture("carried-closed.rgba"); long rows = 0; for (std::size_t i = 0; i < 1280 * 300 * 4; ++i) rows += out[i] != plain[i];
        check(rows == 0, "I closes it: the camera's picture is back");
        nodus_headless_destroy(head); head = nullptr; step(1.);
    }
    // 1. The Room editor and nothing else, with no inventory order made by hand.
    if (part < 4) {
    if (!take(tool, 4.65, "E takes the Room editor in the shed")) return 1;
    show("the Room editor taken"); check(bar.shown[0] == tool + 1, "it is in slot 1, the chosen one");
    if (part == 1) { const auto [m, s1] = move_wall(1); check(m > .05, "a pull moves the front wall"); check(s1 < 1e-9, "a second pull stops it"); }
    if (part < 3) {
    // 2. The shovel taken second: the keys choose between the two.
    const std::size_t shovel = 388;
    if (!take(shovel, 4.65, "E takes the shovel in the shed")) return 1;
    show("the shovel taken"); check(bar.selected == 1 && bar.shown[1] == std::int64_t(shovel) + 1, "it is in slot 2, slot 1 still chosen");
    number(2); step(.25); show("key 2"); check(bar.selected == 2, "key 2 chooses the shovel");
    if (part == 1) { const auto [m, s1] = move_wall(1); check(std::abs(m) < 1e-9, "with the shovel in the hand a pull leaves the wall alone"); }
    const auto soil = [&] { const auto g = state<GroundSetup>(ground, ground_row); GroundModel m;
        if (g.saved_model.empty() || !unpack_ground_model(g.saved_cells, g.saved_model, m)) return std::pair{0., 0.};
        double mass = 0.; for (auto& c : m.cells) mass += c.mass; return std::pair{mass, m.spoil}; };
    // 3. The shovel in the garden: E opens the turf and digs, the trigger fills.
    if (part == 2) {
    bool dug = false; double where[2]{};
    for (const auto& [x, z] : std::vector<std::pair<double, double>>{{39.4, -2.6}, {38.6, -2.6}, {39.4, -4.5}, {38.6, 1.5}, {41, 2.2}, {44, 2.4}, {45.8, -2.6}}) {
        stand_at(x, 4.65, z, 0., -1.2); const auto before = soil(); const long at = orders;
        for (int n = 0; n < 3; ++n) { use(); step(.6); }
        const auto after = soil();
        std::printf("  at %.1f %.1f: soil %.4f -> %.4f cells, spoil %.4f -> %.4f, %ld ground reports\n", x, z, before.first, after.first, before.second, after.second, orders - at);
        if (after.second > before.second + .5) { dug = true; where[0] = x; where[1] = z; break; }
    }
    check(dug, "the shovel digs with E");
    if (dug) { const auto before = soil(); pull(); step(1.); const auto after = soil();
        std::printf("  a pull: spoil %.4f -> %.4f cells\n", before.second, after.second); check(after.second < before.second - .1, "the shovel's pull fills"); 
        number(1); step(.25); const auto b = soil(); use(); step(.6); check(std::abs(soil().second - b.second) < 1e-9, "with the Room editor in the hand E digs nothing"); }
    }
    if (part == 1) { number(1); step(.25); show("key 1"); const auto [m, s1] = move_wall(1); check(m > .05, "key 1: the Room editor moves the wall again"); check(s1 < 1e-9, "and stops it"); }
    }
    // 4. A pistol, second: key 2, one shot, loaded once.
    if (part == 3) {
    const std::size_t pistol = 365;
    if (take(pistol, 4.65, "E takes the 9 mm pistol in the garage")) {
        show("the pistol taken");
        stand_at(28.2, 4.65, -1.5, 0., 0.); long s0 = shots;
        number(5); step(.25); pull(); step(.5); show("key 5, an empty slot"); check(shots == s0, "an empty slot fires nothing");
        number(2); step(.25); show("key 2"); pull(); step(.5); check(shots == s0 + 1, "key 2, a pull: one shot");
        pull(); step(.5); check(shots == s0 + 1, "a second pull: it is empty");
    }
    // 5. Keys far past what an unread receipt port would hold.
    for (int n = 0; n < 200; ++n) { number(1 + n % 2); step(2. / 60.); step(1. / 60.); }
    number(10); step(.25); show("200 key presses, then 0"); check(bar.selected == 10, "after 200 presses key 0 still chooses slot 10");
    const long quiet = bars; step(3.); check(bars == quiet, "no slot record while nothing changes");
    }
    }
    std::printf("wrong: %d; failed ticks: %d; refused input records: %ld; times behind the clock: %ld\n", wrong, failed, refused, late);
    return 0;
} catch (const std::exception& e) { std::printf("REFUSED: %s\n", e.what()); return 1; }
