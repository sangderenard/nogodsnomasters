// A browser player (a stand-in for the browser's own camera reader, everything else the real rows): enters, takes, chooses, works and leaves.
// Grown from keys.cpp: the number keys through the real antenna receiver, joystick reader and Game I/O chip, in the press graph: the package's real walker, inventory, ground, wall press and
// Room edit card with its chip, each laid by the builder's own function. This program is only the host: it ticks its graph,
// puts the player's controls on ports and reads the rows' saved states.
#include "tools/house_build/house_build.h"
#include "house/wall_press.h"
#include "house/walk_collide.h"
#include "house/inventory.h"
#include "house/house_map.h"
#include "house/pond_ground.h"
#include "tool_api.h"
#include "tool_registry.h"
#include "frame_tensor_packet_tool.h"
#include "tcp_byte_stream_tool.h"
#include "house/archive_job_binding.h"
#include "house/playback_signals.h"
#include "house/avatar_projector.h"
#include "house/panorama_places.h"
#include "house/vcr_capture.h"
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
namespace house_build { void try_controls(HouseBuild&); void try_finish(HouseBuild&); void try_head_stream(HouseBuild&, NodusHeadlessGraph*); void try_head(HouseBuild&, const std::string&); void try_objects(HouseBuild&); void try_sockets(HouseBuild&); void try_ground(HouseBuild&); void try_walker(HouseBuild&); void try_inventory(HouseBuild&); void try_map(HouseBuild&); }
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
// What the browser's picture board would hold: it reads the visitor's camera and nothing else.
struct Cameras { std::vector<MapActorMovement> all; } cameras;
class CameraReader final : public ITool {
public:
    const char* id_cstr() const noexcept override { return "scratch.browser.source"; }
    const char* name_cstr() const noexcept override { return "Scratch browser source"; }
    void initialize(const ToolInitContext&) override {} void shutdown() override {} void tick(double, HostAPI&) override {} void render(RenderContext&) override {}
    int32_t row_port_count() const override { return 11; }
    ToolRowPort row_port(int32_t) const override { return {}; }
    void execute_stack(ToolStackContext& c) override {
        c.succeeded = true; if (!c.row_ports) return;
        std::size_t n{}; for (MapActorMovement m{}; c.row_ports->consume(c.row_ports->host, 6, &m, sizeof(m), &n) && n == sizeof(m);) cameras.all.push_back(m);
    }
};
constexpr std::size_t kShot = sizeof(ActorShotRequest);
int main(int argc, char** argv) try {
    using namespace house_build;
    setvbuf(stdout, nullptr, _IONBF, 0);
    const int part = argc > 4 ? std::atoi(argv[4]) : 0;
    const double stand = argc > 3 ? std::atof(argv[3]) : 1.5;     // the eye, this far before the wall
    HouseBuild h;
    h.package = argv[1]; h.library = argv[2]; h.home = argv[2];
    const std::set<std::string> leave{"map_avatar_circulation_law", "monitor", "map_walk_ai", "map_projectile_trigger", "map_projectile_trigger_board",
        "map_view_rack", "map_data_dish", "map_avatar_learning", "map_hal_panel", "map_curtain_solver", "map_desk_timing", "house_power_kernel",
        "map_photo_desk", "map_photo_rack", "map_pond_float", "map_antenna_driver", "map_video_matrix", "map_video_lab_tv", "map_native_head_peer", "map_compute_board", "pond_structure_cards"};
    std::ifstream scene(h.package / "studio-property.sdl.txt");
    for (std::string line; std::getline(scene, line);) {
        std::istringstream s(line); std::string key, rest;
        if (!(s >> key)) continue;
        std::getline(s >> std::ws, rest);
        if (key == "map_chip" && rest != "\"nodus\" \"pather\"") continue;
        // The browser players' place of entry, and the two tools beside it.
        const bool wall_run = part == 1;
        if (key == "map_occupant" && rest.starts_with("\"Player\"")) rest = wall_run ? "\"Player\" \"rumpus_room\" 1 21.3 1.65 2.98" : "\"Player\" \"private_garden\" 1 39.4 4.65 -2.6";
        if (key == "camera") rest = wall_run ? "21.3 1.65 2.98 21.3 1.65 3.98 62.0 1.64" : "39.4 4.65 -2.6 40.4 4.65 -2.6 62.0 1.64";
        if (key == "inventory_part" && rest.find("\"Room editor\"") != std::string::npos) rest = std::string("\"garden_shed/room_editor/room-tool.grip\" \"Room editor\" 424 0 ") + (wall_run ? "22.3 1.65 2.98" : "39.4 4.65 -1.6") + " 0 0 0 0.16 0 0 \"\"";
        if (key == "inventory_part" && rest.find("\"Garden shovel\"") != std::string::npos) rest = std::string("\"garden_shed/shovel/garden-shovel.handle\" \"Garden shovel\" 429 0 ") + (wall_run ? "20.3 1.65 2.98" : "39.4 4.65 -3.6") + " 0 0 0 0.16 0 0 \"\"";
        if (leave.contains(key) || (key == "map_socketed_board" && rest.find("edit-clearance") == std::string::npos)) continue;
        h.lines.emplace(key, rest); h.ordered.emplace_back(key, rest);
    }
    h.top = nodus_headless_create();
    h.house = h.machine(h.top, "house");
    std::string walker, inventory;
    h.lines_of("map_walk_board").front() >> std::quoted(walker);
    h.lines_of("map_inventory_board").front() >> std::quoted(inventory);
    {   // The boards other parts of the builder lay: the map chip's table, the avatar projector, the visitor's camera reader, the recorder's decision row.
        std::string circuit, board, chip, topology, schema, rack, recorder, resident, projector;
        h.lines_of("map_machine").front() >> std::quoted(circuit) >> std::quoted(board) >> std::quoted(chip) >> std::quoted(topology) >> std::quoted(schema);
        h.lines_of("map_compute_rack").front() >> std::quoted(rack); h.lines_of("map_video_lab_vcr").front() >> std::quoted(recorder);
        h.lines_of("map_resident_rack").front() >> std::quoted(resident) >> std::quoted(projector);
        auto* m = h.machine(h.house, circuit); const int t = h.table(m, circuit + "/" + chip);
        std::ifstream in(h.packaged(schema)); std::string head, name, rest; std::getline(in, head); std::getline(in, name); std::getline(in, rest, '\0');
        h.table_class(m, t, head + "\n" + name + "\n" + kPowerBoardFields + rest); h.power_board(m, t, latch_settings(3, 1., 0., 1), {});
        auto* r = h.machine(h.house, rack); const int s = h.table(r, rack + "/Browser preview source");
        ToolRegistry::Entry e; e.id = "scratch.browser.source"; e.name = e.id; e.factory = [] { return std::unique_ptr<ITool, std::function<void(ITool*)>>(new CameraReader, [](ITool* x) { delete x; }); };
        if (!tool_registry_global().register_tool(e)) throw std::runtime_error("no camera reader");
        h.row(r, s, "browser_phong_preview_source", saved(ArchiveJobBinding{"scratch.browser.source", true})); nodus_headless_set_module_empty_input(r, s, 1);
        auto* v = h.machine(h.house, recorder); const int d = h.table(v, recorder + "/Remote decision");
        h.row(v, d, "remote_session", saved(VcrSettings{(h.home / "vcr").generic_string()})); nodus_headless_set_module_empty_input(v, d, 1);
        std::filesystem::create_directories(h.home / "vcr" / "places");
        const int pl = h.table(v, recorder + "/Places");
        h.row(v, pl, "panorama_places", saved(PanoramaPlacesSettings{(h.home / "vcr" / "places" / "places.txt").generic_string(), (h.home / "vcr").generic_string()}));
        nodus_headless_set_module_empty_input(v, pl, 1);
        AvatarProjectorSettings poses; poses.poses.resize(32);
        for (auto& line : h.lines_of("map_avatar_pose")) { std::size_t k{}; std::int32_t p{}; if (line >> k >> p) poses.poses.at(k) = p; }
        auto* a = h.machine(h.house, projector); const int b = h.table(a, "Avatar Projector board");
        h.row(a, b, "avatar_projector", saved(poses)); nodus_headless_set_module_empty_input(a, b, 1);
    }
    const auto say = [](const char* what) { std::printf("laid: %s\n", what); };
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
    try_map(h); say("house map");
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
    try_inventory(h); h.lines.erase("map_data_dish"); say("inventory"); h.lines.erase(head_key); try_objects(h); say("wall press, asker");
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
    // The inventory reads pulls only while its shot wire has room; the house cables it to the projectile trigger.
    // The Room edit card is on its machine's rear rocker: this program holds the mains it would have from the house's power.
    // The last stage's own wiring, from the switch on: the same words as wire_rocker_circuits.
    { const std::string c = "clinical_lab/resident_rack/edit_clearance/edit-clearance.clearance", w = "bytes 8 slots 2 keep 2 empty skip";
      h.split(c + " mains", "power_switch", {"load"}, 8, false, true);
      for (const auto& t : {c + " mains", c}) h.cable("@" + c + " mains.power_switch:load > @" + t + ".power_latch:supply", w); }
    const auto card = find(h.top, "clinical_lab/resident_rack/edit_clearance/edit-clearance.clearance mains"); const int card_switch = row_named(card, "power_switch");
    expose(card, card_switch, 0, "card_mains", true, bytes(8, 2));
    const auto mains = [&](double volts) { if (!nodus_headless_canvas_port_publish(card.g, "card_mains", &volts, 8)) throw std::runtime_error("no mains"); };
    mains(120.);
    expose(inv, inv_row, 12, "shots", false, bytes(kShot, 64));
    if (part != 4) expose(inv, inv_row, 17, "watched", true, bytes(8, 2));
    if (part != 4) expose(inv, inv_row, 18, "slots", false, bytes(sizeof(HotbarSlots), 8));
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

    // ---- the browser player ----
    std::string circuit, board, chip; h.lines_of("map_machine").front() >> std::quoted(circuit) >> std::quoted(board) >> std::quoted(chip);
    const auto map = find(h.top, circuit + "/" + chip); const int map_row = row_named(map, "house_map"); (void)map_row;
    const auto column = [&](const char* name) { std::uint64_t n{}; const char* kind{}; auto* p = nodus_headless_module_object_field(map.g, map.t, name, &n, &kind); if (!p) throw std::runtime_error(name); return p; };
    const auto slot = [&](const std::string& who) { const auto* id = (const std::int64_t*)column("occupant_identity");
        for (int i = 0; i < 32; ++i) { std::string n; for (int k = 0; k < 64 && id[i * 64 + k]; ++k) n += char(id[i * 64 + k]); if (n == who) return i; } return -1; };
    std::array<char, 64> visitor{}; std::snprintf(visitor.data(), 64, "web-scratch"); std::uint64_t session = 41; double yaw = 0., pitch = 0.;
    const auto send = [&](const PlaybackEvent& e) { if (!nodus_headless_canvas_port_publish(walk.g, "playback_events", &e, sizeof(e))) { std::printf("event refused\n"); ++failed; } };
    const auto enter = [&](double at_yaw) { ++session; send(playback_mode_event(PlaybackEvent::live_enter, {0, playback_panorama_frame, {}, visitor}, session)); step(1.); yaw = at_yaw; pitch = 0.; };
    const auto leave_house = [&] { send(playback_mode_event(PlaybackEvent::live_leave, {0, playback_panorama_frame, {}, visitor}, session)); step(1.); };
    const auto act = [&](std::int64_t flags, double dy = 0., double dp = 0.) { KeyedActorControl c{visitor, {}}; c.control[4] = dy; c.control[5] = -dp; c.control[6] = double(flags); c.control[7] = 1.; send(playback_control_event(c, session)); };
    const auto face = [&](double y, double p) { act(0, y - yaw, p - pitch); yaw = y; pitch = p; step(.2); };
    const auto owner = [&](std::size_t item) { return held_state.at(3 + item); };
    const auto chosen = [&](int who) { return held_state.at(3 + 6 * items() + who); };
    const std::size_t shovel = 388;
    const auto tell = [&](const char* when) { std::printf("%.2f s %s: Room editor held by %lld, shovel by %lld; visitor's slot %lld, the window player's %lld; %zu camera records\n", now, when,
        (long long)owner(tool), (long long)owner(shovel), (long long)chosen(std::max(0, slot("web-scratch"))), (long long)chosen(0), cameras.all.size()); };
    // The window's player goes to the shed; its own hand stays empty throughout.
    stand_at(19.0, 4.65, -20.7, 0., 0.);
    const double start = part == 1 ? quarter : 0.;
    enter(start);
    const int who = slot("web-scratch"); std::printf("the visitor's seat: %d\n", who);
    check(who > 0, "the map seats the browser player");
    check(!cameras.all.empty() && cameras.all.back().keyed == 1 && int(cameras.all.back().actor_slot) == who, "their camera comes back to the browser's board");
    if (!cameras.all.empty()) std::printf("  eye %.2f %.2f %.2f looking %.2f %.2f %.2f\n", cameras.all.back().eye[0], cameras.all.back().eye[1], cameras.all.back().eye[2], cameras.all.back().direction[0], cameras.all.back().direction[1], cameras.all.back().direction[2]);
    // The tools lie 1 m to either side at eye height.
    const double left = start + quarter, right = start - quarter;
    const auto toward = [&](std::size_t item) { const auto c = centers.at(item); const auto e = cameras.all.back().eye; face(std::atan2(c[2] - e[2], c[0] - e[0]), std::atan2(c[1] - e[1], std::hypot(c[0] - e[0], c[2] - e[2]))); };
    (void)left; (void)right;
    const auto grab = [&](std::size_t item) { toward(item); act(signals::player_pickup); step(.5); };
    const auto fire = [&] { act(signals::player_fire); };
    const auto choose = [&](int n) { act(std::int64_t(n) << signals::player_slot_shift); step(.25); };
    grab(part == 1 ? std::size_t(tool) : shovel); tell("first tool"); check(owner(part == 1 ? std::size_t(tool) : shovel) == who + 1, "their E takes the first tool into their own hand");
    grab(part == 1 ? shovel : std::size_t(tool)); tell("second tool"); check(owner(part == 1 ? shovel : std::size_t(tool)) == who + 1, "and the second");
    check(chosen(who) == 1 && chosen(0) == 1, "slot 1 is chosen for both players");
    if (part == 1) {
        const auto pull_wall = [&](double run) { const double a = wall().moved; fire(); step(run); return wall().moved - a; };
        face(quarter, 0.);
        double m = pull_wall(2.); std::printf("  the wall moved %.4f m\n", m); check(m > .05, "their pull moves the front wall");
        fire(); step(.5); double at = wall().moved; step(1.); check(std::abs(wall().moved - at) < 1e-9, "a second pull stops it");
        for (double dark : {.4, 1.5}) {   // the card's rocker goes off while the wall moves, and on again
            fire(); step(.5); const double x = wall().moved; mains(0.); step(dark); const double y = wall().moved; step(.5); check(std::abs(wall().moved - y) < 1e-9, "with its card dark the wall stands");
            mains(120.); step(1.); const double z = wall().moved; std::printf("  card dark %.2f s: %.4f, %.4f, then %.4f m\n", dark, x, y, z); check(z > y + .01, "with the card back the press goes on");
            fire(); step(.5); }
        choose(2); tell("key 2"); check(chosen(who) == 2, "key 2 chooses their second slot"); check(chosen(0) == 1, "the window player's slot is left alone");
        m = pull_wall(1.); check(std::abs(m) < 1e-9, "with the shovel in their hand a pull leaves the wall alone");
        choose(1); m = pull_wall(1.); std::printf("  the wall moved %.4f m\n", m); check(m > .02, "key 1: the Room editor again");
        choose(2); step(.3); at = wall().moved; step(1.); check(std::abs(wall().moved - at) < 1e-9, "putting the tool away stops the wall they set moving");
        // The window's player, with nothing in the hand, pulls: nothing.
        pull(); step(1.); check(std::abs(wall().moved - at) < 1e-9, "the window player's empty hand moves nothing");
        choose(1); m = pull_wall(.5); check(m > .01, "moving again before they leave");
    } else {
        const auto soil = [&] { const auto g = state<GroundSetup>(ground, ground_row); GroundModel m;
            if (g.saved_model.empty() || !unpack_ground_model(g.saved_cells, g.saved_model, m)) return std::pair{0., 0.};
            double mass = 0.; for (auto& c : m.cells) mass += c.mass; return std::pair{mass, m.spoil}; };
        bool dug = false;
        for (double y : {0., .5, -.5, 1., 3.1}) { face(y, -1.2); const auto a = soil(); for (int n = 0; n < 3; ++n) { act(signals::player_pickup); step(.6); } const auto b = soil();
            std::printf("  looking %.1f: soil %.4f -> %.4f cells, spoil %.4f -> %.4f\n", y, a.first, b.first, a.second, b.second); if (b.second > a.second + .5) { dug = true; break; } }
        check(dug, "their shovel digs with E");
        auto a = soil(); fire(); step(1.); auto b = soil(); std::printf("  a pull: spoil %.4f -> %.4f cells\n", a.second, b.second); check(b.second < a.second - .1, "their pull fills");
        choose(2); a = soil(); act(signals::player_pickup); step(.6); b = soil(); check(std::abs(a.second - b.second) < 1e-9, "with the Room editor in their hand E digs nothing");
    }
    // The page's "I": a carried item asked for by its number, above the action flags.
    act((signals::player_first_item + std::int64_t(shovel)) << signals::player_slot_shift); step(.4); check(chosen(who) == (part == 1 ? 2 : 1), "the shovel asked for by its number is in the hand");
    step(1.5);
    leave_house(); tell("left"); check(owner(tool) == 0 && owner(shovel) == 0, "both tools are back where they are kept");
    if (part == 1) { const double at = wall().moved; step(1.); check(std::abs(wall().moved - at) < 1e-9, "the wall they left moving has stopped"); }
    enter(start); cameras.all.size(); const int again = slot("web-scratch"); grab(part == 1 ? std::size_t(tool) : shovel); tell("back again");
    check(owner(part == 1 ? std::size_t(tool) : shovel) == again + 1, "coming back, they can take it again");
    std::printf("wrong: %d; failed ticks: %d; refused input records: %ld; times behind the clock: %ld\n", wrong, failed, refused, late);
    return 0;
} catch (const std::exception& e) { std::printf("REFUSED: %s\n", e.what()); return 1; }
