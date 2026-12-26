// The rear rockers in a graph of their own: every board laid by the builder's own function, fed by the builder's own power machine, pressed
// through the real control desk. This program is only the host: it ticks its graph, aims presses and reads the tables' `powered` field.
#include "tools/house_build/house_build.h"
#include "house/board_controls.h"
#include "house/walk_collide.h"
#include "house/pixel_frame.h"
#include "tool_api.h"
#include <cstdio>
#include <fstream>
#include <functional>
#include <chrono>
#include <thread>
#include <set>
#include <algorithm>
namespace house_build { void try_tv(HouseBuild&, const std::string&); void try_walker(HouseBuild&); void try_ai(HouseBuild&); void try_controls(HouseBuild&); void try_sockets(HouseBuild&);
    void try_photo_rack(HouseBuild&); void try_desk(HouseBuild&); }
using namespace studio::machines; using namespace house_build;
struct Place { NodusHeadlessGraph* g{}; int t = -1; };
static Place find(NodusHeadlessGraph* top, const std::string& name) { Place p; p.t = nodus_headless_find_place(top, ("@" + name).c_str(), &p.g); return p; }
static int row_named(const Place& p, const std::string& name) {
    for (int r = 0; r < nodus_headless_get_module_row_count(p.g, p.t); ++r) { GP_CanvasModuleRowInfo info{}; char tool[512]{};
        nodus_headless_get_module_row(p.g, p.t, r, &info, tool, sizeof(tool)); if (std::string(tool).starts_with(name)) return r; }
    return -1;
}
template <class S> S state(const Place& p, int r) {
    size_t n{}; nodus_headless_get_row_state(p.g, p.t, r, nullptr, 0, &n); std::vector<std::uint8_t> b(n);
    if (!n || !nodus_headless_get_row_state(p.g, p.t, r, b.data(), b.size(), &n)) throw std::runtime_error("no state");
    MemoryInputArchive in(b); S s; if (!s.deserialize(in)) throw std::runtime_error("state refused"); return s;
}
static int latched(const Place& p) {   // power_latch.cpp: magic, version, mode, on, off, good turns, latched
    const int r = row_named(p, "power_latch"); size_t n{}; std::uint8_t b[64]{};
    if (r < 0 || !nodus_headless_get_row_state(p.g, p.t, r, b, sizeof(b), &n) || n < 36) return -1;
    std::uint32_t v{}; std::memcpy(&v, b + 32, 4); return int(v);
}
static int wrong = 0;
static void check(bool ok, const std::string& what) { std::printf("%s %s\n", ok ? "PASS" : "FAIL", what.c_str()); wrong += !ok; }
int main(int argc, char** argv) try {
    setvbuf(stdout, nullptr, _IONBF, 0);
    HouseBuild h; h.package = argv[1]; h.library = argv[2]; h.home = argv[2];
    const std::set<std::string> leave{"map_avatar_circulation_law", "monitor", "map_projectile_trigger", "map_projectile_trigger_board", "map_view_rack", "map_data_dish",
        "map_avatar_learning", "map_hal_panel", "map_curtain_solver", "map_desk_timing", "map_pond_float", "map_native_head_peer", "map_compute_board", "pond_structure_cards",
        "map_video_lab_vcr", "map_sheet_motion", "map_panel_order", "map_freight_board", "map_inventory_board", "map_blueprint", "map_occupancy", "map_projectile"};
    std::ifstream scene(h.package / "studio-property.sdl.txt");
    for (std::string line; std::getline(scene, line);) {
        std::istringstream s(line); std::string key, rest; if (!(s >> key)) continue; std::getline(s >> std::ws, rest);
        if (key == "map_chip" && rest != "\"nodus\" \"pather\"") continue;
        if (leave.contains(key) || (key == "map_socketed_board" && rest.find("edit-clearance") == std::string::npos)) continue;
        h.lines.emplace(key, rest); h.ordered.emplace_back(key, rest);
    }
    h.top = nodus_headless_create(); h.house = h.machine(h.top, "house");
    const auto say = [](const char* what) { std::printf("laid: %s\n", what); };
    const auto drop = [&](const char* key) { std::vector<std::string> kept; for (auto [a, b] = h.lines.equal_range(key); a != b; ++a) kept.push_back(a->second); h.lines.erase(key); return kept; };
    const auto back = [&](const char* key, const std::vector<std::string>& kept) { for (auto& k : kept) h.lines.emplace(key, k); };
    const auto circuits = rocker_circuits(h);
    for (auto& c : circuits) { std::printf("circuit %s, %s:", c.owner.c_str(), c.closed ? "on" : "off"); for (auto& t : c.tables) std::printf(" [%s]", t.c_str()); std::printf("\n"); }
    check(circuits.size() >= 10, "at least the ten machines have a circuit");
    std::string walker, tv, mast, dish;
    h.lines_of("map_walk_board").front() >> std::quoted(walker); h.lines_of("map_video_lab_tv").front() >> std::quoted(tv);
    h.lines_of("map_antenna_driver").front() >> std::quoted(mast); h.lines_of("map_av_dish").front() >> std::quoted(dish);
    try_tv(h, tv); say("TV");
    build_power(h); say("power");
    try_sockets(h); say("Room edit card");
    const auto scratch = [&](const std::string& board) { auto* m = h.machine(h.house, board.substr(0, board.rfind('/')));
        if (nodus_headless_declare_canvas_port(m, "scratch", 1, 1) < 0) throw std::runtime_error("no boundary"); return m; };
    scratch(walker); try_walker(h); try_ai(h); say("walker, AI board");
    scratch(dish); { const auto kept = drop("map_video_lab_tv"), mixer = drop("map_video_matrix"); try_controls(h); back("map_video_lab_tv", kept); back("map_video_matrix", mixer); } say("player's boards, mast");
    h.cable("@" + mast + ".radio_broadcast:radio video > @" + tv + " screen input.pixel_hold:0", "bytes 8 slots 2 type abstract-tensor dtype 16 empty skip medium radio");
    try_photo_rack(h); say("photo rack");
    // The boards whose stages need half the house: a table each, on the builder's own power board and with a row that counts its turns.
    std::string desk_card; h.lines_of("map_photo_desk").front() >> std::quoted(desk_card);
    std::vector<std::string> plain{desk_card, desk_card + " album"};
    for (const char* f : {"winder", "programmer"}) for (const char* t : {"output", "marks", "jobs"})
        if (std::string(f) != "programmer" || std::string(t) != "jobs") plain.push_back(std::string("lab_fabricator_rack/fabricator_rack/") + f + "/" + t);
    for (const char* f : {"etcher", "assembler"}) plain.push_back(std::string("lab_fabricator_rack/fabricator_rack/") + f + "/marks");
    const auto desk_first = plain.size() / 2;   // half of them stand only after the desk is laid, as the fabricators do
    const auto lay_plain = [&](const std::string& name) { auto* c = h.machine(h.house, "scratch " + name); const int t = h.table(c, name);
        h.table_class(c, t, std::string("nodus.table-class.v1\nclass Plain\n") + kPowerBoardFields); h.machine_power_board(c, t, name, latch_settings(3, 1., 0., 1), {}); };
    for (std::size_t k = 0; k < desk_first; ++k) lay_plain(plain[k]);
    const auto kept = drop("map_walk_board"); std::vector<std::vector<std::string>> others; const char* off_desk[]{"map_photo_desk", "map_video_matrix", "map_joystick_reader", "map_machine"};
    // The desk without a player: its aimed-controls port is this program's. Faces of machines not laid here are left out.
    { std::vector<std::string> faces; for (auto& f : drop("face_control")) { std::istringstream s(f); std::string a, b, c, m; if (s >> std::quoted(a) >> std::quoted(b) >> std::quoted(c) >> std::quoted(m) && m == "power" && std::ranges::find(circuits, a, &RockerCircuit::owner) != circuits.end()) faces.push_back(f); } back("face_control", faces); }
    const auto probe = [&](const char* when) { const auto d = find(h.top, "Control desk"); const int r = row_named(d, "control_desk"); size_t n{}; const int got = nodus_headless_get_row_state(d.g, d.t, r, nullptr, 0, &n); char e[256]{}; int k = 0; NodusHeadlessGraph* w{};
        std::printf("desk %s: table %d row %d of %d, state %d, %zu bytes, identity %s, same canvas %d\n", when, d.t, r, nodus_headless_get_module_row_count(d.g, d.t), got, n, h.identity(d.g, d.t).c_str(), int(d.g == h.house)); (void)e; (void)k; (void)w; };
    try_desk(h); back("map_walk_board", kept); say("control desk"); probe("as laid");
    std::printf("paddles kept for the last stage: %zu\n", h.paddles.size()); for (auto& [o, p] : h.paddles) std::printf("  %s %s\n", o.c_str(), p.c_str());
    for (std::size_t k = desk_first; k < plain.size(); ++k) lay_plain(plain[k]);
    probe("after the later boards"); Carry carry; carry_paddles(h, carry, false); h.paddles.clear(); carry_paddles(h, carry, true); std::printf("paddles after the carry: %zu\n", h.paddles.size());
    wire_rocker_circuits(h); say("the rocker circuits"); h.report_doubled_cables();
    // Saved and loaded again, as the house is.
    if (argc > 3) { if (!nodus_headless_save_file(h.top, argv[3])) throw std::runtime_error("not saved"); nodus_headless_destroy(h.top); h.top = nodus_headless_create();
        if (!nodus_headless_load_file(h.top, argv[3])) throw std::runtime_error("not loaded"); say("saved and loaded"); }

    const auto desk = find(h.top, "Control desk"); const int desk_row = row_named(desk, "control_desk"); struct { std::int32_t boards{}; } faces;
    { size_t n{}; nodus_headless_get_row_state(desk.g, desk.t, desk_row, nullptr, 0, &n); std::vector<std::uint8_t> b(n); nodus_headless_get_row_state(desk.g, desk.t, desk_row, b.data(), n, &n); std::memcpy(&faces.boards, b.data() + 8, 4); std::printf("desk boards %d\n", faces.boards); }
    const auto contact = [](int row, int pin) { return GP_CANVAS_ROW_PORT_CONTACT_BASE + row * GP_CANVAS_ROW_PORT_STRIDE + pin; };
    const auto expose = [&](const Place& p, int at, const char* name, bool in, NodusHeadlessFifoConfig f) {
        const int port = nodus_headless_declare_canvas_port(p.g, name, in ? 1 : 0, 1), root = nodus_headless_canvas_root_module(p.g);
        const GP_CanvasEdgeDesc e = in ? GP_CanvasEdgeDesc{root, port, p.t, at} : GP_CanvasEdgeDesc{p.t, at, root, port};
        const int id = nodus_headless_add_edge(p.g, &e, 0);
        if (port < 0 || id < 0 || !nodus_headless_configure_edge_fifo(p.g, id, &f) || (in && !nodus_headless_set_port_empty(p.g, p.t, at, 1))) throw std::runtime_error(std::string("port ") + name); };
    const auto* row_tool = "control_desk"; (void)row_tool;
    expose(desk, contact(desk_row, faces.boards + 1), "press", true, {int(sizeof(InventoryPickupRay)), 8, 0, -1, 2, 0, 0});
    const auto mast_at = find(h.top, mast), tv_at = find(h.top, tv + " screen input");
    const NodusHeadlessFifoConfig tensors{8, 2, 0, nodus_headless_abstract_tensor_type_id(), 2, 16, 0};
    expose(mast_at, contact(row_named(mast_at, "radio_broadcast"), 0), "programme", true, tensors);

    int failed = 0, frames = 0, last = -1; double volts = 0; std::uint64_t n = 0;
    const auto step = [&](double seconds) { for (int i = 0, k = int(seconds * 60); i < k; ++i) {
        if (n++ % 4 == 0) { const std::uint64_t shape[3]{4, 6, 4}; std::vector<std::uint8_t> px(96, 200); auto t = nodus_tensor_create(NODUS_DTYPE_U8, 3, shape); nodus_tensor_write(t, 0, px.data(), 96);
            if (!nodus_headless_canvas_port_publish(mast_at.g, "programme", &t, sizeof(t))) nodus_tensor_destroy(t); }
        if (!nodus_headless_step(h.top, 1. / 60.)) ++failed;
        std::size_t used{}; for (std::uint64_t t{}; nodus_headless_canvas_port_consume(tv_at.g, "screen", &t, sizeof(t), &used) && used == 8;) { std::uint8_t px[96]{}; nodus_tensor_read(t, 0, px, 96); last = px[0]; ++frames; nodus_tensor_destroy(t); }
        std::this_thread::sleep_for(std::chrono::milliseconds(4)); } };
    const auto standing = [&](const RockerCircuit& c) { std::vector<std::string> v; for (auto& t : c.tables) if (find(h.top, t).t >= 0) v.push_back(t); return v; };
    const auto all = [&](const RockerCircuit& c, int want) { for (auto& t : standing(c)) if (latched(find(h.top, t)) != want) return false; return !standing(c).empty(); };
    const auto press = [&](const std::string& owner) { int hits = 0;
        for (auto& line : h.lines_of("face_control")) { std::string o, id, label, m, a; line >> std::quoted(o) >> std::quoted(id) >> std::quoted(label) >> std::quoted(m) >> std::quoted(a);
            if (o != owner || m != "power" || (a != "on" && a != "off") || hits) continue; int style; line >> style; std::array<double, 3> c{}, r{}, u{}, k{};
            for (auto* v : {&c, &r, &u, &k}) for (double& x : *v) line >> x;
            InventoryPickupRay ray{}; for (int i = 0; i < 3; ++i) { ray.eye[i] = c[i] + .4 * k[i]; ray.direction[i] = -k[i]; } ray.reach = 1.5;
            if (nodus_headless_canvas_port_publish(desk.g, "press", &ray, sizeof(ray))) ++hits; } return hits; };
    step(3.);
    for (auto& c : circuits) if (!standing(c).empty()) check(all(c, c.closed), c.owner + " runs from the mains (" + std::to_string(standing(c).size()) + " tables)");
    std::printf("TV: %d frames, last pixel %d\n", frames, last); check(last == 200, "the TV shows the programme");
    for (auto& c : circuits) { if (standing(c).empty()) { std::printf("no table stands for %s\n", c.owner.c_str()); continue; }
        const int hit = press(c.owner); step(.5); const bool dark = all(c, 0); std::string others_on; for (auto& o : circuits) if (o.owner != c.owner && !standing(o).empty() && !all(o, 1)) others_on += " " + o.owner;
        check(hit == 1 && dark && others_on.empty(), c.owner + " goes dark at its rocker and nothing else does" + others_on);
        if (c.board == tv) check(last == 0, "the TV is black without power, last pixel " + std::to_string(last));
        press(c.owner); step(.5); check(all(c, 1), c.owner + " comes back"); if (c.board == tv) check(last == 200, "the TV shows the programme again"); }
    std::printf("wrong: %d; failed ticks: %d\n", wrong, failed);
    return wrong || failed;
} catch (const std::exception& e) { std::printf("REFUSED %s\n", e.what()); return 2; }
