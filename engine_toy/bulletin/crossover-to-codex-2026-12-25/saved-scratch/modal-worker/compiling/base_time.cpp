// Scratch timing only: six base-shader faces a place, stitched, scene kept loaded.
#include "house/phong_raster.cpp"
#include <cstdio>
#include <filesystem>
using namespace studio::machines;
int main(int argc,char** argv) {
    const std::filesystem::path package=argv[1];
    const auto read=[&](const char* n){std::ifstream in(package/n,std::ios::binary);return std::vector<std::uint8_t>(std::istreambuf_iterator<char>(in),{});};
    PhongRasterScene scene;
    const auto property=read("studio-property.sdl.txt");
    scene.property.assign(property.begin(),property.end());
    scene.mesh=read("geometry.f32");
    for(const char* k:{"pbr","phong","enamel","texstack"})scene.materials[k]=read((std::string(k)+".f32").c_str());
    Raster raster;std::string why;
    if(!raster.open("",why)){std::puts(why.c_str());return 1;}
    using Clock=std::chrono::steady_clock;
    const auto ms=[](auto a){return std::chrono::duration<double,std::milli>(Clock::now()-a).count();};
    auto t=Clock::now();
    raster.load_studio(package.string(),scene);
    std::printf("load %.0f ms\n",ms(t));
    const V3 places[]{{15.71,4.644,-3.78},{15.88,4.65,-1.32},{16.52,4.65,-2.73},{17.12,4.65,-2.08},{15.12,4.65,-23.02},{31.18,-2.75,-4.62}};
    for(const int w:{512,512,1024,2048,4096}) {
        const int side=w/4,h=w/2;
        std::vector<double> draws,whole;
        for(int round=0;round<4;++round)for(std::size_t p=0;p<std::size(places);++p) {
            const auto began=Clock::now();
            auto& target=raster.prepare(raster.still_target(),side,side,GL_RGBA32F);
            std::array<std::vector<float>,6> faces;
            for(std::size_t f=0;f<6;++f) {
                DrawRequest r;
                r.target=&target;r.width=r.height=side;r.eye=places[p];
                r.direction=panorama::faces[f].forward;r.up=panorama::faces[f].up;
                r.fov=panorama::field_of_view;r.shader=int(phong_shader_base);r.blur=false;r.fallback_samples=4;
                raster.studio()->draw(r);
                faces[f]=raster.read(target);
            }
            draws.push_back(ms(began));
            const auto sphere=panorama::stitch(faces,side,w,h);
            std::vector<std::uint8_t> out(sphere.size());
            for(int y=0;y<h;++y)for(int x=0;x<w*4;++x)
                out[std::size_t(y)*w*4+x]=x%4==3?255:std::uint8_t(std::clamp(sphere[std::size_t(h-1-y)*w*4+x],0.f,1.f)*255.f+.5f);
            whole.push_back(ms(began));
            if(round==3 && w>=1024 && w<=2048 && (p==0||p==4)) {
                const auto bmp=bmp_of8(out,w,h);
                std::ofstream(("base-"+std::to_string(w)+"-"+std::to_string(p)+".bmp").c_str(),std::ios::binary).write(reinterpret_cast<const char*>(bmp.data()),std::streamsize(bmp.size()));
            }
        }
        const auto mid=[](std::vector<double> v){std::sort(v.begin(),v.end());return v[v.size()/2];};
        std::printf("%d x %d: six faces %.1f ms, with stitching %.1f ms (middle of %zu, worst %.0f)\n",w,h,mid(draws),mid(whole),whole.size(),*std::max_element(whole.begin(),whole.end()));
        std::fflush(stdout);
    }
}
