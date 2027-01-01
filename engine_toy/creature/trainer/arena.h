// The creatures' own compiled step, called in order. No law is written here: every number of a body, and every word its network
// says, is made by what Turing compiled. This lays the numbers out, sets a try up and reads off what classroom.py pays for.
#pragma once
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <functional>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <memory>
#include <random>
#include <string>
#include <vector>
#include "law.h"

using Row = std::vector<double>;
inline Law law(const std::string& name) { for (auto& l : LAWS) if (name == l.name) return l.run; std::fprintf(stderr, "no law %s\n", name.c_str()); std::exit(1); }

struct Chip { Law run; std::vector<size_t> sizes; int out; std::map<std::string, int> in; };
struct Call { std::string name; Law run; bool paired; std::vector<int> spans; };
struct Param { std::string name; size_t size, at; };                                       // `at`: where in a brain's row of numbers
struct Animal {
    std::string name; double dt, tall, high, wide; const double* start;
    const double* vertices; int many, stride; const double* faces; int corners; int bones; const double* last; const double* local;
    std::vector<std::pair<int, const double*>> settle, school, swing, steer;               // the chips' constants that are this body's own
};

struct Zoo {
    Row numbers, first;                                                                   // `first`: the brain everybody starts from
    std::vector<size_t> sizes, at; std::map<std::string, int> span; size_t room = 0;
    std::vector<Call> calls; Call notice, utter, speak; Chip settle, school, swing, steer;
    struct Fed { int in, span; size_t from; }; std::vector<Fed> fed;
    std::vector<Param> params; std::vector<Animal> animals;
    struct Dial { int span, which; double on; }; std::vector<int> laws, off, cares; std::vector<Dial> dials; std::vector<Param> steers; Row steady;                    // steer.py: the spans and settings it speaks for, its layers, and how they start
    int nodes, asked, skills, wide, effort, every;

    // where a brain starts: the network that says every effort itself, or a steering layer for each skill, which leaves the solver as it is
    Row start(bool steering) const { if (!steering) return first; Row r; for (int k = 0; k < skills; k++) r.insert(r.end(), steady.begin(), steady.end()); return r; }

    explicit Zoo(const std::string& folder) {
        std::ifstream raw(folder+"creatures.bin", std::ios::binary | std::ios::ate), in(folder+"creatures.txt");
        if (!raw || !in) { std::fprintf(stderr, "creatures.bin and creatures.txt are not in %s\n", folder.c_str()); std::exit(1); }
        numbers.resize(size_t(raw.tellg())/8); raw.seekg(0); raw.read(reinterpret_cast<char*>(numbers.data()), std::streamsize(numbers.size()*8));
        std::string word; size_t n, at_;
        in >> word >> n;
        for (size_t i = 0; i < n; i++) { std::string s; size_t z; in >> s >> z; span[s] = int(i); sizes.push_back(z); at.push_back(room); room += (z+7)/8*8; }
        in >> word >> n;
        for (size_t i = 0; i < n; i++) { Call c; size_t k; in >> c.name >> c.paired >> k; c.spans.resize(k); for (int& s : c.spans) in >> s; c.run = law(c.name);
            (c.name == "notice" ? notice = c : c.name == "utter" ? utter = c : c.name == "speak" ? speak = c : (calls.push_back(c), calls.back())); }
        auto chip = [&](Chip& c) { std::string name, s; size_t k; int i; in >> word >> name >> k >> c.out; c.run = law(name); c.sizes.resize(k); for (auto& z : c.sizes) in >> z; in >> word >> k; while (k--) { in >> s >> i; c.in[s] = i; } };
        chip(settle); in >> word >> n; while (n--) { std::string s; Fed f; in >> s >> f.span >> f.from; f.in = settle.in[s]; fed.push_back(f); }
        chip(school); in >> word >> n; while (n--) { Param p; in >> p.name >> p.size >> at_; p.at = first.size(); first.insert(first.end(), &numbers[at_], &numbers[at_]+p.size); params.push_back(p); }
        chip(swing); chip(steer); in >> word >> n; while (n--) { int k; in >> word >> k; laws.push_back(span.at(word)); off.push_back(k); } in >> n; while (n--) { Dial d; in >> word >> d.which >> d.on; d.span = span.at(word); dials.push_back(d); } in >> n; while (n--) { int k; in >> k; cares.push_back(k); }
        in >> n; while (n--) { Param p; in >> p.name >> p.size >> at_; p.at = steady.size(); steady.insert(steady.end(), &numbers[at_], &numbers[at_]+p.size); steers.push_back(p); }
        in >> word >> nodes >> asked >> skills >> wide >> effort >> every >> word >> n;
        for (size_t i = 0; i < n; i++) { Animal a; size_t s, v, f, l, o; in >> a.name >> a.dt >> a.tall >> s >> v >> a.many >> a.stride >> f >> a.corners >> a.bones >> l >> o >> a.high >> a.wide;
            a.start = &numbers[s]; a.vertices = &numbers[v]; a.faces = &numbers[f]; a.last = &numbers[l]; a.local = &numbers[o]; in >> word; std::getline(in, word);
            auto own = [&](const std::string& line, Chip& c, auto& to) { char name[64]; size_t p; int used; const char* t = line.c_str(); while (std::sscanf(t, " %63s %zu%n", name, &p, &used) == 2) { to.push_back({c.in[name], &numbers[p]}); t += used; } };
            own(word, settle, a.settle); in >> word; std::getline(in, word); own(word, school, a.school); in >> word; std::getline(in, word); own(word, swing, a.swing); in >> word; std::getline(in, word); own(word, steer, a.steer); animals.push_back(a); }
        if (!in) { std::fprintf(stderr, "creatures.txt is cut short\n"); std::exit(1); }
    }
};

struct Body {
    const Zoo& z; const Animal& a; Row mem; std::vector<double*> s; std::vector<std::vector<void*>> tables; std::vector<void*> t_notice, t_utter, t_speak;
    struct Cells { Row mem; std::vector<void*> table; double* operator[](int i) { return static_cast<double*>(table[size_t(i)]); } } calm, mind, sway_, helm;
    bool steers = false; Row written, cared, own, strong; static constexpr double PUSH = .25;      // steer.py in charge: the solver drives, and this says how strong its laws are; `PUSH`: of a joint's peak, the most it says itself
    int drives = -1;                                                                  // the skill a lesson puts in charge; -1 leaves it to the judge
    long ticks = 0; bool settles = false, steps = false; double heard = 1.; Row laws; /* `heard`: nerves.Mind has the same share between the laws and the network; `steps`: the G key of window.py */ Row relevant; long thoughts = 0;
    double *sense, *being, *hurt, *rest;

    Body(const Zoo& z_, const Animal& a_) : z(z_), a(a_), mem(z_.room+8), relevant(size_t(z_.skills)) {
        double* base = reinterpret_cast<double*>((reinterpret_cast<uintptr_t>(mem.data())+63)/64*64);
        for (size_t at : z.at) s.push_back(base+at);
        auto table = [&](const Call& c) { std::vector<void*> t; for (int i : c.spans) t.push_back(s[size_t(i)]); return t; };
        for (auto& c : z.calls) tables.push_back(table(c));
        t_notice = table(z.notice); t_utter = table(z.utter); t_speak = table(z.speak);
        auto lay = [](const Chip& c, Cells& to, auto& own) { size_t all = 8; for (size_t k : c.sizes) all += (k+7)/8*8; to.mem.assign(all, 0.); double* p = reinterpret_cast<double*>((reinterpret_cast<uintptr_t>(to.mem.data())+63)/64*64);
            for (size_t k : c.sizes) { to.table.push_back(p); p += (k+7)/8*8; } for (auto& [i, from] : own) std::memcpy(to[i], from, c.sizes[size_t(i)]*8); };
        lay(z.settle, calm, a.settle); lay(z.school, mind, a.school); lay(z.swing, sway_, a.swing); lay(z.steer, helm, a.steer);
        sense = span("sense"); being = span("being"); hurt = span("hurt_sum"); rest = span("rest_set"); stand();
    }
    double* span(const char* name) { return s[size_t(z.span.at(name))]; }
    size_t size(const char* name) const { return z.sizes[size_t(z.span.at(name))]; }
    void stand() { const double* p = a.start; for (size_t i = 0; i < s.size(); i++) { std::memcpy(s[i], p, z.sizes[i]*8); p += z.sizes[i]; } if (steers) { written.clear(); for (int l : z.laws) written.insert(written.end(), s[size_t(l)], s[size_t(l)]+size("q")); cared.clear(); for (int c : z.cares) cared.push_back(span("whole_set")[c]); }
        arm();
        if (steps) for (const char* n : {"stride", "shift", "leap"}) span(n)[0] = 1.; ticks = 0; thoughts = 0; std::fill(relevant.begin(), relevant.end(), 0.); }
    // who drives: the solver just as it is written, or the network, with the solver's efforts off
    void arm() { settles = steers; span("whole_set")[0] = double(steers); if (!steers) return; const size_t n = size("q"); own.assign(n, 0.); strong.assign(n, 1.);
        for (auto& d : z.dials) s[size_t(d.span)][d.which] = 0.; for (size_t k = 0; k < z.laws.size(); k++) for (size_t j = 0; j < n; j++) s[size_t(z.laws[k])][j] = z.off[k] ? 0. : written[k*n+j]; }
    Row pose() const { Row r; for (size_t i = 0; i < s.size(); i++) r.insert(r.end(), s[i], s[i]+z.sizes[i]); return r; }
    void lie(const Row& r) { const double* p = r.data(); for (size_t i = 0; i < s.size(); i++) { std::memcpy(s[i], p, z.sizes[i]*8); p += z.sizes[i]; } arm(); }
    void learn(const double* brain) { if (steers) { const double* w = brain+size_t(std::max(drives, 0))*z.steady.size(); for (auto& p : z.steers) std::memcpy(helm[z.steer.in.at(p.name)], w+p.at, p.size*8); return; }
        for (auto& p : z.params) std::memcpy(mind[z.school.in.at(p.name)], brain+p.at, p.size*8); }
    void shove(double x, double zed) { double* v = span("v"); v[0] += x; v[2] += zed; }
    void unhurt() { for (const char* n : {"hurt_now", "hurt_worst", "hurt_sum", "hurt_quick", "hurt_slow"}) std::fill_n(span(n), size(n), 0.); }
    double pain() const { double k = 0.; for (size_t i = 0; i < size("hurt_sum"); i++) k += hurt[i]; return k; }

    // the laws' strengths, 0 to twice what is written, the sum's cares, a tenth to ten times, and a little effort of each joint's own
    void steer() {
        z.notice.run(t_notice.data(), 0); std::memcpy(helm[z.steer.in.at("x")], span("mind_x"), size("mind_x")*8); z.steer.run(helm.table.data(), 0);
        const double* said = helm[z.steer.out]; const size_t n = size("q"), l = z.laws.size(), w = l+1+z.cares.size();
        for (size_t j = 0; j < n; j++) { const double* y = said+(j+1)*w; strong[j] = 1.+y[0]; own[j] = PUSH*y[l]; }
        // a law that is off has a dial too, in the same order: up as soon as any joint asks for a quarter of it, and off when none does
        for (size_t k = 0, dial = 0; k < l; k++) { double most = 0.; for (size_t j = 0; j < n; j++) { const double y = said[(j+1)*w+k], x = z.off[k] ? 2.*std::max(y, 0.) : 1.+y; s[size_t(z.laws[k])][j] = x*written[k*n+j]; most = std::max(most, x); }
            if (z.off[k]) { const auto& d = z.dials[dial++]; s[size_t(d.span)][d.which] = d.on*std::min(1., 4.*most); } }
        for (size_t k = 0; k < z.cares.size(); k++) span("whole_set")[z.cares[k]] = cared[k]*std::pow(10., said[l+1+k]);
        relevant[size_t(std::max(drives, 0))] += 1.; thoughts++;
    }
    // school.py: every head answers, and the one the judge finds most relevant drives
    void think() {
        z.notice.run(t_notice.data(), 0);
        std::memcpy(mind[z.school.in.at("x")], span("mind_x"), size("mind_x")*8);
        z.school.run(mind.table.data(), 0);
        const double* said = mind[z.school.out]; const int best = drives < 0 ? int(std::max_element(said, said+z.skills)-said) : drives;
        double* out = span("mind_out"); std::fill_n(out, size("mind_out"), 0.);
        for (int n = 1; n < z.nodes; n++) out[n*z.asked+z.effort] = said[n*z.skills+best];
        for (int k = 0; k < z.skills; k++) relevant[size_t(k)] += drives < 0 ? said[k] : double(k == drives);
        thoughts++; z.utter.run(t_utter.data(), 0);
    }
    void tick() {
        static const int calm_set = z.span.at("calm_set"), mind_set = z.span.at("mind_set"), calm_out = z.span.at("calm_out");
        bool odd = ticks % 2;
        for (size_t i = 0; i < z.calls.size(); i++) { const Call& c = z.calls[i]; if (c.paired && odd) continue;
            if (settles && c.name == "heed" && s[size_t(calm_set)][2] > .5) {
                for (auto& f : z.fed) std::memcpy(calm[f.in], s[size_t(f.span)]+f.from, z.settle.sizes[size_t(f.in)]*8);
                z.settle.run(calm.table.data(), 0); std::memcpy(s[size_t(calm_out)], calm[z.settle.out], z.sizes[size_t(calm_out)]*8); }
            if (c.name == "poise" && !odd && s[size_t(mind_set)][0] > 0 && heard > 0.) {
                double *sway = span("sway"), *known = span("known"), *stiff = span("stiffness"); const size_t n = size("sway"); if (heard < 1.) laws.assign(sway, sway+n);
                z.speak.run(t_speak.data(), 0);
                if (heard < 1.) for (size_t j = 0; j < n; j++) { const double both = (1-heard)*laws[j]+heard*sway[j]; known[j] += (both-sway[j])*stiff[j]; sway[j] = both; } }
            c.run(tables[i].data(), 0);
            if (steers && c.name == "solves") { double *effort = span("effort"), *known = span("known"), *peak = span("peak"); for (size_t j = 0; j < own.size(); j++) { const double was = effort[j]; effort[j] = strong[j]*was+own[j]*peak[j]; known[j] += effort[j]-was; } } }
        if (++ticks % z.every == 0) { if (steers) steer(); else think(); }
    }
    bool sound() const { const double* q = s[size_t(z.span.at("q"))]; for (size_t i = 0; i < size("q"); i++) if (!std::isfinite(q[i])) return false; return true; }
};

// What a body wants, each read off what its own step already measures: 0 when it has what it wants, up to 1 when it has none of it.
enum Want { SELF, EARS, HORIZON, TIP, PAIN, PLACE, TORQUE, STEP, WANTS_ };
static const char* const WANT[WANTS_] = {"self over weight", "quiet ears", "horizon", "no tipping", "no pain", "counterweight ready", "counterweight useful", "step as planned"};
// How much each counts. A body never wants to feel itself tip, and pain is what a fall is about: a fall that hurts nobody costs nothing for itself.
static const double COUNTS[WANTS_] = {.5, .3, .3, 1., 1., .25, .25, .5};
constexpr double GROUND = .5;                                                             // classroom.GAINED["walking"]: a body height covered

struct Desires {
    Body& b; double sum[WANTS_]{}, now[WANTS_]{}; long seen = 0, swung = 0, stepping = 0; double level = 0., kinds[4]{};      // `level`: the horizon as it stands
    double lever[3]{}, tau_still[200]{}; size_t n, m, p; std::vector<Row> was; size_t at = 0; double *away, *going;
    static constexpr int EACH = 8, LATE = 6;                                               // ticks a look at the counterweight, and looks of hindsight (about a tenth of a second)
    static double over(double x) { return x/(1.+x); }
    explicit Desires(Body& body) : b(body), n(b.size("q")), m(b.size("mass")), p(b.size("contact")) { away = b.sway_[b.z.swing.in.at("away")]; going = b.sway_[b.z.swing.in.at("going")]; }
    void heading(const double* v, double* out) const { const double s = b.sense[42], c = b.sense[43]; out[0] = v[0]*s+v[2]*c; out[1] = v[1]; out[2] = v[0]*c-v[2]*s; }
    void apart(double* out) const { const double v[3] = {b.sense[15]-b.being[0], b.sense[18]-b.being[1], b.sense[16]-b.being[2]}; heading(v, out); }
    // bright sky over a darker floor: how far apart the two are, and that the eyes have some of each
    double horizon() const { const double *to = b.span("eye_to"), *from = b.span("eye_from"), *seen_ = b.span("seen"); const size_t r = b.size("seen"); double sky = 0, floor = 0, k = 0;
        for (size_t i = 0; i < r; i++) { const bool up = to[3*i+1]-from[3*(i/(r/2))+1] >= -.02*2.*b.sense[47]; (up ? sky : floor) += seen_[i]; k += up; } const double f = double(r)-k; return k && f ? std::sqrt(k*f)/double(r)*std::fabs(sky/k-floor/f) : 0.; }
    void begin() { std::fill_n(sum, WANTS_, 0.); seen = swung = stepping = 0; std::fill_n(kinds, 4, 0.); level = std::max(horizon(), 1e-3); apart(lever); std::copy_n(b.span("torque"), std::min<size_t>(n, 200), tau_still); std::fill_n(away, n, 0.); std::fill_n(going, n, 0.); was.assign(LATE+1, {}); at = 0; }

    // counterweight.swinging on the body as it is: where each free limb ought to be by now (`away`) and the torque that swings it there
    void counterweight() {
        const double *sense = b.sense, *q = b.span("q"), *target = b.span("target"), *lo = b.span("lower"), *hi = b.span("upper"), *load = b.span("contact_n"), *push = b.span("pushes"), *car = b.span("contact_carries"), *tau = b.span("torque"), *peak = b.span("peak");
        auto in = [&](const char* k) { return b.sway_[b.z.swing.in.at(k)]; }; const auto& g = b.z.swing.in;
        now[PLACE] = now[TORQUE] = 0.; const bool moved = std::max(std::fabs(sense[12]), std::fabs(sense[14])) > .02*sense[48] || std::max(std::fabs(sense[15]-sense[39]), std::fabs(sense[16]-sense[40])) > .02*sense[47];
        double out = 0.; for (size_t i = 0; i < n; i++) out = std::max(out, std::fabs(away[i]));
        if (!sense[34] || !(moved || out > 1e-3)) { for (size_t i = 0; i < n; i++) { away[i] *= .6; going[i] *= .6; } was[at++ % was.size()].clear(); return; }
        auto lay = [&](const char* k, const double* from, size_t z_) { if (g.count(k)) std::memcpy(in(k), from, z_*8); };
        lay("axes", b.span("free_axis")+18, 3*n); lay("pins_at", b.span("free_pivot")+18, 3*n); lay("nodes_at", b.span("coms"), 3*m); lay("spots", b.span("spots"), 3*p); lay("root", b.span("hips"), 3); lay("goal", sense+39, 2);
        lay("part_turn", b.span("jw"), (6+n)*3*m); lay("part_spin", b.span("ww"), (6+n)*3*m); lay("hips", b.span("v"), 6); lay("rates", b.span("v")+6, n);
        double all = 0.; for (size_t i = 0; i < p; i++) all += std::max(load[i], 0.); all = std::max(all, b.span("step")[3]); double *l = in("load"), *near = in("near"), *sc = in("spot_carries"), *low = in("low"), *high = in("high"); const double* catches = in("catches");
        for (size_t i = 0; i < p; i++) { l[i] = std::max(load[i], 0.)/all; near[i] = push[2*i+1]; std::memcpy(sc+i*n, car+i*(6+n)+6, n*8); }
        for (size_t i = 0; i < n; i++) { low[i] = .9*std::min(lo[i]-target[i], 0.); high[i] = .9*std::max(hi[i]-target[i], 0.); }
        in("step")[0] = EACH*b.a.dt; b.z.swing.run(b.sway_.table.data(), 0); const double* said = b.sway_[b.z.swing.out];
        Row free(n), had(n); double want = 0., miss = 0., with = 0., a = 0., c = 0.;
        for (size_t i = 0; i < n; i++) { double w = 0.; for (size_t k = 0; k < p; k++) w += l[k]*sc[k*n+i]; w /= .02; free[i] = (1.-catches[i])/(1.+w*w*w*w); had[i] = q[i]-target[i]; }
        // hindsight: what the law needs of a limb now is where the limb ought to have been on its way to a moment ago
        was[at % was.size()] = had; const Row& then = was[(at+1) % was.size()]; at++;
        for (size_t i = 0; i < n; i++) { const double need = said[n+i], f = free[i]; if (!std::isfinite(said[i]) || !std::isfinite(need)) { std::fill_n(away, n, 0.); std::fill_n(going, n, 0.); return; }
            if (then.size() == n) { want += f*need*need; miss += f*(need-then[i])*(need-then[i]); } const double x = f*said[i]/std::max(peak[i], 1e-12), y = f*(tau[i]-tau_still[i])/std::max(peak[i], 1e-12); with += x*y; a += x*x; c += y*y; }
        std::memcpy(away, said+n, n*8); std::memcpy(going, said+2*n, n*8);
        // either counts as much as the law is asking for: nothing is owed by a limb when nothing is wrong
        const double asks = want/(want+.01); now[PLACE] = want > 1e-9 ? asks*std::min(1., std::sqrt(miss/want)) : 0.;
        now[TORQUE] = a > 1e-12 ? a/(a+1e-4)*.5*(1.-with/std::sqrt(a*c+1e-18)) : 0.; swung++;
    }
    void look() {
        double v[3]; apart(v); const double tall = b.a.tall, dx = v[0]-lever[0], dy = v[1]-lever[1], dz = v[2]-lever[2], lean = std::clamp(.5*(1.-b.being[4]), 0., 1.);
        now[SELF] = over((dx*dx+dy*dy+dz*dz)/(.01*tall*tall)+lean/.15);                                   // the two centres apart, and the one leaning
        const double loud = 1./std::max(1.-b.span("adrift")[2], 1e-9)-1.; now[EARS] = std::min(1., std::asinh(std::sqrt(std::max(loud, 0.)))/std::asinh(60.));     // heard as an ear hears: by how many times
        now[HORIZON] = std::clamp(1.-horizon()/level, 0., 1.); now[TIP] = b.span("tip")[0];
        const double* h = b.span("hurt_now"); double ache = 0.;
        // impact, overextended, overexerted, jerked: what is over the mark where window.py calls each sharp. Using a muscle is not pain
        for (size_t i = 0; i < b.size("hurt_now"); i++) { const double x = std::max(h[i]-(i % 4 == 2 ? .9 : .5), 0.); ache += x; kinds[i % 4] += x; } now[PAIN] = std::asinh(ache);
        const double *st = b.span("stride"), *sh = b.span("shift"); double off = 0.; int flying = 0; for (const double* f : {st, sh}) if (f[1] > .5 && f[19] >= 0.) { off += over(std::sqrt(f[28]*f[28]+f[29]*f[29]+f[30]*f[30])/(.12*tall)); flying++; } now[STEP] = flying ? off/flying : 0.; stepping += flying > 0;
        if (b.ticks % EACH == 0) counterweight();
        for (int w = 0; w < WANTS_; w++) sum[w] += now[w]; seen++;
    }
    double mean(int w) const { const long k = w == STEP ? stepping : seen; return k ? sum[w]/double(k) : 0.; }        // a step is judged while it is in the air
};

// classroom.py's order: fall without getting hurt, then get up, then walk. Nobody practises a skill before it has the one before.
enum Stage { FALL, RISE, WALK, STAGES };
static const char* const STAGE[STAGES] = {"learning to fall", "learning to get up", "learning to walk"};
static const int HEAD[STAGES] = {1, 2, 3};                                                // school.SKILLS: balancing, falling, rising, walking
struct Trouble { double speed, angle; };                                                 // of the root of its height (m/s), and from where: 0 is from behind
constexpr int STILL = 48, AFTER = 720, FALLS = 16;
// every way the falling lesson throws them: eight sides, at classroom.py's gentlest and hardest
inline Trouble fall(int k) { return {k % 2 ? 2.6 : 1.6, (k/2)*3.14159265358979/4.}; }
// A body that just drops, thrown the same way: what its pain is beside, and how it ends up lying, which is where getting up starts.
struct Drop { double pain = 1.; Row lies; bool down = false; };

struct Ran { double up, damage, gained; Row relevant; double lack[WANTS_]; int steps; double kinds[4]; double late, risen; bool went_down; };
// A try, heard all the way through whether it falls or not.
inline Ran attempt(Body& b, const double* brain, Trouble by, const Row* lies = nullptr, int after = AFTER) {
    b.stand(); b.learn(brain); Desires d(b); double was = 0., far = 0., stood = 0., late = 0., risen = 0., high = 1.; bool went = false; const double push = by.speed*std::sqrt(b.a.tall); const int third = after-after/3;
    for (int i = 0; i < STILL+after; i++) {
        if (i == STILL) { d.begin(); high = b.being[1]; if (lies) b.lie(*lies); else b.shove(push*std::sin(by.angle), push*std::cos(by.angle)); b.unhurt(); was = b.sense[16]; }
        b.tick();
        if (!b.sound()) { Ran r{}; r.damage = 1e6; r.relevant.assign(size_t(b.z.skills), 1./b.z.skills); std::fill_n(r.lack, WANTS_, 1.); r.lack[PAIN] = 20.; r.went_down = true; return r; }
        if (i >= STILL) { const bool on = b.being[4] >= .85 && b.being[1] > .7*high; stood += on; went |= b.being[4] < .5 || b.being[1] < .5*high; far = b.sense[16]-was; d.look();
            if (i-STILL >= third) { late += on; risen += std::clamp(b.being[1]/high, 0., 1.)*.5*(1.+b.being[4]); } } }
    Ran out{}; out.up = stood/after; out.damage = b.pain(); out.gained = far/b.a.tall; out.relevant = b.relevant; for (double& x : out.relevant) x /= double(std::max(1L, b.thoughts));
    out.steps = int(b.span("stride")[4]+b.span("shift")[4]); out.late = late/(after-third); out.risen = risen/(after-third); out.went_down = went;
    for (int k = 0; k < 4; k++) out.kinds[k] = d.kinds[k]/after; for (int w = 0; w < WANTS_; w++) out.lack[w] = d.mean(w); return out;
}
inline Drop dropped(Body& b, const Row& first, int k) {
    const bool steered = b.steers; b.steers = false; Row limp = first; for (auto& p : b.z.params) if (p.name == "P" || p.name == "Q") std::fill_n(&limp[p.at], p.size, 0.);
    Drop d; const Ran r = attempt(b, limp.data(), fall(k)); d.pain = std::max(r.lack[PAIN], 1e-3); d.down = b.being[4] < .5 && b.sound(); d.lies = b.pose(); b.steers = steered; return d; }
// How much it hurt beside a body that just drops (1 is as much), and what a try at each skill was worth.
inline double ache(const Ran& r, double drop) { return std::min(r.lack[PAIN]/drop, 20.); }
inline double wants(const Ran& r, std::initializer_list<int> which) { double w = 0.; for (int k : which) w += COUNTS[k]*r.lack[k]; return w; }
inline double merit(Stage s, const Ran& r, double drop, double ground = GROUND) {
    if (s == FALL) return -ache(r, drop)-.2*wants(r, {EARS, HORIZON, PLACE, TORQUE, STEP});              // a hard shove tips anybody: here it is the pain that counts
    if (s == RISE) return r.late+r.risen-.1*ache(r, drop)-.2*wants(r, {SELF, EARS, HORIZON, TIP, PLACE, TORQUE, STEP});
    double w = ground*std::clamp(r.gained, -2., 20.); for (int k = 0; k < WANTS_; k++) w -= COUNTS[k]*r.lack[k]; return w; }
// classroom.OPENS: falling opens getting up at half the pain of a body that just drops, and getting up opens walking when it is on its feet at the end about half the time
inline double mark(Stage s, const Ran& r, double drop) { return s == FALL ? ache(r, drop) : s == RISE ? r.late : r.gained; }
inline bool passes(Stage s, double m) { return s == FALL ? m <= .5 : s == RISE ? m >= .5 : false; }
