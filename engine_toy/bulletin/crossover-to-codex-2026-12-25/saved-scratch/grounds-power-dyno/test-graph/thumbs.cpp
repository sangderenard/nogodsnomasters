// Times the builder's item pictures, optimised, and writes a sheet of the first distinct ones.
#include "tools/house_build/item_pictures.h"
#include <chrono>
#include <cstdio>
#include <set>
namespace house_build { std::vector<std::istringstream> HouseBuild::lines_of(const std::string& key) const { std::vector<std::istringstream> v; for (auto [a, e] = lines.equal_range(key); a != e; ++a) v.emplace_back(a->second); return v; } }
int main(int, char** argv) {
    house_build::HouseBuild h; h.package = argv[1];
    std::ifstream in(h.package / "studio-property.sdl.txt");
    for (std::string l; std::getline(in, l);) { const auto sp = l.find(' '); if (sp != std::string::npos && (l.starts_with("inventory_") || l.starts_with("map_occupant"))) h.lines.emplace(l.substr(0, sp), l.substr(sp + 1)); }
    const auto t = std::chrono::steady_clock::now();
    const auto s = house_build::hotbar_settings(h);
    h.home = "@WORK@/items"; house_build::write_items(h);
    const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count();
    std::set<std::int32_t> used(s.picture.begin(), s.picture.end());
    std::printf("%zu items, %zu pictures (%.1f MB), %d without one, %.1f s\n", s.names.size(), s.rgba.size() / s.picture_bytes(), s.rgba.size() / 1048576., int(std::count(s.picture.begin(), s.picture.end(), -1)), sec);
    std::ofstream("@WORK@/thumbs.rgba", std::ios::binary).write((const char*)s.rgba.data(), s.rgba.size());
    std::ofstream idx("@WORK@/thumbs.txt"); for (std::size_t i = 0; i < s.names.size(); ++i) idx << i << '\t' << s.picture[i] << '\t' << s.names[i] << '\n';
}
