#include <array>
#include <cstdint>
#include <iostream>
#include <limits>
#include <vector>

namespace {
constexpr int MAX_CUT = 32;

int popcount(int x) {
    int n = 0;
    while (x) {
        n += x & 1;
        x >>= 1;
    }
    return n;
}

int edge_count(int left, int right) {
    int total = 0;
    for (int row = 0; row < 4; ++row) {
        const int below = (row + 1) % 4;
        const int bit = (left >> row) & 1;
        total += bit != ((left >> below) & 1);
        total += bit != ((right >> row) & 1);
        total += bit != ((right >> below) & 1);
    }
    return total;
}

std::size_t index(int mask, int marks, int cut, int target) {
    return (static_cast<std::size_t>(mask) * (target + 1) + marks) * (MAX_CUT + 1) + cut;
}

void add_checked(std::uint64_t& destination, std::uint64_t amount) {
    if (std::numeric_limits<std::uint64_t>::max() - destination < amount) {
        throw std::overflow_error("uint64 count overflow");
    }
    destination += amount;
}

std::array<std::uint64_t, MAX_CUT + 1> histogram(int circumference) {
    const int target = 2 * circumference;
    const std::size_t state_count = 16ULL * (target + 1) * (MAX_CUT + 1);
    std::vector<std::uint64_t> current(state_count), next(state_count);
    std::array<std::uint64_t, MAX_CUT + 1> result{};
    for (int first = 0; first < 16; ++first) {
        std::fill(current.begin(), current.end(), 0);
        current[index(first, popcount(first), 0, target)] = 1;
        for (int step = 1; step < circumference; ++step) {
            std::fill(next.begin(), next.end(), 0);
            for (int last = 0; last < 16; ++last) {
                for (int marks = 0; marks <= target; ++marks) {
                    for (int cut = 0; cut <= MAX_CUT; ++cut) {
                        const auto count = current[index(last, marks, cut, target)];
                        if (!count) continue;
                        for (int right = 0; right < 16; ++right) {
                            const int marks2 = marks + popcount(right);
                            const int cut2 = cut + edge_count(last, right);
                            if (marks2 > target || cut2 > MAX_CUT) continue;
                            add_checked(next[index(right, marks2, cut2, target)], count);
                        }
                    }
                }
            }
            current.swap(next);
        }
        for (int last = 0; last < 16; ++last) {
            for (int cut = 0; cut <= MAX_CUT; ++cut) {
                const auto count = current[index(last, target, cut, target)];
                if (!count) continue;
                const int closed = cut + edge_count(last, first);
                if (closed <= MAX_CUT && closed % 2 == 0) add_checked(result[closed], count);
            }
        }
    }
    return result;
}

struct Expected {
    int c;
    std::uint64_t b26, b28, b30, b32;
    std::int64_t d28;
};

constexpr Expected EXPECTED[] = {
    {46, 365056, 1631344, 7563872, 44882844, 99953610496},
    {48, 396288, 1793664, 8391552, 50729880, 108240814080},
    {50, 428800, 1965200, 9273600, 57061600, 114508640000},
    {52, 462592, 2146144, 10211552, 63897210, 117848194048},
    {54, 497664, 2336688, 11206944, 71255916, 117181769472},
    {56, 534016, 2537024, 12261312, 79156924, 111246012416},
    {58, 571648, 2747344, 13376192, 87619440, 98574350080},
    {60, 610560, 2967840, 14553120, 96662670, 77478681600},
    {62, 650752, 3198704, 15793632, 106305820, 46030331648},
    {64, 692224, 3440128, 17099264, 116568096, 2040266752},
    {66, 734976, 3692304, 18471552, 127468704, -56961425664LL},
};
}  // namespace

int main() {
    try {
        for (const auto& expected : EXPECTED) {
            const auto values = histogram(expected.c);
            const auto b26 = values[26];
            const auto b28 = values[28];
            const auto b30 = values[30];
            const auto b32 = values[32];
            const auto d28 = static_cast<std::int64_t>(
                static_cast<__int128>(b26) * b30 - static_cast<__int128>(b28) * b28);
            if (b26 != expected.b26 || b28 != expected.b28 || b30 != expected.b30 ||
                b32 != expected.b32 || d28 != expected.d28) {
                std::cerr << "FAIL_D28_ROW C=" << expected.c << "\n";
                return 1;
            }
            std::cout << "C=" << expected.c << " B26=" << b26 << " B28=" << b28
                      << " B30=" << b30 << " B32=" << b32 << " D28=" << d28 << "\n";
        }
        std::cout << "PASS_D28_INDEPENDENT_CPP_SWEEP 11 rows C=46..66\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL_D28_EXCEPTION " << error.what() << "\n";
        return 1;
    }
}

