#pragma once

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <future>
#include <iterator>
#include <map>
#include <optional>
#include <random>
#include <set>
#include <unordered_map>
#include <utility>
#include <vector>

// Call after requesting cancellation. A job can publish its promise after the cutoff even
// when the solver already finished in time, so use the completion timestamp from the worker.
template <class Result>
std::optional<Result> collectCoreAtCutoff(std::future<Result>& job,
                                          std::chrono::steady_clock::time_point cutoff) {
    if (!job.valid()) return std::nullopt;
    auto result = job.get();
    if (result.finishedAt > cutoff) return std::nullopt;
    return result;
}

// A snapshot may contain duplicates while its walk still has conflicts.
// Count each codeword at most once per elite walk.
template <class SnapshotAt>
std::vector<std::pair<int, uint64_t>> consensusWords(int eliteCount, int wordCount, double theta,
                                                     SnapshotAt snapshotAt) {
    struct Support {
        int walks = 0;
        int lastWalk = -1;
    };
    std::unordered_map<uint64_t, Support> support;
    for (int elite = 0; elite < eliteCount; ++elite) {
        const uint64_t* words = snapshotAt(elite);
        for (int i = 0; i < wordCount; ++i) {
            auto& vote = support[words[i]];
            if (vote.lastWalk != elite) {
                vote.lastWalk = elite;
                ++vote.walks;
            }
        }
    }

    std::vector<std::pair<int, uint64_t>> candidates;
    for (const auto& [word, vote] : support)
        if (vote.walks >= theta * eliteCount) candidates.emplace_back(vote.walks, word);
    std::sort(candidates.rbegin(), candidates.rend());
    return candidates;
}

inline std::vector<uint64_t> compatibleBackbone(const std::vector<std::pair<int, uint64_t>>& candidates,
                                                int distance) {
    std::vector<uint64_t> backbone;
    for (const auto& candidate : candidates) {
        uint64_t word = candidate.second;
        bool compatible = std::all_of(backbone.begin(), backbone.end(), [&](uint64_t other) {
            return __builtin_popcountll(word ^ other) >= distance;
        });
        if (compatible) backbone.push_back(word);
    }
    return backbone;
}

class BackboneHistory {
    std::set<std::vector<uint64_t>> impossible;

   public:
    void rememberImpossible(std::vector<uint64_t> backbone) {
        std::sort(backbone.begin(), backbone.end());
        impossible.insert(std::move(backbone));
    }

    template <class Candidates, class Stop>
    bool prepare(std::vector<uint64_t>& backbone, int distance, Candidates candidates, Stop stop) const {
        auto key = backbone;
        std::sort(key.begin(), key.end());
        const auto hash = [](const std::vector<uint64_t>& words) {
            uint64_t value = 14695981039346656037ull;
            for (uint64_t word : words) value = (value ^ word) * 1099511628211ull;
            return static_cast<unsigned long long>(value);
        };
        if (!impossible.count(key)) {
            printf("  dcore backbone: %016llx (%zu words)\n", hash(key), key.size());
            return true;
        }

        // Group contested words by the backbone words preventing their insertion. Score
        // each release by a greedy compatible subset of the words it would enable.
        constexpr size_t maxBlockers = 3;
        constexpr size_t maxCandidates = 4096;
        std::map<std::vector<uint64_t>, std::vector<uint64_t>> enabled;
        size_t examined = 0;
        for (const auto& candidate : candidates()) {
            if (stop() || examined == maxCandidates) break;
            uint64_t word = candidate.second;
            if (std::binary_search(key.begin(), key.end(), word)) continue;
            ++examined;
            std::vector<uint64_t> blockers;
            for (uint64_t fixed : key) {
                if (__builtin_popcountll(word ^ fixed) < distance) blockers.push_back(fixed);
                if (blockers.size() > maxBlockers) break;
            }
            if (blockers.empty() || blockers.size() > maxBlockers) continue;
            auto& compatible = enabled[blockers];
            if (std::all_of(compatible.begin(), compatible.end(),
                            [&](uint64_t other) { return __builtin_popcountll(word ^ other) >= distance; }))
                compatible.push_back(word);
        }

        int bestGain = -static_cast<int>(maxBlockers) - 1;
        size_t bestRelease = 0, bestEnabled = 0;
        std::vector<uint64_t> best;
        for (const auto& [blockers, compatible] : enabled) {
            if (stop()) break;
            int gain = static_cast<int>(compatible.size()) - static_cast<int>(blockers.size());
            if (gain < bestGain || (gain == bestGain && blockers.size() >= bestRelease)) continue;
            std::vector<uint64_t> retained;
            retained.reserve(key.size() - blockers.size());
            std::set_difference(key.begin(), key.end(), blockers.begin(), blockers.end(),
                                std::back_inserter(retained));
            if (impossible.count(retained)) continue;
            bestGain = gain;
            bestRelease = blockers.size();
            bestEnabled = compatible.size();
            best = std::move(retained);
        }
        if (!bestRelease) {
            printf("  dcore backbone: %016llx (%zu words), skipped proven impossible\n", hash(key),
                   key.size());
            return false;
        }
        printf("  dcore backbone: %016llx -> %016llx, released %zu to allow %zu compatible candidates\n",
               hash(key), hash(best), bestRelease, bestEnabled);
        backbone = std::move(best);
        return true;
    }
};

inline std::vector<uint64_t> legalSubcode(std::vector<uint64_t> words, int distance) {
    std::vector<int> conflicts(words.size());
    for (size_t i = 0; i < words.size(); ++i)
        for (size_t j = i + 1; j < words.size(); ++j)
            if (__builtin_popcountll(words[i] ^ words[j]) < distance) {
                ++conflicts[i];
                ++conflicts[j];
            }
    while (!words.empty()) {
        size_t remove = std::max_element(conflicts.begin(), conflicts.end()) - conflicts.begin();
        if (!conflicts[remove]) break;
        for (size_t j = 0; j < words.size(); ++j)
            if (j != remove && __builtin_popcountll(words[remove] ^ words[j]) < distance) --conflicts[j];
        words[remove] = words.back();
        conflicts[remove] = conflicts.back();
        words.pop_back();
        conflicts.pop_back();
    }
    return words;
}

inline std::vector<uint64_t> releaseNearestWords(const std::vector<uint64_t>& backbone, uint64_t reference,
                                                 int releaseCount, std::mt19937_64& rng) {
    if (releaseCount >= static_cast<int>(backbone.size())) return {};
    std::vector<std::pair<int, int>> byDistance;
    byDistance.reserve(backbone.size());
    for (int i = 0; i < static_cast<int>(backbone.size()); ++i) {
        int distance = __builtin_popcountll(backbone[i] ^ reference);
        byDistance.emplace_back(distance * 1024 + static_cast<int>(rng() % 1024), i);
    }
    std::nth_element(byDistance.begin(), byDistance.begin() + releaseCount, byDistance.end());

    std::vector<bool> removed(backbone.size());
    for (int i = 0; i < releaseCount; ++i) removed[byDistance[i].second] = true;
    std::vector<uint64_t> retained;
    retained.reserve(backbone.size() - releaseCount);
    for (size_t i = 0; i < backbone.size(); ++i)
        if (!removed[i]) retained.push_back(backbone[i]);
    return retained;
}
