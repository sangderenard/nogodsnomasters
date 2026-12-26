// The Room editor against one real wall, in a graph of its own: the package's real walker, inventory, ground, wall press and
// Room edit card with its chip, each laid by the builder's own function. This program is only the host: it ticks its graph,
// puts the player's controls on ports and reads the rows' saved states.
#include "tools/house_build/house_build.h"
#include "house/wall_press.h"
#include "house/walk_collide.h"
#include "house/inventory.h"
#include "house/house_map.h"
#include "house/pond_ground.h"
#include "tool_api.h"
#include "port_empty.h"
#include <cstdio>
#include <cmath>
#include <fstream>
#include <functional>
#include <set>
namespace house_build { void try_objects(HouseBuild&); void try_sockets(HouseBuild&); void try_ground(HouseBuild&); void try_walker(HouseBuild&); void try_inventory(HouseBuild&); }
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
    const double stand = argc > 3 ? std::atof(argv[3]) : 1.5;     // the eye, this far before the wall
    HouseBuild h;
    h.package = argv[1]; h.library = argv[2]; h.home = argv[2];
    const std::set<std::string> leave{"map_chip", "map_video_lab_vcr", "map_walk_ai", "map_projectile_trigger", "map_projectile_trigger_board",
        "map_view_rack", "map_data_dish", "map_avatar_learning", "map_hal_panel", "map_curtain_solver", "map_desk_timing", "house_power_kernel",
        "map_photo_desk", "map_photo_rack", "map_pond_float", "map_compute_rack", "map_compute_board", "pond_structure_cards"};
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
    try_ground(h); say("ground"); try_sockets(h); say("Room edit card"); 
    // In the house other builders have already given this machine a port; without one it has no boundary table.
    if (nodus_headless_declare_canvas_port(h.machine(h.house, walker.substr(0, walker.rfind('/'))), "scratch", 1, 1) < 0) throw std::runtime_error("no boundary");
    try_walker(h); say("walker");
    try_inventory(h); say("inventory"); try_objects(h); say("wall press, asker");
    h.report_doubled_cables();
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
    expose(walk, walk_row, 6, "player", true, bytes(sizeof(PlayerControl), 8));
    expose(walk, walk_row, fire_pin, "live_fire", false, bytes(sizeof(LiveFireIntent), 8));
    expose(walk, walk_row, 7, "camera", false, {8, 4, 0, nodus_headless_abstract_tensor_type_id(), 2, 16, 0});

    std::vector<std::int64_t> held_state; std::vector<double> seen;   // eye, heading, then 16 of every pose
    double now = 0.; long orders = 0; int failed = 0;
    PlayerControl next{0, 0, 0, 0, 0, 0, 0, 1};
    const auto step = [&](double seconds, const std::function<void()>& each = {}) {
        const long n = std::lround(seconds * 60.);
        for (long i = 0; i < n; ++i) {
            nodus_headless_canvas_port_publish(walk.g, "player", &next, sizeof(next));
            next = {0, 0, 0, 0, 0, 0, 0, 1};
            if (!nodus_headless_step(h.top, 1. / 60.)) ++failed;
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
    hand("start"); look("start");
    // Taken from its place with the use key, as the player does.
    const auto holds = [&] { return !held_state.empty() && held_state[3 + tool] == 1; };
    for (const auto& [x, z] : std::vector<std::pair<double, double>>{{17.6, -20.6}, {17.5, -20.75}, {17.84, -20.5}, {17.7, -20.7}, {17.6, -20.9}}) {
        const double dx = 17.84 - x, dy = 4.025 - 4.65, dz = -21.2496 - z;
        stand_at(x, 4.65, z, std::atan2(dz, dx), std::atan2(dy, std::hypot(dx, dz)));
        next[6] = 16; step(.5);
        hand("after a use at the tool");
        if (holds()) break;
    }
    if (!holds()) throw std::runtime_error("the Room editor was not taken");
    stand_at(21.3, 1.65, 4.48 - stand, quarter, 0.);
    if (nodus_headless_get_row_state(inv.g, inv.t, inv_row, nullptr, 0, nullptr) < 0) return 1;
    next[6] = 32; step(1.);
    look("1 s after a pull, slot not selected");
    { InventoryOrder o{1, 0, 5, tool}; nodus_headless_canvas_port_publish(inv.g, "inventory_order", &o, sizeof(o)); step(.25); }
    hand("after the order that puts it in the hand (inventory_order, action 5)");
    std::printf("--- one pull\n"); next[6] = 32;
    double first = 0., last = look("before"); double t0 = now;
    for (int s = 0; s < 10; ++s) { step(1.); const double m = look(""); if (s == 0) { first = m; t0 = now; } last = m; }
    std::printf("speed out, 1 s to 10 s: %.5f m/s\n", (last - first) / (now - t0));
    std::printf("--- a second pull\n"); next[6] = 32; step(.25);
    const double a = look("stopped"); step(3.); const double b = look("3 s later");
    std::printf("moved while stopped: %.6f m\n", b - a);
    std::printf("--- a use\n"); next[6] = 16; step(1.);
    first = look(""); t0 = now;
    for (int s = 0; s < 8; ++s) { step(1.); last = look(""); }
    std::printf("speed in: %.5f m/s\n", (last - first) / (now - t0));
    double home = -1.; for (int s = 0; s < 60 * 45; ++s) { step(1. / 60.); if (home < 0. && s % 6 == 0 && wall().moved <= .0005) { home = now; look("back where it was built"); } if (s % 600 == 599) look("still going in"); }
    look("45 s later, nobody touched it");
    std::printf("ground reports that changed cells: %ld; failed ticks: %d\n", orders, failed);
    return 0;
} catch (const std::exception& e) { std::printf("REFUSED: %s\n", e.what()); return 1; }
