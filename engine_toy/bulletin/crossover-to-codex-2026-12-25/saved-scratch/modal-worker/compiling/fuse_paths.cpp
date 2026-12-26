// Scratch: the walking job's four rows laid as tables, apart or fused, on a saved map.
//   fuse_paths <repo> <pather settings> <list> <pictures folder> apart|fused
#include "nodus_headless_abi.h"
#include "port_empty.h"
#include "house/path_work.h"
#include <chrono>
#include <cstdio>
#include <fstream>
#include <filesystem>
using namespace studio::navigation;using Clock=std::chrono::steady_clock;
int main(int,char** a) {
    const std::string repo=a[1];Card card;{std::ifstream f(a[2],std::ios::binary);const std::vector<std::uint8_t> b((std::istreambuf_iterator<char>(f)),{});MemoryInputArchive in(b);if(!card.deserialize(in))return 1;}
    auto* g=nodus_headless_create();const int type=nodus_headless_abstract_tensor_type_id();
    const auto bytes=[](const auto& s){MemoryOutputArchive o;if(!s.serialize(o))std::abort();return o.bytes;};
    struct T{const char* name;std::vector<std::uint8_t> set;int m;} t[4]={{"path_orders",bytes(paths::PathOrdersSettings{a[3],a[4],card})},{"path_flood",bytes(paths::PathFloodSettings{12})},{"path_sum",bytes(paths::PathSumSettings{})},{"path_picture",bytes(paths::PathPictureSettings{a[4]})}};
    for(auto& r:t) {
        char id[1024]{};const auto b=Clock::now();
        if(!nodus_headless_build_plugin_source((repo+"/module_library/source/tools/"+r.name+".cpp").c_str(),repo.c_str(),(repo+"/module_library").c_str(),id,sizeof(id))){std::printf("%s does not build\n",r.name);return 1;}
        GP_CanvasModuleDesc d{};d.w=200;d.h=100;std::snprintf(d.label,sizeof(d.label),"%s",r.name);
        r.m=nodus_headless_add_module(g,&d);const GP_CanvasModuleRowDesc row{1,0,0,1,id};
        if(!nodus_headless_set_module_rows(g,r.m,&row,1)||!nodus_headless_set_row_state(g,r.m,0,r.set.data(),r.set.size())||!nodus_headless_set_module_stack_contract(g,r.m,1)||!nodus_headless_set_module_empty_input(g,r.m,1))
{std::printf("%s cannot be laid\n",r.name);return 1;}
        std::printf("built %s in %.1f s\n",id,std::chrono::duration<double>(Clock::now()-b).count());std::fflush(stdout);
    }
    const int P=GP_CANVAS_ROW_PORT_CONTACT_BASE;
    const auto lay=[&](int x,int xp,int y,int yp,int size,int slots,int ty){const GP_CanvasEdgeDesc e{t[x].m,P+xp,t[y].m,P+yp};const NodusHeadlessFifoConfig f{size,slots,0,ty,0,0,0};const int i=nodus_headless_add_edge(g,&e,0);
        if(i<0||!nodus_headless_configure_edge_fifo(g,i,&f)||!nodus_headless_set_port_empty(g,t[y].m,P+yp,nodus::kPortEmptySkip)){std::puts("cable");std::exit(1);}};
    lay(0,2,1,0,8,4,type);lay(0,3,2,1,sizeof(paths::Written),2,0);lay(1,1,2,0,8,16,type);lay(2,2,3,0,8,8,type);
    // As the house lays it: the job and the listed places come from outside.
    const int ji=nodus_headless_declare_canvas_port(g,"path_job",GP_CANVAS_PORT_IN,0),pi=nodus_headless_declare_canvas_port(g,"path_places",GP_CANVAS_PORT_IN,0),root=nodus_headless_canvas_root_module(g);
    for(int k=0;k<2;++k){const GP_CanvasEdgeDesc e{root,k?pi:ji,t[0].m,P+k};const NodusHeadlessFifoConfig f{k?8:int(sizeof(paths::Job)),4,0,k?type:0,0,0,0};const int i=nodus_headless_add_edge(g,&e,0);
        if(i<0||!nodus_headless_configure_edge_fifo(g,i,&f)||!nodus_headless_set_port_empty(g,t[0].m,P+k,nodus::kPortEmptySkip)){std::puts("port");return 1;}}
    if(std::string(a[5])=="fused") {
        const int m[4]={t[0].m,t[1].m,t[2].m,t[3].m};char why[800]{};const auto b=Clock::now();
        const int f=nodus_headless_fuse_tables(g,m,4,repo.c_str(),nullptr,why,sizeof(why));
        std::printf("fused as table %d in %.1f s %s\n",f,std::chrono::duration<double>(Clock::now()-b).count(),why);if(f<0)return 1;
    }
    const auto b=Clock::now();double longest=0.;int steps=0,files=0;
    const auto count=[&]{std::error_code e;int n=0;for(auto& f:std::filesystem::directory_iterator(a[4],e)){(void)f;++n;}return n;};
    double quiet=0.;
    while(std::chrono::duration<double>(Clock::now()-b).count()<80.) {
        const auto s=Clock::now();nodus_headless_step(g,1./60.);longest=std::max(longest,std::chrono::duration<double,std::milli>(Clock::now()-s).count());
        if(++steps%60==0){const int n=count();if(n&&n==files&&++quiet>1)break;files=n;}
        std::this_thread::sleep_until(s+std::chrono::milliseconds(16));
    }
    std::printf("%s: %d pictures after %.1f s, %d ticks, longest %.1f ms\n",a[5],files,std::chrono::duration<double>(Clock::now()-b).count(),steps,longest);
    nodus_headless_destroy(g);
}
