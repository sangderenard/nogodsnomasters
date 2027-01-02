// The window on real-gradient training: what is drawn is the training itself. Every creature here is a try the trainer has just run, replayed as it
// was, with the real meshes; the numbers are that try's own. One goal a round, in turn: the example, falling, getting up, walking.
//
//   gradient_shell [--hands=N] [--tries=N] [--rate=R] [--brain=file] [--shot=seconds,file]          1-4 one animal, 0 all, T training on or off, Esc quit
#define NOMINMAX
#include <windows.h>
#undef far
#undef near
#include <atomic>
#include <chrono>
#include <mutex>
#include <sstream>
#include <thread>
#include "arena.h"
#include "shaders.h"
#include "stb_easy_font.h"
namespace grad {
#include "school.h"
}
#include <SDL3/SDL.h>
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
extern "C" void turing_validation_error(long long code) { std::fprintf(stderr, "the compiled step stopped itself: %lld\n", code); std::abort(); }
using grad::Skill; constexpr int SKILLS = grad::SKILLS; static const Skill ORDER[SKILLS] = {grad::MIRROR, grad::FALL, grad::RISE, grad::WALK};

#define GL_CALLS(X) X(PFNGLCREATESHADERPROC, glCreateShader) X(PFNGLSHADERSOURCEPROC, glShaderSource) X(PFNGLCOMPILESHADERPROC, glCompileShader) X(PFNGLGETSHADERIVPROC, glGetShaderiv) \
    X(PFNGLGETSHADERINFOLOGPROC, glGetShaderInfoLog) X(PFNGLCREATEPROGRAMPROC, glCreateProgram) X(PFNGLATTACHSHADERPROC, glAttachShader) X(PFNGLLINKPROGRAMPROC, glLinkProgram) X(PFNGLUSEPROGRAMPROC, glUseProgram) \
    X(PFNGLGETATTRIBLOCATIONPROC, glGetAttribLocation) X(PFNGLGETUNIFORMLOCATIONPROC, glGetUniformLocation) X(PFNGLGENBUFFERSPROC, glGenBuffers) X(PFNGLBINDBUFFERPROC, glBindBuffer) X(PFNGLBUFFERDATAPROC, glBufferData) \
    X(PFNGLENABLEVERTEXATTRIBARRAYPROC, glEnableVertexAttribArray) X(PFNGLDISABLEVERTEXATTRIBARRAYPROC, glDisableVertexAttribArray) X(PFNGLVERTEXATTRIBPOINTERPROC, glVertexAttribPointer) X(PFNGLVERTEXATTRIB3FPROC, glVertexAttrib3f) \
    X(PFNGLUNIFORM4FVPROC, glUniform4fv) X(PFNGLUNIFORM3FPROC, glUniform3f) X(PFNGLUNIFORM1FPROC, glUniform1f) X(PFNGLUNIFORMMATRIX4FVPROC, glUniformMatrix4fv)
#define GL_NAME(T, n) static T n##_;
GL_CALLS(GL_NAME)


struct Pose { std::vector<float> rig = std::vector<float>(480, 0.f); double along = 0.; };
// A try as it was: where the body was at every tick, and, when it was copying, where the example was.
struct Clip { std::vector<Row> was, example; double dt = 0.; long round = 0; double loss = 0., mark = 0.; std::string of; };
struct Cell { std::mutex lock; std::shared_ptr<const Clip> newest, playing; double at = 0.; std::vector<std::pair<double, double>> told; };      // `told`: every round's loss and mark

struct Mesh { GLuint points, faces; int corners; };
struct Painter {
    GLuint program; GLint at[5], rig, view, stand, flat, eye; std::vector<Mesh> meshes;
    static GLuint shader(GLenum kind, const char* text) { GLuint s = glCreateShader_(kind); glShaderSource_(s, 1, &text, nullptr); glCompileShader_(s); GLint ok; glGetShaderiv_(s, GL_COMPILE_STATUS, &ok); if (!ok) { char why[2000]; glGetShaderInfoLog_(s, 2000, nullptr, why); std::fprintf(stderr, "%s\n", why); std::exit(1); } return s; }
    explicit Painter(const Zoo& z) {
        program = glCreateProgram_(); glAttachShader_(program, shader(GL_VERTEX_SHADER, BODY_V)); glAttachShader_(program, shader(GL_FRAGMENT_SHADER, BODY_F)); glLinkProgram_(program);
        const char* names[] = {"at", "normal", "ink", "bones", "shares"}; for (int i = 0; i < 5; i++) at[i] = glGetAttribLocation_(program, names[i]);
        rig = glGetUniformLocation_(program, "rig"); view = glGetUniformLocation_(program, "view"); stand = glGetUniformLocation_(program, "stand"); flat = glGetUniformLocation_(program, "flat_"); eye = glGetUniformLocation_(program, "eye");
        for (auto& a : z.animals) { std::vector<float> v(a.vertices, a.vertices+size_t(a.many)*size_t(a.stride)); std::vector<uint32_t> f(a.faces, a.faces+a.corners); Mesh m; m.corners = a.corners; glGenBuffers_(1, &m.points); glGenBuffers_(1, &m.faces);
            glBindBuffer_(GL_ARRAY_BUFFER, m.points); glBufferData_(GL_ARRAY_BUFFER, GLsizeiptr(v.size()*4), v.data(), GL_STATIC_DRAW); glBindBuffer_(GL_ELEMENT_ARRAY_BUFFER, m.faces); glBufferData_(GL_ELEMENT_ARRAY_BUFFER, GLsizeiptr(f.size()*4), f.data(), GL_STATIC_DRAW); meshes.push_back(m); }
    }
    void draw(size_t i, const Pose& p, const float* m, const float* from, float aside, bool ghost) {
        glUseProgram_(program); const Mesh& k = meshes[i]; glBindBuffer_(GL_ARRAY_BUFFER, k.points); glBindBuffer_(GL_ELEMENT_ARRAY_BUFFER, k.faces); const int wide[] = {3, 3, 3, 4, 4}; size_t off = 0;
        for (int j = 0; j < 5; j++) { if (at[j] >= 0) { if (j == 2 && ghost) { glDisableVertexAttribArray_(GLuint(at[j])); glVertexAttrib3f_(GLuint(at[j]), .10f, .20f, .22f); } else { glEnableVertexAttribArray_(GLuint(at[j])); glVertexAttribPointer_(GLuint(at[j]), wide[j], GL_FLOAT, GL_FALSE, 17*4, reinterpret_cast<void*>(off*4)); } } off += size_t(wide[j]); }
        glUniform4fv_(rig, 120, p.rig.data()); glUniformMatrix4fv_(view, 1, GL_TRUE, m); glUniform3f_(eye, from[0], from[1], from[2]); glUniform3f_(stand, aside, 0.f, 0.f);
        for (float f : {1.f, 0.f}) { glUniform1f_(flat, f); glDrawElements(GL_TRIANGLES, k.corners, GL_UNSIGNED_INT, nullptr); }
        for (int j = 0; j < 5; j++) if (at[j] >= 0) glDisableVertexAttribArray_(GLuint(at[j])); glBindBuffer_(GL_ARRAY_BUFFER, 0); glBindBuffer_(GL_ELEMENT_ARRAY_BUFFER, 0); glUseProgram_(0);
    }
};

static void words(const std::string& text, float x, float y, float size, float r, float g, float b) {
    static char quads[90000]; unsigned char ink[4] = {static_cast<unsigned char>(255*r), static_cast<unsigned char>(255*g), static_cast<unsigned char>(255*b), 255}; std::string t = text;
    int n = stb_easy_font_print(0.f, 0.f, t.data(), ink, quads, sizeof(quads)); glPushMatrix(); glTranslatef(x, y, 0.f); glScalef(size, size, 1.f); glEnableClientState(GL_VERTEX_ARRAY); glEnableClientState(GL_COLOR_ARRAY);
    glVertexPointer(3, GL_FLOAT, 16, quads); glColorPointer(4, GL_UNSIGNED_BYTE, 16, quads+12); glDrawArrays(GL_QUADS, 0, n*4); glDisableClientState(GL_COLOR_ARRAY); glDisableClientState(GL_VERTEX_ARRAY); glPopMatrix(); }
static std::string say(const char* f, auto... x) { char b[300]; std::snprintf(b, sizeof b, f, x...); return b; }


// Bone by bone, from the joints: creature/native.py's own `motion` kernel.
struct Joints { const Zoo& z; Body b; size_t motion = 0; Joints(const Zoo& z_, const Animal& a) : z(z_), b(z_, a) { while (z.calls[motion].name != "motion") motion++; }
    void pose(const Row& s, size_t n, Pose& p) { std::copy_n(&s[0], n, b.span("q")); std::copy_n(&s[n], 3, b.span("hips")); std::copy_n(&s[n+3], 9, b.span("turn")); z.calls[motion].run(b.tables[motion].data(), 0); const double *fs = b.span("frame"), *ps = b.span("pivot"); const Animal& a = b.a;
        for (int i = 0; i < a.bones && i < 40; i++) { const int k = int(a.last[i]); const double *f = fs+9*k, *at = ps+3*k, *d = a.local+3*i; for (int r = 0; r < 3; r++) { float* o = &p.rig[size_t(12*i+4*r)]; for (int c = 0; c < 3; c++) o[c] = float(f[3*r+c]); o[3] = float(at[r]+f[3*r]*d[0]+f[3*r+1]*d[1]+f[3*r+2]*d[2]); } } p.along = s[n+2]; } };
static std::string worth(Skill s, double m) { return s == grad::MIRROR ? say("%.3f away from the example", m) : s == grad::FALL ? say("pain %.2f", m) : s == grad::RISE ? say("hips at %.0f%% of standing height at the end", 100*m) : say("%.2f body heights covered", m); }

int main(int argc, char** argv) {
    std::string here = SDL_GetBasePath() ? SDL_GetBasePath() : "./", brain = here+"brains/gradient.bin", shot; double shot_at = 0., rate = 1e-3; int hands = std::max(2, int(std::thread::hardware_concurrency())*3/4), tries = 0;
    for (int i = 1; i < argc; i++) { std::string a = argv[i]; if (a.starts_with("--hands=")) hands = std::max(1, std::atoi(a.c_str()+8)); if (a.starts_with("--tries=")) tries = std::atoi(a.c_str()+8); if (a.starts_with("--rate=")) rate = std::atof(a.c_str()+7); if (a.starts_with("--brain=")) brain = a.substr(8); if (a.starts_with("--shot=")) { shot = a.substr(a.find(',')+1); shot_at = std::atof(a.c_str()+7); } }
    Zoo z(here+"meshes/"); grad::Board board(here); grad::School school(board, hands); school.rate = rate; school.load(brain); const size_t n = board.animals.size(); if (!tries) tries = std::max(2, int(std::ceil(double(hands)/double(n))));
    std::vector<size_t> mesh; for (auto& a : board.animals) { size_t k = 0; while (k < z.animals.size() && z.animals[k].name != a.name) k++; if (k == z.animals.size()) grad::stop("no mesh for "+a.name); mesh.push_back(k); }
    std::vector<Cell> cells(n*size_t(SKILLS)); const std::string book = brain+".txt";                                // the book: a line for every animal and round
    { std::ifstream f(book); std::string name; long r; int s; double l, m; while (f >> r >> name >> s >> l >> m) for (size_t a = 0; a < n; a++) if (board.animals[a].name == name && r <= school.rounds) cells[a*size_t(SKILLS)+size_t(s)].told.push_back({l, m}); }
    school.watch = [&](size_t a, Skill s, const grad::Lesson& l, const grad::Player& p, const grad::Told& o) { auto c = std::make_shared<Clip>(); const auto& A = board.animals[a]; c->dt = A.dt; c->round = school.rounds+1; c->loss = o.loss; c->mark = school.mark(s, o); const double goes = l.shown ? l.shown->goes[2] : 0.;
        for (size_t t = 0; t < p.pool.size(); t++) { c->was.emplace_back(p.pool[t].begin(), p.pool[t].begin()+long(A.n+12)); if (l.shown) { const double on = double(t)*A.dt/l.shown->seconds; Row e = p.shown(*l.shown, l.phase+on); e.resize(A.n+12); e[A.n+2] += on*goes; c->example.push_back(std::move(e)); } }
        if (l.shown) { c->of = l.shown->name; const double off = c->was[0][A.n+2]-c->example[0][A.n+2]; for (auto& e : c->example) e[A.n+2] += off; } Cell& k = cells[a*size_t(SKILLS)+size_t(s)]; std::lock_guard g(k.lock); k.newest = c; if (!k.playing) k.playing = c; };
    if (!SDL_Init(SDL_INIT_VIDEO)) { std::fprintf(stderr, "%s\n", SDL_GetError()); return 1; }
    SDL_GL_SetAttribute(SDL_GL_MULTISAMPLEBUFFERS, 1); SDL_GL_SetAttribute(SDL_GL_MULTISAMPLESAMPLES, 4); SDL_GL_SetAttribute(SDL_GL_DEPTH_SIZE, 24);
    SDL_Window* window = SDL_CreateWindow("Creature trainer: real gradients", 1280, 900, SDL_WINDOW_OPENGL | SDL_WINDOW_RESIZABLE | SDL_WINDOW_HIGH_PIXEL_DENSITY);
    SDL_GLContext gl = window ? SDL_GL_CreateContext(window) : nullptr; if (!gl) { std::fprintf(stderr, "%s\n", SDL_GetError()); return 1; } SDL_GL_SetSwapInterval(1);
#define GL_FIND(T, n) if (!(n##_ = reinterpret_cast<T>(SDL_GL_GetProcAddress(#n)))) { std::fprintf(stderr, "no " #n "\n"); return 1; }
    GL_CALLS(GL_FIND)
    Painter paint(z); std::vector<std::unique_ptr<Joints>> joints; for (size_t a : mesh) joints.push_back(std::make_unique<Joints>(z, z.animals[a]));
    std::atomic<bool> rest{false}; std::atomic<long> rounds{school.rounds}, steps{school.steps}; std::atomic<int> goal{int(ORDER[school.rounds%SKILLS])}; std::atomic<double> took{0.}, slope{0.};
    std::thread trainer([&] { while (!school.halt) { if (rest) { std::this_thread::sleep_for(std::chrono::milliseconds(50)); continue; }
        const Skill s = ORDER[school.rounds%SKILLS]; goal = int(s); std::vector<std::pair<size_t, Skill>> who; for (int t = 0; t < tries; t++) for (size_t a = 0; a < n; a++) who.push_back({a, s}); const grad::Round r = school.round(who); if (school.halt) break; school.save(brain); std::ofstream f(book, std::ios::app);
        for (size_t a = 0; a < n; a++) for (int k = 0; k < SKILLS; k++) if (r.tries[a][k]) { f << school.rounds << " " << board.animals[a].name << " " << k << " " << r.loss[a][k] << " " << r.mark[a][k] << "\n"; Cell& c = cells[a*size_t(SKILLS)+size_t(k)]; std::lock_guard g(c.lock); c.told.push_back({r.loss[a][k], r.mark[a][k]}); } rounds = school.rounds; steps = school.steps; took = r.seconds; slope = r.length; } });
    int one = -1; bool on = true; const Uint64 began = SDL_GetTicks(); Uint64 last = began; std::vector<double> eye(cells.size(), 0.); Pose p, q;
    while (on) {
        for (SDL_Event ev; SDL_PollEvent(&ev);) { if (ev.type == SDL_EVENT_QUIT) on = false; if (ev.type == SDL_EVENT_KEY_DOWN) { auto k = ev.key.key; if (k == SDLK_ESCAPE) on = false; if (k >= SDLK_1 && k < SDLK_1+SDL_Keycode(n)) one = int(k-SDLK_1); if (k == SDLK_0) one = -1; if (k == SDLK_T) rest = !rest; } }
        int w, h; SDL_GetWindowSizeInPixels(window, &w, &h); const Uint64 t = SDL_GetTicks(); const double dt = std::min(.1, double(t-last)/1000.); last = t;
        glViewport(0, 0, w, h); glClearColor(.055f, .13f, .14f, 1.f); glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT); glEnable(GL_MULTISAMPLE);
        const float u = std::max(1.f, float(h)/900.f), bar = 62.f*u; const size_t cols = one < 0 ? n : 2, rows = one < 0 ? size_t(SKILLS) : 2; const float wide = float(w)/float(cols), tall = (float(h)-bar)/float(rows);
        struct Label { std::string text; float x, y, size, r, g, b; }; std::vector<Label> labels;
        for (size_t k = 0; k < cols*rows; k++) { const size_t col = k%cols, row = k/cols, i = one < 0 ? col : size_t(one); const Skill s = ORDER[one < 0 ? row : k]; const size_t which = i*size_t(SKILLS)+size_t(s); const Animal& a = z.animals[mesh[i]]; Cell& c = cells[which]; std::shared_ptr<const Clip> clip; std::vector<std::pair<double, double>> told; double at;
            { std::lock_guard g(c.lock); if (c.playing) { c.at += dt; if (c.at > double(c.playing->was.size())*c.playing->dt+.5) { c.at = 0.; c.playing = c.newest; } } clip = c.playing; told = c.told; at = c.at; }
            const float low = float(rows-1-row)*tall, left = float(col)*wide, top = float(h)-low-tall; glViewport(int(left), int(low), int(wide), int(tall)); glEnable(GL_SCISSOR_TEST); glScissor(int(left), int(low), int(wide), int(tall)); glClear(GL_DEPTH_BUFFER_BIT); glEnable(GL_DEPTH_TEST);
            size_t tick = 0; if (clip) { tick = std::min(clip->was.size()-1, size_t(at/clip->dt)); joints[i]->pose(clip->was[tick], board.animals[i].n, p); if (tick == 0) eye[which] = p.along; eye[which] += (p.along-eye[which])*std::min(1., 6.*dt); }
            const double tilt = .20, ct = std::cos(tilt), st = std::sin(tilt), hh = .80*a.high, hw = hh*double(wide)/double(tall), mid = eye[which]-.12*hw, cy = .56*a.high;
            const float m[16] = {0.f, 0.f, float(1/hw), float(-mid/hw), float(st/hh), float(ct/hh), 0.f, float(-cy/hh), float(ct/60), float(-st/60), 0.f, 0.f, 0.f, 0.f, 0.f, 1.f}, from[3] = {float(-1000*ct), float(1000*st), float(eye[which])}, gl_m[16] = {m[0], m[4], m[8], m[12], m[1], m[5], m[9], m[13], m[2], m[6], m[10], m[14], m[3], m[7], m[11], m[15]};
            glMatrixMode(GL_PROJECTION); glLoadMatrixf(gl_m); glMatrixMode(GL_MODELVIEW); glLoadIdentity(); const double near_ = -.9*a.high, far_ = 1.5*a.high, z0 = mid-hw, z1 = mid+hw; const bool now = int(s) == goal && !rest;
            glBegin(GL_QUADS); if (now) glColor3f(.085f, .195f, .195f); else glColor3f(.070f, .155f, .162f); glVertex3d(near_, -.003, z0); glVertex3d(near_, -.003, z1); glVertex3d(far_, -.003, z1); glVertex3d(far_, -.003, z0); glEnd();
            const double every = a.high < .6 ? .1 : .25; glBegin(GL_LINES); for (double x = std::ceil(z0/every)*every; x < z1; x += every) { const bool metre = std::fabs(x-std::round(x)) < 1e-6; glColor3f(metre ? .24f : .12f, metre ? .38f : .23f, metre ? .39f : .24f); glVertex3d(near_, -.001, x); glVertex3d(far_, -.001, x); } glEnd();
            if (clip) { if (!clip->example.empty()) { joints[i]->pose(clip->example[tick], board.animals[i].n, q); paint.draw(mesh[i], q, m, from, float(.75*a.high), true); } paint.draw(mesh[i], p, m, from, 0.f, false); }
            glDisable(GL_SCISSOR_TEST); const float x = left+14*u, cw = std::min(190*u, .3f*wide), cx = left+wide-cw-14*u;
            labels.push_back({a.name, x, top+10*u, 1.9f*u, .92f, .95f, .93f}); labels.push_back({grad::SKILL[s]+std::string(now ? "   practising now" : ""), x, top+30*u, 1.35f*u, .98f, .78f, .40f});
            labels.push_back({clip ? worth(s, clip->mark) : s == grad::RISE ? "waits until it has fallen over" : "no try yet", x, top+46*u, 1.2f*u, .70f, .84f, .82f}); if (clip) labels.push_back({say("a try from round %ld, loss %.3f", clip->round, clip->loss)+(clip->of.empty() ? "" : "   dark: "+clip->of), x, top+60*u, 1.1f*u, .55f, .70f, .69f});
            glViewport(0, 0, w, h); glDisable(GL_DEPTH_TEST); glMatrixMode(GL_PROJECTION); glLoadIdentity(); glOrtho(0, w, h, 0, -1, 1); glMatrixMode(GL_MODELVIEW); glLoadIdentity();
            labels.push_back({told.empty() ? "loss" : say("loss %.3f, first %.3f", told.back().first, told.front().first), cx, top+10*u, 1.1f*u, .70f, .84f, .82f});
            if (told.size() > 1) { double hi = 1e-9; for (auto& v : told) hi = std::max(hi, v.first); const float ch = std::min(44*u, .3f*tall), y0 = top+26*u; glLineWidth(2.f); glColor3f(.98f, .78f, .40f); glBegin(GL_LINE_STRIP); for (size_t j = 0; j < told.size(); j++) glVertex2d(cx+cw*double(j)/double(told.size()-1), y0+ch*(1.-std::max(0., told[j].first)/hi)); glEnd(); glLineWidth(1.f); glColor3f(.25f, .38f, .38f); glBegin(GL_LINES); glVertex2f(cx, y0+ch); glVertex2f(cx+cw, y0+ch); glEnd(); } }
        glViewport(0, 0, w, h); glDisable(GL_DEPTH_TEST); glMatrixMode(GL_PROJECTION); glLoadIdentity(); glOrtho(0, w, h, 0, -1, 1); glMatrixMode(GL_MODELVIEW); glLoadIdentity(); glColor3f(.03f, .08f, .09f); glRectf(0, 0, float(w), bar);
        for (size_t k = 1; k < rows; k++) glRectf(0, bar+float(k)*tall-1.5f*u, float(w), bar+float(k)*tall+1.5f*u); for (size_t k = 1; k < cols; k++) glRectf(float(k)*wide-1.5f*u, bar, float(k)*wide+1.5f*u, float(h));
        for (auto& l : labels) words(l.text, l.x, l.y, l.size, l.r, l.g, l.b); const int all = std::max(1, school.asked.load()), a1 = school.ahead, a2 = school.back;
        words(rest ? say("Training is off after round %ld", rounds.load()) : say("Round %ld: %s    %d of %d tries run, %d walked back", rounds.load()+1, grad::SKILL[goal.load()], a1, all, a2), 18*u, 8*u, 1.5f*u, .92f, .95f, .93f);
        words(say("Real gradients, from the end of each try back through the body, the network and its memory to its first moment, then Adam.  %ld steps, last one %.0f s, gradient %.2f", steps.load(), took.load(), slope.load()), 18*u, 28*u, 1.1f*u, .70f, .84f, .82f);
        words(say("1-%zu one animal   0 all   T training on/off   Esc quit (it is saved after every round)", n), 18*u, 43*u, 1.1f*u, .55f, .70f, .69f); glColor3f(.35f, .62f, .55f); glRectf(0, bar-3*u, float(w)*float(a1+a2)/float(2*all), bar);
        if (!shot.empty() && double(t-began)/1000. > shot_at) { std::vector<unsigned char> px(size_t(w*h*3)); glPixelStorei(GL_PACK_ALIGNMENT, 1); glReadPixels(0, 0, w, h, GL_RGB, GL_UNSIGNED_BYTE, px.data()); std::ofstream f(shot, std::ios::binary); f << "P6\n" << w << " " << h << "\n255\n"; for (int y = h-1; y >= 0; y--) f.write(reinterpret_cast<char*>(&px[size_t(y*w*3)]), w*3); std::printf("%s, %.1f frames a second now\n", glGetString(GL_RENDERER), dt > 0 ? 1/dt : 0.); on = false; }
        SDL_GL_SwapWindow(window);
    }
    SDL_HideWindow(window); school.halt = true; trainer.join(); SDL_GL_DestroyContext(gl); SDL_DestroyWindow(window); SDL_Quit(); return 0;
}
