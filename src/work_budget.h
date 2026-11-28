#pragma once

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <limits>

// Accept integer counts written in decimal or scientific notation (e.g. 1e7).
inline long long parseWorkCount(const char* text) {
    char* end = nullptr;
    long double value = std::strtold(text, &end);
    if (end == text || *end || !std::isfinite(value) || value < 0 ||
        value >= std::ldexp(1.0L, std::numeric_limits<long long>::digits) || std::trunc(value) != value)
        return -1;
    return static_cast<long long>(value);
}

struct WorkBudget {
    bool deterministic = false;
    long long coreEvery = 0;  // moves per walk between D-core rounds
    long long poolMoves = 5000;
    long long misIterations = 100;

    int batchSize(long long moves, long long total, int batch) const {
        long long remaining = total - moves;
        if (coreEvery > 0) remaining = std::min(remaining, coreEvery - moves % coreEvery);
        return static_cast<int>(std::min<long long>(batch, remaining));
    }

    bool coreDue(long long moves) const { return coreEvery > 0 && moves % coreEvery == 0; }
};
