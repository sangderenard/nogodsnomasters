// The window on the training: every creature drawn is a try the trainer has just run, replayed as it was, with its own mesh and its own numbers. A round is one
// goal and a few animals drawn from all of them; the window picks a few of the latest tries to show, and others each time.
//
//   herd_shell [--panes=6] [--few=6] [--tries=1] [--hands=N, or as many as free memory has room for] [--rate=R] [--brain=file] [--shot=seconds,file]      1-5 one goal, 0 a mix, Space others now, T training on or off, Esc quit
#include "school.h"
#include <deque>
#include <memory>
#include "shaders.h"
#include "stb_easy_font.h"
#include <SDL3/SDL.h>
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
static const Skill ORDER[SKILLS] = {MIRROR, FALL, LIE, RISE, WALK};

#define GL_CALLS(X) X(PFNGLCREATESHADERPROC, glCreateShader) X(PFNGLSHADERSOURCEPROC, glShaderSource) X(PFNGLCOMPILESHADERPROC, glCompileShader) X(PFNGLGETSHADERIVPROC, glGetShaderiv) \
    X(PFNGLGETSHADERINFOLOGPROC, glGetShaderInfoLog) X(PFNGLCREATEPROGRAMPROC, glCreateProgram) X(PFNGLATTACHSHADERPROC, glAttachShader) X(PFNGLLINKPROGRAMPROC, glLinkProgram) X(PFNGLUSEPROGRAMPROC, glUseProgram) \
    X(PFNGLGETATTRIBLOCATIONPROC, glGetAttribLocation) X(PFNGLGETUNIFORMLOCATIONPROC, glGetUniformLocation) X(PFNGLGENBUFFERSPROC, glGenBuffers) X(PFNGLBINDBUFFERPROC, glBindBuffer) X(PFNGLBUFFERDATAPROC, glBufferData) \
    X(PFNGLENABLEVERTEXATTRIBARRAYPROC, glEnableVertexAttribArray) X(PFNGLDISABLEVERTEXATTRIBARRAYPROC, glDisableVertexAttribArray) X(PFNGLVERTEXATTRIBPOINTERPROC, glVertexAttribPointer) X(PFNGLVERTEXATTRIB3FPROC, glVertexAttrib3f) \
    X(PFNGLUNIFORM4FVPROC, glUniform4fv) X(PFNGLUNIFORM3FPROC, glUniform3f) X(PFNGLUNIFORM1FPROC, glUniform1f) X(PFNGLUNIFORMMATRIX4FVPROC, glUniformMatrix4fv)
#define GL_NAME(T, n) static T n##_;
GL_CALLS(GL_NAME)

struct Pose { std::vector<float> rig = std::vector<float>(480, 0.f); double along = 0.; };
// A try as it was: where the body was at every moment, and where the example was when it had one.
struct Clip { size_t who = 0; Skill goal = MIRROR; std::vector<Row> was, example, gates; int identity = 0; double dt = 0.; long round = 0; double loss = 0., mark = 0.; std::string of; int seen = 0; bool mirror = false; };
struct Pane { std::shared_ptr<Clip> clip; double at = 0., eye = 0.; };

struct Mesh { GLuint points, faces; int corners; };
struct Painter {
    GLuint program; GLint at[5], rig, view, stand, flat, eye; std::vector<Mesh> meshes;
    static GLuint shader(GLenum kind, const char* text) { GLuint s = glCreateShader_(kind); glShaderSource_(s, 1, &text, nullptr); glCompileShader_(s); GLint ok; glGetShaderiv_(s, GL_COMPILE_STATUS, &ok); if (!ok) { char why[2000]; glGetShaderInfoLog_(s, 2000, nullptr, why); stop(why); } return s; }
    explicit Painter(const Board& b) {
        program = glCreateProgram_(); glAttachShader_(program, shader(GL_VERTEX_SHADER, BODY_V)); glAttachShader_(program, shader(GL_FRAGMENT_SHADER, BODY_F)); glLinkProgram_(program);
        const char* names[] = {"at", "normal", "ink", "bones", "shares"}; for (int i = 0; i < 5; i++) at[i] = glGetAttribLocation_(program, names[i]);
        rig = glGetUniformLocation_(program, "rig"); view = glGetUniformLocation_(program, "view"); stand = glGetUniformLocation_(program, "stand"); flat = glGetUniformLocation_(program, "flat_"); eye = glGetUniformLocation_(program, "eye");
        for (auto& a : b.animals) { std::vector<float> v(a.points, a.points+a.many*a.stride); std::vector<uint32_t> f(a.faces, a.faces+a.corners); Mesh m; m.corners = int(a.corners); glGenBuffers_(1, &m.points); glGenBuffers_(1, &m.faces);
            glBindBuffer_(GL_ARRAY_BUFFER, m.points); glBufferData_(GL_ARRAY_BUFFER, GLsizeiptr(v.size()*4), v.data(), GL_STATIC_DRAW); glBindBuffer_(GL_ELEMENT_ARRAY_BUFFER, m.faces); glBufferData_(GL_ELEMENT_ARRAY_BUFFER, GLsizeiptr(f.size()*4), f.data(), GL_STATIC_DRAW); meshes.push_back(m); }
    }
    void draw(size_t i, const Pose& p, const float* m, const float* from, float aside, bool ghost) {
        glUseProgram_(program); const Mesh& k = meshes[i]; glBindBuffer_(GL_ARRAY_BUFFER, k.points); glBindBuffer_(GL_ELEMENT_ARRAY_BUFFER, k.faces); const int wide[] = {3, 3, 3, 4, 4}; size_t off = 0;
        for (int j = 0; j < 5; j++) { if (at[j] >= 0) { if (j == 2 && ghost) { glDisableVertexAttribArray_(GLuint(at[j])); glVertexAttrib3f_(GLuint(at[j]), .10f, .20f, .22f); } else { glEnableVertexAttribArray_(GLuint(at[j])); glVertexAttribPointer_(GLuint(at[j]), wide[j], GL_FLOAT, GL_FALSE, 17*4, reinterpret_cast<void*>(off*4)); } } off += size_t(wide[j]); }
        glUniform4fv_(rig, 120, p.rig.data()); glUniformMatrix4fv_(view, 1, GL_TRUE, m); glUniform3f_(eye, from[0], from[1], from[2]); glUniform3f_(stand, aside, 0.f, 0.f);
        for (float f : {1.f, 0.f}) { glUniform1f_(flat, f); glDrawElements(GL_TRIANGLES, k.corners, GL_UNSIGNED_INT, nullptr); }
        for (int j = 0; j < 5; j++) if (at[j] >= 0) glDisableVertexAttribArray_(GLuint(at[j])); glBindBuffer_(GL_ARRAY_BUFFER, 0); glBindBuffer_(GL_ELEMENT_ARRAY_BUFFER, 0); glUseProgram_(0); }
};
static void words(const std::string& text, float x, float y, float size, float r, float g, float b) {
    static char quads[90000]; unsigned char ink[4] = {static_cast<unsigned char>(255*r), static_cast<unsigned char>(255*g), static_cast<unsigned char>(255*b), 255}; std::string t = text;
    int n = stb_easy_font_print(0.f, 0.f, t.data(), ink, quads, sizeof(quads)); glPushMatrix(); glTranslatef(x, y, 0.f); glScalef(size, size, 1.f); glEnableClientState(GL_VERTEX_ARRAY); glEnableClientState(GL_COLOR_ARRAY);
    glVertexPointer(3, GL_FLOAT, 16, quads); glColorPointer(4, GL_UNSIGNED_BYTE, 16, quads+12); glDrawArrays(GL_QUADS, 0, n*4); glDisableClientState(GL_COLOR_ARRAY); glDisableClientState(GL_VERTEX_ARRAY); glPopMatrix(); }
static std::string say(const char* f, auto... x) { char b[300]; std::snprintf(b, sizeof b, f, x...); return b; }

// Bone by bone, from the joints: the pose chip, for whichever animal.
struct Joints { const Board& b; Seat seat; const Animal* on = nullptr; explicit Joints(const Board& b_) : b(b_), seat(b.chips[POSE]) {}
    void pose(const Animal& a, const Row& s, Pose& p) { if (on != &a) { seat.wear(a.own[POSE], b.numbers); on = &a; } std::copy_n(&s[0], b.n, seat("q")); std::copy_n(&s[b.n], 3, seat("hips")); std::copy_n(&s[b.n+3], 9, seat("turn")); seat.run(); const double *fs = seat("=frame"), *ps = seat("=pivot");
        for (size_t i = 0; i < a.bones && i < 40; i++) { const size_t k = size_t(a.last[i]); const double *f = fs+9*k, *at = ps+3*k, *d = a.local+3*i; for (size_t r = 0; r < 3; r++) { float* o = &p.rig[12*i+4*r]; for (size_t c = 0; c < 3; c++) o[c] = float(f[3*r+c]); o[3] = float(at[r]+f[3*r]*d[0]+f[3*r+1]*d[1]+f[3*r+2]*d[2]); } } p.along = s[b.n+2]; } };
static std::string token(std::string s) { std::replace(s.begin(), s.end(), '-', ' '); return s; }
static std::string worth(Skill s, double m) { return s == MIRROR ? say("%.3f away from the example", m) : s == FALL ? say("pain %.2f", m) : s == LIE ? say("hips at %.0f%% of standing height at the end", 100*m) : s == RISE ? say("hips at %.0f%% of standing height at the end", 100*m) : say("%.2f body heights covered", m); }

int main(int argc, char** argv) {
    std::string here = SDL_GetBasePath() ? SDL_GetBasePath() : "./", brain = here+"brains/herd.bin", shot; double shot_at = 0., rate = 3e-4; int hands = 0, tries = 1; size_t few = 6, panes = 6;
    for (int i = 1; i < argc; i++) { const std::string a = argv[i]; auto is = [&](const char* k) { return a.starts_with(k); }; const char* v = a.c_str()+std::min(a.size(), a.find('=')+1); if (is("--hands=")) hands = std::max(1, std::atoi(v)); if (is("--tries=")) tries = std::atoi(v); if (is("--few=")) few = size_t(std::atoi(v)); if (is("--panes=")) panes = size_t(std::atoi(v)); if (is("--rate=")) rate = std::atof(v); if (is("--brain=")) brain = v; if (is("--shot=")) { shot = a.substr(a.find(',')+1); shot_at = std::atof(v); } }
    Board board(here); if (!hands) hands = Player::room(board, std::max(2, int(std::thread::hardware_concurrency())/2)); School school(board, hands); school.rate = rate; school.load(brain); const size_t keep = board.n+12; const std::string book = brain+".txt";        // the book: a line for every animal and round
    std::mutex lock; std::deque<std::shared_ptr<Clip>> latest; std::vector<std::pair<double, double>> told[SKILLS]; std::mt19937 dice{std::random_device{}()}; std::string drawn;      // `told`: every round's loss, by goal
    auto note = [&](long, int s, double l, double m, size_t of, size_t i) { if (!i) told[s].push_back({0., 0.}); told[s].back().first += l/double(of); told[s].back().second += m/double(of); };
    { std::ifstream f(book); std::string name; long r, last = -1; int s; double l, m; std::vector<std::pair<double, double>> row; int goal = 0; auto flush = [&] { for (size_t i = 0; i < row.size(); i++) note(last, goal, row[i].first, row[i].second, row.size(), i); row.clear(); }; while (f >> r >> name >> s >> l >> m) { if (r != last) { flush(); last = r; } goal = s; if (r <= school.rounds) row.push_back({l, m}); } flush(); }
    school.watch = [&](size_t a, Skill s, const Lesson& l, const Player& p, const Told& o) { auto c = std::make_shared<Clip>(); const Animal& A = board.animals[a]; const size_t skip = std::max<size_t>(1, size_t(.008/A.dt)); c->who = a; c->goal = s; c->identity = l.identity; c->mirror = l.glass[0] > .5; c->dt = A.dt*double(skip); c->round = school.rounds+1; c->loss = o.loss; c->mark = School::mark(s, o); const double goes = l.shown ? l.shown->goes[2] : 0.;
        for (size_t t = 0; t < p.pool.size(); t += skip) { c->was.emplace_back(p.pool[t].begin(), p.pool[t].begin()+long(keep)); c->gates.emplace_back(p.pool[t].begin()+long(board.at[GATES]), p.pool[t].begin()+long(board.at[HIDDEN])); if (l.shown) { const double on = l.held ? 0. : double(t)*A.dt/l.shown->seconds; Row e = p.shown(*l.shown, l.phase+on); e.resize(keep); if (!l.shown->once) e[board.n+2] += on*goes; c->example.push_back(std::move(e)); } }
        if (l.shown) { c->of = l.shown->name; if (!l.held) { const double off = c->was[0][board.n+2]-c->example[0][board.n+2]; for (auto& e : c->example) e[board.n+2] += off; } } std::lock_guard g(lock); latest.push_back(c); if (latest.size() > 48) latest.pop_front(); };
    if (!SDL_Init(SDL_INIT_VIDEO)) stop(SDL_GetError()); SDL_GL_SetAttribute(SDL_GL_MULTISAMPLEBUFFERS, 1); SDL_GL_SetAttribute(SDL_GL_MULTISAMPLESAMPLES, 4); SDL_GL_SetAttribute(SDL_GL_DEPTH_SIZE, 24);
    SDL_Window* window = SDL_CreateWindow("Creature trainer: twelve bodies, one network", 1360, 900, SDL_WINDOW_OPENGL | SDL_WINDOW_RESIZABLE | SDL_WINDOW_HIGH_PIXEL_DENSITY); SDL_GLContext gl = window ? SDL_GL_CreateContext(window) : nullptr; if (!gl) stop(SDL_GetError()); SDL_GL_SetSwapInterval(1);
#define GL_FIND(T, n) if (!(n##_ = reinterpret_cast<T>(SDL_GL_GetProcAddress(#n)))) stop("no " #n);
    GL_CALLS(GL_FIND)
    std::vector<std::pair<double, double>> size; for (auto& a : board.animals) { double lo = 1e9, hi = -1e9; for (size_t i = 0; i < a.many; i++) { const double z = a.points[i*a.stride+2]; lo = std::min(lo, z); hi = std::max(hi, z); } size.push_back({.5*(lo+hi)-a.hips[2], hi-lo}); }      // where its middle is from its hips, and its length
    Painter paint(board); Joints joints(board); std::atomic<bool> rest{false}; std::atomic<long> rounds{school.rounds}, steps{school.steps}; std::atomic<int> goal{int(ORDER[school.rounds%SKILLS])}; std::atomic<double> took{0.}, slope{0.}, capped{0.};
    std::thread trainer([&] { while (!school.halt) { if (rest) { std::this_thread::sleep_for(std::chrono::milliseconds(50)); continue; }
        const Skill s = ORDER[school.rounds%SKILLS]; goal = int(s); const Round r = school.mixed(s, few, tries); if (school.halt) break; school.save(brain); std::ofstream f(book, std::ios::app); std::lock_guard g(lock); size_t i = 0; drawn.clear();
        for (auto& [k, x] : r.of) { f << school.rounds << " " << board.animals[k.first].name << " " << k.second << " " << x.loss << " " << x.mark << "\n"; note(school.rounds, k.second, x.loss, x.mark, r.of.size(), i++); drawn += (drawn.empty() ? "" : ", ")+board.animals[k.first].name; } rounds = school.rounds; steps = school.steps; took = r.seconds; capped = r.held; slope = r.length; } });
    int one = -1; bool on = true; const Uint64 began = SDL_GetTicks(); Uint64 last = began; std::vector<Pane> show(panes); Pose p, q;
    // another try for a pane: the least seen of the latest, and not an animal and goal that is already up
    auto pick = [&](Pane& to) { std::vector<std::shared_ptr<Clip>> all; int least = 1 << 30; for (int strict = 1; strict >= 0 && all.empty(); strict--) { least = 1 << 30; for (auto& c : latest) { if (one >= 0 && c->goal != one) continue; if (strict && std::any_of(show.begin(), show.end(), [&](const Pane& o) { return &o != &to && o.clip && (o.clip == c || o.clip->who == c->who); })) continue; if (c->seen < least) { least = c->seen; all.clear(); } if (c->seen == least) all.push_back(c); } }
        if (all.empty()) { if (one >= 0 && to.clip && to.clip->goal != one) to.clip = nullptr; to.at = 0.; return; } to.clip = all[dice()%all.size()]; to.clip->seen++; to.at = 0.; to.eye = to.clip->was[0][board.n+2]; };
    while (on) {
        bool others = false; for (SDL_Event ev; SDL_PollEvent(&ev);) { if (ev.type == SDL_EVENT_QUIT) on = false; if (ev.type == SDL_EVENT_KEY_DOWN) { auto k = ev.key.key; if (k == SDLK_ESCAPE) on = false; if (k >= SDLK_1 && k < SDLK_1+SDL_Keycode(SKILLS)) { one = int(ORDER[k-SDLK_1]); others = true; } if (k == SDLK_0) { one = -1; others = true; } if (k == SDLK_SPACE) others = true; if (k == SDLK_T) rest = !rest; } }
        int w, h; SDL_GetWindowSizeInPixels(window, &w, &h); const Uint64 t = SDL_GetTicks(); const double dt = std::min(.1, double(t-last)/1000.); last = t;
        glViewport(0, 0, w, h); glClearColor(.055f, .13f, .14f, 1.f); glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT); glEnable(GL_MULTISAMPLE);
        const float u = std::max(1.f, float(h)/900.f), bar = 62.f*u, side = 290.f*u; const size_t cols = panes < 3 ? panes : panes < 7 ? (panes+1)/2 : (panes+2)/3, rows = (panes+cols-1)/cols; const float wide = (float(w)-side)/float(cols), tall = (float(h)-bar)/float(rows);
        struct Open { float x, y, w, h, much; }; std::vector<Open> open;      // the switchable layers, each as bright as it is open
        struct Label { std::string text; float x, y, size, r, g, b; }; std::vector<Label> labels; std::vector<std::pair<double, double>> curves[SKILLS]; std::string who;
        { std::lock_guard g(lock); for (auto& s : show) { if (s.clip) s.at += dt/std::max(1., .5/std::sqrt(board.animals[s.clip->who].tall)); if (others || !s.clip || s.at > double(s.clip->was.size())*s.clip->dt+.6) pick(s); } for (int s = 0; s < SKILLS; s++) curves[s] = told[s]; who = drawn; }      // a small body is quick: it is shown slowed
        for (size_t k = 0; k < panes; k++) { const size_t col = k%cols, row = k/cols; Pane& s = show[k]; const Clip* clip = s.clip.get(); const float low = float(rows-1-row)*tall, left = float(col)*wide, top = float(h)-low-tall, x = left+14*u;
            if (!clip) { labels.push_back({"waiting for the first tries", x, top+12*u, 1.4f*u, .55f, .70f, .69f}); continue; } const Animal& a = board.animals[clip->who];
            glViewport(int(left), int(low), int(wide), int(tall)); glEnable(GL_SCISSOR_TEST); glScissor(int(left), int(low), int(wide), int(tall)); glClear(GL_DEPTH_BUFFER_BIT); glEnable(GL_DEPTH_TEST);
            const size_t tick = std::min(clip->was.size()-1, size_t(s.at/clip->dt)); joints.pose(a, clip->was[tick], p); s.eye += (p.along-s.eye)*std::min(1., 6.*dt);
            const double high = std::max(a.high, 1.3*a.tall), tilt = .20, ct = std::cos(tilt), st = std::sin(tilt), hw = std::max(.80*high*double(wide)/double(tall), .60*size[clip->who].second), hh = hw*double(tall)/double(wide), mid = s.eye+size[clip->who].first, cy = .62*hh;
            const float m[16] = {0.f, 0.f, float(1/hw), float(-mid/hw), float(st/hh), float(ct/hh), 0.f, float(-cy/hh), float(ct/60), float(-st/60), 0.f, 0.f, 0.f, 0.f, 0.f, 1.f}, from[3] = {float(-1000*ct), float(1000*st), float(s.eye)}, gl_m[16] = {m[0], m[4], m[8], m[12], m[1], m[5], m[9], m[13], m[2], m[6], m[10], m[14], m[3], m[7], m[11], m[15]};
            glMatrixMode(GL_PROJECTION); glLoadMatrixf(gl_m); glMatrixMode(GL_MODELVIEW); glLoadIdentity(); const double near_ = -.9*high, far_ = 1.5*high, z0 = mid-hw, z1 = mid+hw; glBegin(GL_QUADS); glColor3f(.075f, .172f, .176f); glVertex3d(near_, -.002*high, z0); glVertex3d(near_, -.002*high, z1); glVertex3d(far_, -.002*high, z1); glVertex3d(far_, -.002*high, z0); glEnd();
            const double every = std::pow(10., std::floor(std::log10(high*.9)))*(std::log10(high*.9)-std::floor(std::log10(high*.9)) > .5 ? .5 : .2); glBegin(GL_LINES); glColor3f(.13f, .25f, .26f); for (double z = std::ceil(z0/every)*every; z < z1; z += every) { glVertex3d(near_, -.0007*high, z); glVertex3d(far_, -.0007*high, z); } glEnd();
            if (!clip->example.empty()) { joints.pose(a, clip->example[tick], q); paint.draw(clip->who, q, m, from, float(.75*high), true); } paint.draw(clip->who, p, m, from, 0.f, false); glDisable(GL_SCISSOR_TEST);
            labels.push_back({a.name, x, top+10*u, 1.9f*u, .92f, .95f, .93f}); labels.push_back({SKILL[clip->goal]+(clip->of.empty() ? "" : std::string(clip->goal == LIE ? "   dark: how it is to end up" : ":  "+clip->of)), x, top+30*u, 1.35f*u, .98f, .78f, .40f});
            labels.push_back({worth(clip->goal, clip->mark), x, top+46*u, 1.2f*u, .70f, .84f, .82f}); labels.push_back({say("a try from round %ld", clip->round)+(clip->mirror ? ", before a mirror" : ""), x, top+60*u, 1.1f*u, .55f, .70f, .69f});
            labels.push_back({"token: "+token(board.identities[size_t(clip->identity)]), x, top+tall-36*u, 1.1f*u, .70f, .84f, .82f}); for (size_t g = 0; g < clip->gates[tick].size(); g++) open.push_back({x+(float(g)+(g+1 == clip->gates[tick].size() ? .6f : 0.f))*20*u, top+tall-20*u, 16*u, 10*u, float(clip->gates[tick][g])}); }
        glViewport(0, 0, w, h); glDisable(GL_DEPTH_TEST); glMatrixMode(GL_PROJECTION); glLoadIdentity(); glOrtho(0, w, h, 0, -1, 1); glMatrixMode(GL_MODELVIEW); glLoadIdentity(); const float sx = float(w)-side, each = (float(h)-bar)/float(SKILLS); glColor3f(.03f, .08f, .09f); glRectf(0, 0, float(w), bar); glRectf(sx, bar, float(w), float(h));
        for (size_t k = 1; k < rows; k++) glRectf(0, bar+float(k)*tall-1.5f*u, sx, bar+float(k)*tall+1.5f*u); for (size_t k = 1; k < cols; k++) glRectf(float(k)*wide-1.5f*u, bar, float(k)*wide+1.5f*u, float(h));
        for (int i = 0; i < SKILLS; i++) { const Skill s = ORDER[i]; auto& c = curves[s]; const float y = bar+float(i)*each+10*u, x = sx+16*u, cw = side-32*u, ch = each-66*u, y0 = y+44*u; const bool now = int(s) == goal && !rest; if (now) { glColor3f(.07f, .17f, .17f); glRectf(sx, bar+float(i)*each, float(w), bar+float(i+1)*each); }
            labels.push_back({say("%d  %s", i+1, SKILL[s])+(now ? "  (now)" : ""), x, y, 1.45f*u, .98f, .78f, .40f}); labels.push_back({c.empty() ? "no round yet" : say("loss %.3f, first %.3f, %zu rounds", c.back().first, c.front().first, c.size()), x, y+20*u, 1.15f*u, .70f, .84f, .82f});
            if (c.size() > 1) { double hi = 1e-9; for (auto& v : c) hi = std::max(hi, v.first); glLineWidth(1.f); glColor3f(.25f, .38f, .38f); glBegin(GL_LINES); glVertex2f(x, y0+ch); glVertex2f(x+cw, y0+ch); glEnd(); glLineWidth(1.f); glColor3f(.45f, .42f, .30f); glBegin(GL_LINE_STRIP); for (size_t j = 0; j < c.size(); j++) glVertex2d(x+cw*double(j)/double(c.size()-1), y0+ch*(1.-c[j].first/hi)); glEnd();
                glLineWidth(2.5f); glColor3f(.98f, .78f, .40f); glBegin(GL_LINE_STRIP); double even = c[0].first; for (size_t j = 0; j < c.size(); j++) { even += (c[j].first-even)*std::max(.15, 1./double(j+1)); glVertex2d(x+cw*double(j)/double(c.size()-1), y0+ch*(1.-even/hi)); } glEnd(); } }
        for (auto& o : open) { glColor3f(.10f, .20f, .21f); glRectf(o.x, o.y, o.x+o.w, o.y+o.h); glColor3f(.12f+.86f*o.much, .22f+.56f*o.much, .22f+.18f*o.much); glRectf(o.x, o.y, o.x+o.w*o.much, o.y+o.h); }
        for (auto& l : labels) words(l.text, l.x, l.y, l.size, l.r, l.g, l.b); const int all = std::max(1, school.asked.load()), a1 = school.ahead, a2 = school.back;
        words(rest ? say("Training is off after round %ld", rounds.load()) : say("Round %ld: %s    %d of %d tries run, %d walked back", rounds.load()+1, SKILL[goal.load()], a1, all, a2), 18*u, 8*u, 1.5f*u, .92f, .95f, .93f);
        words(say("One network and one set of chips for all %zu bodies. Real gradients back through each whole try, then Adam: %ld steps, last round %.0f s, gradient capped on %.0f%% of its ticks. ", board.animals.size(), steps.load(), took.load(), 100*capped.load())+(who.empty() ? "" : "Last drawn: "+who), 18*u, 28*u, 1.1f*u, .70f, .84f, .82f);
        words(std::string(one < 0 ? "Showing a mix." : say("Showing only %s.", SKILL[one]))+"   1-5 one goal   0 a mix   Space show others   T training on/off   Esc quit (saved after every round)", 18*u, 43*u, 1.1f*u, .55f, .70f, .69f); glColor3f(.35f, .62f, .55f); glRectf(0, bar-3*u, float(w)*float(a1+a2)/float(2*all), bar);
        if (!shot.empty() && double(t-began)/1000. > shot_at) { std::vector<unsigned char> px(size_t(w*h*3)); glPixelStorei(GL_PACK_ALIGNMENT, 1); glReadPixels(0, 0, w, h, GL_RGB, GL_UNSIGNED_BYTE, px.data()); std::ofstream f(shot, std::ios::binary); f << "P6\n" << w << " " << h << "\n255\n"; for (int y = h-1; y >= 0; y--) f.write(reinterpret_cast<char*>(&px[size_t(y*w*3)]), w*3); std::printf("%s, %.1f frames a second now\n", glGetString(GL_RENDERER), dt > 0 ? 1/dt : 0.); on = false; }
        SDL_GL_SwapWindow(window);
    }
    SDL_HideWindow(window); school.halt = true; trainer.join(); SDL_GL_DestroyContext(gl); SDL_DestroyWindow(window); SDL_Quit(); return 0;
}
