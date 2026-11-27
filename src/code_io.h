// Shared host-side seed parser for the CUDA and CPU search programs.
#pragma once
#include <cctype>
#include <cstdint>
#include <fstream>
#include <map>
#include <regex>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

inline std::vector<uint64_t> readCodeFile(const char* path, int n, int d, int weight) {
    if (n < 1 || n > 64 || d < 1 || weight < 0 || weight > n)
        throw std::runtime_error("invalid code parameters");
    std::ifstream file(path);
    if (!file) throw std::runtime_error("cannot open seed");
    std::vector<uint64_t> words;
    bool hex = false, positions = false, packed = false, header = false;
    size_t expected = 0;
    std::string stream, line;
    auto number = [](const std::string& text, int base) {
        if (text.empty()) throw std::runtime_error("missing number");
        for (unsigned char c : text)
            if (!(base == 16 ? std::isxdigit(c) : std::isdigit(c)))
                throw std::runtime_error("invalid numeric token");
        size_t used;
        auto value = std::stoull(text, &used, base);
        if (used != text.size()) throw std::runtime_error("invalid number");
        return value;
    };
    while (std::getline(file, line)) {
        auto first = line.find_first_not_of(" \t\r\n");
        if (first == std::string::npos) continue;
        line = line.substr(first, line.find_last_not_of(" \t\r\n") - first + 1);
        if (line[0] == '#') {
            if (line.find("n=") == std::string::npos) continue;
            if (header || hex || !words.empty()) throw std::runtime_error("misplaced code header");
            std::map<std::string, uint64_t> fields;
            std::regex pattern("(n|d|w|M)=([0-9]+)");
            for (std::sregex_iterator i(line.begin(), line.end(), pattern), end; i != end; ++i)
                if (!fields.emplace((*i)[1], number((*i)[2], 10)).second)
                    throw std::runtime_error("duplicate header field");
            if (fields.size() != 4 || fields.at("n") != (unsigned)n || fields.at("w") != (unsigned)weight ||
                fields.at("d") < 1 || fields.at("M") < 1)
                throw std::runtime_error("header parameters do not match requested length/weight");
            // Header d is a guarantee, not a requirement that it equal the requested threshold.
            expected = fields.at("M");
            header = positions = true;
            continue;
        }
        if (line == "$BASE=16") {
            if (hex || positions || !words.empty()) throw std::runtime_error("misplaced base directive");
            hex = true;
            continue;
        }
        if (line.rfind("$N=", 0) == 0) {
            if (!hex || packed || !words.empty() || number(line.substr(3), 10) != (unsigned)n)
                throw std::runtime_error("invalid packed length directive");
            packed = true;
            continue;
        }
        uint64_t word = 0;
        if (packed) {
            for (unsigned char c : line) {
                if (std::isspace(c)) continue;
                if (!std::isxdigit(c)) throw std::runtime_error("invalid packed hex data");
                stream += (char)c;
            }
            continue;
        } else if (hex) {
            word = number(line, 16);
        } else if (positions) {
            std::istringstream tokens(line);
            std::string token;
            while (tokens >> token) {
                auto bit = number(token, 10);
                if (bit >= (unsigned)n) throw std::runtime_error("coordinate outside code length");
                uint64_t mask = uint64_t{1} << bit;
                if (word & mask) throw std::runtime_error("duplicate coordinate");
                word |= mask;
            }
        } else {
            if (line.size() != (unsigned)n) throw std::runtime_error("wrong binary line length");
            for (int bit = 0; bit < n; ++bit) {
                if (line[bit] != '0' && line[bit] != '1')
                    throw std::runtime_error("invalid binary character");
                if (line[bit] == '1') word |= uint64_t{1} << bit;
            }
        }
        words.push_back(word);
    }
    if (file.bad()) throw std::runtime_error("seed read failed");
    if (packed) {
        size_t width = (n + 3) / 4;
        if (stream.size() % width) throw std::runtime_error("incomplete packed hex word");
        for (size_t i = 0; i < stream.size(); i += width)
            words.push_back(number(stream.substr(i, width), 16));
    }
    if (words.empty() || (header && words.size() != expected))
        throw std::runtime_error("empty seed or header count mismatch");
    for (size_t i = 0; i < words.size(); ++i) {
        if (__builtin_popcountll(words[i]) != weight || (n < 64 && words[i] >> n))
            throw std::runtime_error("wrong word weight or length");
        for (size_t j = 0; j < i; ++j)
            if (__builtin_popcountll(words[i] ^ words[j]) < d)
                throw std::runtime_error("pair distance below requested threshold");
    }
    return words;
}
