// The creature trainer's window: SDL3 and OpenGL as studio_shell.cpp opens them, the real meshes drawn with creature/window.py's shaders,
// seen from the side with no perspective. The shell only shows: bodies run on their own threads, and the trainer on others.
//
//   trainer_shell [--steer] [--hands=N] [--pairs=N] [--brain=file] [--still]           1-4 one animal, 0 all, Space start the runs again, T training on or off, Esc quit
#include "trainer.h"
#include "shaders.h"
#include "stb_easy_font.h"
#include <SDL3/SDL.h>
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
extern "C" void turing_validation_error(long long code) { std::fprintf(stderr, "the compiled step stopped itself: %lld\n", code); std::abort(); }

#define GL_CALLS(X) X(PFNGLCREATESHADERPROC, glCreateShader) X(PFNGLSHADERSOURCEPROC, glShaderSource) X(PFNGLCOMPILESHADERPROC, glCompileShader) X(PFNGLGETSHADERIVPROC, glGetShaderiv) \
    X(PFNGLGETSHADERINFOLOGPROC, glGetShaderInfoLog) X(PFNGLCREATEPROGRAMPROC, glCreateProgram) X(PFNGLATTACHSHADERPROC, glAttachShader) X(PFNGLLINKPROGRAMPROC, glLinkProgram) X(PFNGLUSEPROGRAMPROC, glUseProgram) \
    X(PFNGLGETATTRIBLOCATIONPROC, glGetAttribLocation) X(PFNGLGETUNIFORMLOCATIONPROC, glGetUniformLocation) X(PFNGLGENBUFFERSPROC, glGenBuffers) X(PFNGLBINDBUFFERPROC, glBindBuffer) X(PFNGLBUFFERDATAPROC, glBufferData) \
    X(PFNGLENABLEVERTEXATTRIBARRAYPROC, glEnableVertexAttribArray) X(PFNGLDISABLEVERTEXATTRIBARRAYPROC, glDisableVertexAttribArray) X(PFNGLVERTEXATTRIBPOINTERPROC, glVertexAttribPointer) X(PFNGLVERTEXATTRIB3FPROC, glVertexAttrib3f) \
    X(PFNGLUNIFORM4FVPROC, glUniform4fv) X(PFNGLUNIFORM3FPROC, glUniform3f) X(PFNGLUNIFORM1FPROC, glUniform1f) X(PFNGLUNIFORMMATRIX4FVPROC, glUniformMatrix4fv)
#define GL_NAME(T, n) static T n##_;
GL_CALLS(GL_NAME)

// What a body shown in the window does next: the lesson its animal is at, by the network as it is now.
struct Plan { Row brain; bool steers = false; int lesson = 0; Stage stage = FALL; Trouble by{}; const Row* lies = nullptr; };
// One body at its lesson in real time, and the pose it was last in.
struct Runner {
    struct Pose { std::vector<float> rig; double along = 0., gone = 0., up = 1., time = 0.; int lesson = 0, stage = 0; double shove = 0., lack[WANTS_]{}; };
    const Zoo& z; const Animal& a; std::function<Plan(int)> ask; std::mutex lock; Pose shown; std::atomic<bool> stop{false}, again{false}; std::atomic<double> record{0.}; std::thread self;
    Runner(const Zoo& z_, const Animal& a_, std::function<Plan(int)> f) : z(z_), a(a_), ask(std::move(f)) { shown.rig.assign(480, 0.f); self = std::thread([this] { run(); }); }
    ~Runner() { stop = true; self.join(); }
    void run() {
        Body b(z, a); b.steps = true; Desires d(b); Plan now_; int run = 0; double was = 0., felt[WANTS_]{};
        auto begin = [&] { now_ = ask(run++); b.steers = now_.steers; b.stand(); b.drives = HEAD[now_.stage]; b.learn(now_.brain.data()); was = b.sense[16]; std::fill_n(felt, WANTS_, 0.); };
        begin(); auto last = std::chrono::steady_clock::now(); double owed = 0.;
        while (!stop) {
            auto now = std::chrono::steady_clock::now(); owed = std::min(owed+std::chrono::duration<double>(now-last).count(), .1); last = now;
            if (owed < a.dt) { std::this_thread::sleep_for(std::chrono::milliseconds(1)); continue; }
            while (owed >= a.dt) { owed -= a.dt; if (b.ticks == STILL) { d.begin(); was = b.sense[16]; const double v = now_.by.speed*std::sqrt(a.tall); if (now_.lies) b.lie(*now_.lies); else b.shove(v*std::sin(now_.by.angle), v*std::cos(now_.by.angle)); b.unhurt(); was = b.sense[16]; } b.tick(); if (b.ticks > STILL) { d.look(); for (int w = 0; w < WANTS_; w++) felt[w] += std::min(1., a.dt/.12)*(d.now[w]-felt[w]); } }
            const double gone = b.ticks > STILL ? b.sense[16]-was : 0.;
            static const double LONG[STAGES] = {4., 7., 7.};                                // s: the one in front and the one behind start together
            if (!b.sound() || double(b.ticks-STILL)*a.dt > LONG[now_.stage] || again.exchange(false)) { begin(); continue; }
            if (now_.stage == WALK && gone > record) record = gone;
            static const int frame = z.span.at("frame"), pivot = z.span.at("pivot"); std::lock_guard l(lock);
            for (int i = 0; i < a.bones && i < 40; i++) { const int k = int(a.last[i]); const double* f = b.s[size_t(frame)]+9*k, *p = b.s[size_t(pivot)]+3*k, *d = a.local+3*i;
                for (int r = 0; r < 3; r++) { float* o = &shown.rig[size_t(12*i+4*r)]; for (int c = 0; c < 3; c++) o[c] = float(f[3*r+c]); o[3] = float(p[r]+f[3*r]*d[0]+f[3*r+1]*d[1]+f[3*r+2]*d[2]); } }
            shown.along = b.sense[16]; shown.gone = gone; shown.up = b.being[4]; shown.time = double(b.ticks)*a.dt; shown.lesson = now_.lesson; shown.stage = now_.stage; shown.shove = now_.by.speed*std::sqrt(a.tall); std::copy_n(felt, WANTS_, shown.lack);
        }
    }
    Pose pose() { std::lock_guard l(lock); return shown; }
};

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
    void draw(size_t i, const Runner::Pose& p, const float* m, const float* from, float aside, bool ghost) {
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

int main(int argc, char** argv) {
    std::string folder = SDL_GetBasePath() ? SDL_GetBasePath() : "./", shot; double shot_at = 0.; Trainer::Setting set; set.hands = std::max(2, int(std::thread::hardware_concurrency())*2/3); set.file = folder+"brains/stages.bin"; bool still = false;
    for (int i = 1; i < argc; i++) { std::string a = argv[i]; if (a.starts_with("--hands=")) set.hands = std::max(1, std::atoi(a.c_str()+8)); if (a.starts_with("--pairs=")) set.pairs = std::max(4, std::atoi(a.c_str()+8)); if (a.starts_with("--brain=")) set.file = a.substr(8); if (a == "--still") still = true; if (a == "--steer") { set.steers = true; set.nudge = .4; set.step = .25; if (set.file.ends_with("stages.bin")) set.file = folder+"brains/steering.bin"; } if (a.starts_with("--shot=")) { shot = a.substr(a.find(',')+1); shot_at = std::atof(a.c_str()+7); } }
    std::error_code e; std::filesystem::create_directories(std::filesystem::path(set.file).parent_path(), e);
    Zoo z(folder); const size_t n = z.animals.size();
    if (!SDL_Init(SDL_INIT_VIDEO)) { std::fprintf(stderr, "%s\n", SDL_GetError()); return 1; }
    SDL_GL_SetAttribute(SDL_GL_MULTISAMPLEBUFFERS, 1); SDL_GL_SetAttribute(SDL_GL_MULTISAMPLESAMPLES, 4); SDL_GL_SetAttribute(SDL_GL_DEPTH_SIZE, 24);
    SDL_Window* window = SDL_CreateWindow("Creature trainer", 1280, 860, SDL_WINDOW_OPENGL | SDL_WINDOW_RESIZABLE | SDL_WINDOW_HIGH_PIXEL_DENSITY);
    SDL_GLContext gl = window ? SDL_GL_CreateContext(window) : nullptr; if (!gl) { std::fprintf(stderr, "%s\n", SDL_GetError()); return 1; } SDL_GL_SetSwapInterval(1);
#define GL_FIND(T, n) if (!(n##_ = reinterpret_cast<T>(SDL_GL_GetProcAddress(#n)))) { std::fprintf(stderr, "no " #n "\n"); return 1; }
    GL_CALLS(GL_FIND)
    Painter paint(z); auto trainer = std::make_unique<Trainer>(z, set); trainer->rest = still; trainer->begin();
    std::vector<std::unique_ptr<Runner>> now, first;
    for (size_t i = 0; i < n; i++) { const Animal& a = z.animals[i];
        auto plan = [&, i](int run, bool taught) { Plan p; std::lock_guard l(trainer->lock); p.steers = set.steers; p.brain = taught ? trainer->start : trainer->brain; p.lesson = trainer->steps; p.stage = Stage(run % STAGES); if (!trainer->ready) { p.stage = FALL; p.by = fall(run*5 % FALLS); return p; }
            const auto& k = trainer->falls[i]; const int one = k[size_t(run*5) % k.size()]; p.by = fall(one); if (p.stage == RISE) p.lies = &trainer->drops[i][size_t(one)].lies; if (p.stage == WALK) p.by = {SHOVE[0]+(SHOVE[1]-SHOVE[0])*double(run*3 % 5)/4., 0.}; return p; };
        now.push_back(std::make_unique<Runner>(z, a, [plan](int run) { return plan(run, false); })); first.push_back(std::make_unique<Runner>(z, a, [plan](int run) { return plan(run, true); })); }
    std::vector<double> eye(n, 0.); int one = -1; bool on = true; const Uint64 began = SDL_GetTicks(); Uint64 last = began; size_t was_tries = 0; double speed = 0.; Uint64 counted = began;
    while (on) {
        for (SDL_Event ev; SDL_PollEvent(&ev);) { if (ev.type == SDL_EVENT_QUIT) on = false; if (ev.type == SDL_EVENT_KEY_DOWN) { auto k = ev.key.key; if (k == SDLK_ESCAPE) on = false; if (k >= SDLK_1 && k < SDLK_1+SDL_Keycode(n)) one = int(k-SDLK_1); if (k == SDLK_0) one = -1;
            if (k == SDLK_SPACE) for (auto* all : {&now, &first}) for (auto& r : *all) r->again = true; if (k == SDLK_T) trainer->rest = !trainer->rest; } }
        int w, h; SDL_GetWindowSizeInPixels(window, &w, &h); Uint64 t = SDL_GetTicks(); double dt = double(t-last)/1000.; last = t; if (t-counted > 3000) { size_t k = size_t(trainer->tries); speed = 1000.*double(k-was_tries)/double(t-counted); was_tries = k; counted = t; }
        std::vector<Trainer::Turn> told; int steps; { std::lock_guard l(trainer->lock); told = trainer->told; steps = trainer->steps; }
        glViewport(0, 0, w, h); glClearColor(.055f, .13f, .14f, 1.f); glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT); glEnable(GL_MULTISAMPLE);
        const float u = std::max(1.f, float(h)/860.f), bar = 46.f*u; const size_t lanes = one < 0 ? n : 1; const float tall = (float(h)-bar)/float(lanes);
        struct Label { std::string text; float x, y, size, r, g, b; }; std::vector<Label> labels;
        for (size_t k = 0; k < lanes; k++) { const size_t i = one < 0 ? k : size_t(one); const Animal& a = z.animals[i]; auto p = now[i]->pose(), q = first[i]->pose();
            const float low = float(lanes-1-k)*tall; glViewport(0, int(low), w, int(tall)); glClear(GL_DEPTH_BUFFER_BIT); glEnable(GL_DEPTH_TEST);
            eye[i] += (p.along-eye[i])*std::min(1., 6.*dt); if (std::fabs(p.along-eye[i]) > 3*a.high) eye[i] = p.along;
            // from the side and a little above, no perspective: right is the way they walk (z), so a metre is a metre everywhere in the lane
            const double tilt = .20, ct = std::cos(tilt), st = std::sin(tilt), hh = .80*a.high, hw = hh*double(w)/double(tall), mid = eye[i]+.25*hw, cy = .48*a.high;
            const float m[16] = {0.f, 0.f, float(1/hw), float(-mid/hw), float(st/hh), float(ct/hh), 0.f, float(-cy/hh), float(ct/60), float(-st/60), 0.f, 0.f, 0.f, 0.f, 0.f, 1.f};
            const float from[3] = {float(-1000*ct), float(1000*st), float(eye[i])};
            const float gl_m[16] = {m[0], m[4], m[8], m[12], m[1], m[5], m[9], m[13], m[2], m[6], m[10], m[14], m[3], m[7], m[11], m[15]};
            glMatrixMode(GL_PROJECTION); glLoadMatrixf(gl_m); glMatrixMode(GL_MODELVIEW); glLoadIdentity(); const double near_ = -.9*a.high, far_ = 1.5*a.high, z0 = mid-hw, z1 = mid+hw;
            glBegin(GL_QUADS); glColor3f(.075f, .165f, .172f); glVertex3d(near_, -.003, z0); glVertex3d(near_, -.003, z1); glVertex3d(far_, -.003, z1); glVertex3d(far_, -.003, z0); glEnd();
            const double every = a.high < .6 ? .25 : 1.; glBegin(GL_LINES); for (double x = std::ceil(z0/every)*every; x < z1; x += every) { bool metre = std::fabs(x-std::round(x)) < 1e-6; glColor3f(metre ? .22f : .12f, metre ? .36f : .23f, metre ? .37f : .24f); glVertex3d(near_, -.001, x); glVertex3d(far_, -.001, x); } glEnd();
            auto pixel = [&](double x, double y, double along) { return std::pair{float((along-mid)/hw*.5+.5)*float(w), float(h)-low-float((st*x+ct*y-cy)/hh*.5+.5)*tall}; };
            for (double x = std::ceil(z0); x < z1; x += 1.) { auto [px, py] = pixel(near_, 0., x); labels.push_back({say("%.0f m", x), px+4*u, py-11*u, 1.1f*u, .45f, .62f, .62f}); }
            const double best = now[i]->record; if (best > .05) { glLineWidth(3.f); glBegin(GL_LINES); glColor3f(.93f, .40f, .36f); glVertex3d(far_, 0., best); glVertex3d(near_, 0., best); glEnd(); glLineWidth(1.f); auto [px, py] = pixel(far_, 0., best); labels.push_back({"furthest", px+4*u, py-12*u, 1.1f*u, .93f, .50f, .45f}); }
            paint.draw(i, q, m, from, float(.75*a.high), true); paint.draw(i, p, m, from, 0.f, false);
            const float top = float(h)-low-tall; const Stage at = Stage(p.stage); std::vector<double> marks, last_(STAGES, -1e9); for (auto& x : told) { last_[size_t(x.stage[i])] = x.mark[i]; if (int(x.stage[i]) == at) marks.push_back(x.mark[i]); }
            labels.push_back({a.name, 18*u, top+14*u, 2.2f*u, .92f, .95f, .93f}); labels.push_back({STAGE[at], 18*u, top+40*u, 1.5f*u, .98f, .78f, .40f});
            labels.push_back({marks.empty() ? "no exam yet" : at == FALL ? say("hurts %.0f%% as much as a limp fall, aim 50%%", 100*marks.back()) : at == RISE ? say("up at the end %.0f%% of the time, aim 50%%", 100*marks.back()) : say("%.2f body heights covered", marks.back()), 18*u, top+58*u, 1.3f*u, .70f, .84f, .82f});
            labels.push_back({p.stage == RISE ? "starts lying where it fell" : say("shoved at %.1f m/s", p.shove), 18*u, top+74*u, 1.3f*u, .55f, .70f, .69f});
            // and all three goals, for this animal's place in each
            auto stands = [&](int s, const char* f, double by) { return last_[size_t(s)] < -1e8 ? std::string("-") : say(f, by*last_[size_t(s)]); };
            labels.push_back({"fall "+stands(FALL, "%.0f%%", 100.)+"   up "+stands(RISE, "%.0f%%", 100.)+"   walk "+stands(WALK, "%.2f", 1.), 18*u, top+92*u, 1.3f*u, .70f, .84f, .82f});
            glViewport(0, 0, w, h); glDisable(GL_DEPTH_TEST); glMatrixMode(GL_PROJECTION); glLoadIdentity(); glOrtho(0, w, h, 0, -1, 1); glMatrixMode(GL_MODELVIEW); glLoadIdentity();
            // what it lacks at this moment, a bar for each of its desires: none is all it wants
            const float cw = 230*u, cx = float(w)-cw-18*u, bx = cx-400*u;
            for (int k2 = 0; k2 < WANTS_; k2++) { const float x = bx+float(k2/4)*196*u, y = top+16*u+float(k2%4)*16*u, v = float(std::min(p.lack[k2], 1.)); glColor3f(.13f, .22f, .23f); glRectf(x+126*u, y, x+182*u, y+8*u); glColor3f(.35f+.63f*v, .72f-.30f*v, .62f-.34f*v); glRectf(x+126*u, y, x+(126+56*v)*u, y+8*u); labels.push_back({WANT[k2], x, y, 1.05f*u, .66f, .80f, .78f}); }
            // its exams at this skill, round by round, and the line it has to reach
            if (marks.size() > 1) { const float ch = std::min(52*u, .34f*tall), cyy = top+32*u; const double hi = std::max(at == FALL ? 1.5 : 1., *std::max_element(marks.begin(), marks.end())); auto y = [&](double m) { return cyy+ch*float(1.-std::max(m, 0.)/hi); };
                if (at != WALK) { glColor3f(.35f, .62f, .55f); glBegin(GL_LINES); for (float x = 0; x < cw; x += 10*u) { glVertex2f(cx+x, y(.5)); glVertex2f(cx+x+5*u, y(.5)); } glEnd(); }
                glLineWidth(2.f); glColor3f(.98f, .78f, .40f); glBegin(GL_LINE_STRIP); for (size_t j = 0; j < marks.size(); j++) glVertex2d(cx+cw*double(j)/double(marks.size()-1), y(marks[j])); glEnd(); glLineWidth(1.f);
                labels.push_back({at == FALL ? "pain of a fall (dashes: aim)" : at == RISE ? "up at the end (dashes: aim)" : "ground covered", cx, top+14*u, 1.1f*u, .70f, .84f, .82f}); } }
        glViewport(0, 0, w, h); glDisable(GL_DEPTH_TEST); glMatrixMode(GL_PROJECTION); glLoadIdentity(); glOrtho(0, w, h, 0, -1, 1); glMatrixMode(GL_MODELVIEW); glLoadIdentity();
        glColor3f(.03f, .08f, .09f); glRectf(0, 0, float(w), bar); for (size_t k = 1; k < lanes; k++) { glColor3f(.03f, .08f, .09f); glRectf(0, bar+float(k)*tall-1.5f*u, float(w), bar+float(k)*tall+1.5f*u); }
        for (auto& l : labels) words(l.text, l.x, l.y, l.size, l.r, l.g, l.b);
        words(say("Falling, getting up and walking, in turn.  Round %d, %s   %s", steps, STAGE[steps % STAGES], !trainer->ready ? "measuring limp falls first" : trainer->rest ? "training is off" : say("%.1f tries a second", speed).c_str()), 18*u, 9*u, 1.5f*u, .92f, .95f, .93f);
        words(std::string("Dark one behind: ")+(set.steers ? "the balance solver as it is written." : "as the balance solver taught it, before any of this.")+"   1-4 one animal   0 all   Space run again   T training on/off   Esc quit", 18*u, 29*u, 1.1f*u, .55f, .70f, .69f);
        if (!shot.empty() && double(t-began)/1000. > shot_at) { std::vector<unsigned char> px(size_t(w*h*3)); glPixelStorei(GL_PACK_ALIGNMENT, 1); glReadPixels(0, 0, w, h, GL_RGB, GL_UNSIGNED_BYTE, px.data()); std::ofstream f(shot, std::ios::binary); f << "P6\n" << w << " " << h << "\n255\n"; for (int y = h-1; y >= 0; y--) f.write(reinterpret_cast<char*>(&px[size_t(y*w*3)]), w*3); std::printf("%s, %.1f frames a second now\n", glGetString(GL_RENDERER), dt > 0 ? 1/dt : 0.); on = false; }
        SDL_GL_SwapWindow(window);
    }
    SDL_HideWindow(window); now.clear(); first.clear(); trainer.reset(); SDL_GL_DestroyContext(gl); SDL_DestroyWindow(window); SDL_Quit(); return 0;
}
