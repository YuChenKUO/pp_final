// Explicit-distance CLI for the pinned, unmodified Echols direct-seed solver.
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "codebook.h"

int main(int argc, char** argv) {
    if (argc == 2 && !strcmp(argv[1], "--capabilities")) {
        puts("echols-seed explicit-distance-v1");
        return 0;
    }
    char* path = NULL;
    int distance = 0;
    unsigned int rng_seed = 1;
    for (int i = 1; i < argc; ++i) {
        if (i + 1 >= argc) return 2;
        char* option = argv[i];
        char* value = argv[++i];
        if (!strcmp(option, "--seed")) {
            path = value;
        } else {
            char* end;
            errno = 0;
            unsigned long number = strtoul(value, &end, 10);
            if (errno || !*value || *end || *value == '-') return 2;
            if (!strcmp(option, "--distance")) {
                if (number < 1 || number > INT_MAX) return 2;
                distance = (int)number;
            } else if (!strcmp(option, "--rng-seed")) {
                if (number > UINT_MAX) return 2;
                rng_seed = (unsigned int)number;
            } else
                return 2;
        }
    }
    if (!path || !distance) {
        fprintf(stderr, "Usage: %s --seed FILE --distance D [--rng-seed N]\n", argv[0]);
        return 2;
    }
    Codebook code = load_codebook_from_file(path);
    // The loader measures the seed's distance. Search at the requested threshold instead.
    code.d = distance;
    if (code.count < 1 || !verify(&code)) {
        fprintf(stderr, "Invalid seed for requested distance %d\n", distance);
        free(code.words);
        return 2;
    }
    srand(rng_seed);
    SBSTResult result = direct_seed_improve(&code);
    print_result(result);
    free(code.words);
    return result.success ? 0 : 1;
}
