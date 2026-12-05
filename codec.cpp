#define ENC_ONLY_H
#define ENC_ONLY __attribute__((noinline))
#define DIR_INLINE inline __attribute__((always_inline))
#include <cstdint>
#include <utility>
#include "neif2/src/readalike_prepr/censblock_seite.h"

// The standalone adapter has no paged PPMd pool to resize.
namespace ppmd_page { void dyn_tick() {} }

int main(int argc, char** argv) {
    if (argc != 4) return 2;
#ifndef DECODER_ONLY
    if (!strcmp(argv[1], "e")) return census_block::Zerlege(argv[2], argv[3]) ? 0 : 3;
#endif
    if (!strcmp(argv[1], "d")) return census_block::Setze(argv[2], argv[3]) ? 0 : 4;
    return 2;
}
