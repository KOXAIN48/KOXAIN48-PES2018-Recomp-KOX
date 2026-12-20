#include "xex_patcher.h"
#include <fstream>
#include <iterator>
#include <iostream>
#include <vector>
int main(int argc, char** argv) {
    if (argc != 4) { std::cerr << "usage: kox_xexp BASE_XEX PATCH_XEXP OUTPUT_XEX\n"; return 2; }
    auto read = [](const char* path, std::vector<uint8_t>& out) {
        std::ifstream in(path, std::ios::binary);
        if (!in) return false;
        out.assign(std::istreambuf_iterator<char>(in), {});
        return !out.empty();
    };
    std::vector<uint8_t> base, patch, output;
    if (!read(argv[1], base) || !read(argv[2], patch)) {
        std::cerr << "cannot read base XEX or XEXP\n"; return 3;
    }
    const auto result = XexPatcher::apply(base.data(), base.size(), patch.data(), patch.size(), output, false);
    if (result != XexPatcher::Result::Success) {
        std::cerr << "XexPatcher failed with result " << static_cast<int>(result) << "\n"; return 4;
    }
    std::ofstream out(argv[3], std::ios::binary | std::ios::trunc);
    out.write(reinterpret_cast<const char*>(output.data()), static_cast<std::streamsize>(output.size()));
    if (!out) { std::cerr << "cannot write patched XEX\n"; return 5; }
    std::cout << "XexPatcher completed successfully\n";
    return 0;
}
