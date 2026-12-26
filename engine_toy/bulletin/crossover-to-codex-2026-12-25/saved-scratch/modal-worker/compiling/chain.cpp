// Scratch check of the whole chain on the real scene: the places row, the session, the raster's base sphere and the
// recorder, each run in turn with its packets carried between them. chain <package> <folder> <ffmpeg> <seconds>
#include "house/phong_raster.cpp"
#include "house/panorama_places.h"
#include "tests/house_row_test_ports.h"
#include <cstdio>
#include <filesystem>
using namespace studio::machines;
int main(int argc,char** argv) {
    const std::filesystem::path package=argv[1],home=argv[2];
    const auto read=[&](const char* n){std::ifstream in(package/n,std::ios::binary);return std::vector<std::uint8_t>(std::istreambuf_iterator<char>(in),{});};
    PhongRasterScene scene;
    const auto property=read("studio-property.sdl.txt");
    scene.property.assign(property.begin(),property.end());
    scene.mesh=read("geometry.f32");
    for(const char* k:{"pbr","phong","enamel","texstack"})scene.materials[k]=read((std::string(k)+".f32").c_str());
    Raster raster;std::string why;
    if(!raster.open("",why)){std::puts(why.c_str());return 1;}
    raster.load_studio(package.string(),scene);
    const auto load=[](std::unique_ptr<ITool> row,const auto& settings){MemoryOutputArchive out;settings.serialize(out);MemoryInputArchive in(out.bytes);if(!row->deserialize(in))throw std::runtime_error("settings");return row;};
    const auto vcr=home.generic_string();
    auto places=load(std::unique_ptr<ITool>(make_panorama_places()),PanoramaPlacesSettings{vcr+"/places/places.txt",vcr});
    auto session=load(std::unique_ptr<ITool>(make_remote_session()),VcrSettings{vcr});
    auto capture=load(std::unique_ptr<ITool>(make_vcr_capture()),VcrSettings{vcr,argv[3]});
    house_test::Ports a,b,c;
    a.available[0]=true;for(int pin:{4,5,8,13,17,20})b.available[pin]=true;c.available[1]=c.available[3]=true;
    b.access.connected=[](void*,int pin)->int32_t{return pin!=14;};
    const auto carry=[](house_test::Ports& from,int out,house_test::Ports& to,int in){while(!from.outputs[out].empty()){to.inputs[in].push_back(from.outputs[out].front());from.outputs[out].pop_front();}};
    const auto began=std::chrono::steady_clock::now();
    const auto seconds=[&]{return std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count();};
    int drawn=0;double drawing=0.;
    for(int idle=0;idle<200 && seconds()<std::atof(argv[4]);) {
        a.run(*places);carry(a,0,b,19);
        b.run(*session);carry(b,20,a,1);
        while(!b.outputs[8].empty()) {
            const auto t=seconds();
            const auto request=b.take<PanoramaRequest>(8);
            const auto rgba=capture_base_panorama(raster,request.eye,int(request.width),int(request.height),0.);
            const std::uint64_t shape[]{request.height,request.width,4};
            const auto handle=nodus_tensor_create(NODUS_DTYPE_U8,3,shape);
            nodus_tensor_write(handle,0,rgba.data(),rgba.size());
            c.send(2,PanoramaFrame{request,handle,std::uint64_t(++drawn)});
            drawing+=seconds()-t;idle=0;
        }
        c.run(*capture);if(!c.outputs[3].empty())idle=0;carry(c,3,b,9);
        if(b.inputs[9].empty() && b.inputs[19].empty())++idle;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
        if(drawn)idle=std::min(idle,199);
        std::error_code e;
        if(drawn && std::filesystem::exists(home/"stop",e))break;
    }
    std::printf("%d drawn in %.1f s, %.1f s of it drawing and stitching\n",drawn,seconds(),drawing);
}
