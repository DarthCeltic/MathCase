#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>

namespace {
constexpr int height = 7;
constexpr int masks = 1 << height;
constexpr int full = masks - 1;
constexpr int cap = 36;
constexpr int bins = cap + 1;
using Count = std::uint64_t;
using Deadline = std::chrono::steady_clock::time_point;

int vertices(int mask) {
    int count = 0;
    for (int row = 0; row < height; ++row) count += (mask >> row) & 1;
    return count;
}

int rotate_rows(int mask, int shift) {
    return ((mask << shift) | (mask >> (height - shift))) & full;
}

int column_cut(int left, int right) {
    const auto marked = [](int mask, int row) { return (mask >> row) & 1; };
    int count = 0;
    for (int row = 0; row < height; ++row) {
        const int below = (row + 1) % height;
        const int v = marked(left, row);
        count += (v != marked(left, below));
        count += (v != marked(right, row));
        count += (v != marked(right, below));
    }
    return count;
}

void add_exact(Count& destination, Count value) {
    if (value > std::numeric_limits<Count>::max() - destination)
        throw std::overflow_error("transfer counter overflow");
    destination += value;
}

struct Step {
    int to;
    int cut;
    int up;
};

using Costs = std::array<std::array<int, masks>, masks>;

std::array<Count, 3> count_board(int width, Deadline deadline) {
    const int target = height * width / 2;
    const int states = masks * (target + 1) * bins;
    std::array<std::vector<Step>, masks> outgoing;
    Costs cost{};
    for (int left = 0; left < masks; ++left) {
        for (int right = 0; right < masks; ++right) {
            cost[left][right] = column_cut(left, right);
            outgoing[left].push_back({right, cost[left][right], vertices(right)});
        }
        std::sort(outgoing[left].begin(), outgoing[left].end(),
                  [](const Step& a, const Step& b) { return a.cut < b.cut; });
    }
    auto lower = cost;
    for (int mask = 0; mask < masks; ++mask) lower[mask][mask] = 0;
    for (int via = 0; via < masks; ++via)
        for (int from = 0; from < masks; ++from)
            for (int to = 0; to < masks; ++to)
                lower[from][to] = std::min(lower[from][to], lower[from][via] + lower[via][to]);

    const auto encode = [target](int last, int up, int cut) {
        return (last * (target + 1) + up) * bins + cut;
    };
    std::vector<Count> current(states), next(states);
    std::vector<int> live, next_live;
    std::array<Count, 3> result{};
    std::array<bool, masks> used{};
    for (int first = 0; first < masks; ++first) {
        if (used[first]) continue;
        int orbit_size = 0;
        for (int shift = 0; shift < height; ++shift) {
            const int rotated = rotate_rows(first, shift);
            for (int member : {rotated, rotated ^ full}) {
                if (!used[member]) {
                    used[member] = true;
                    ++orbit_size;
                }
            }
        }
        const int initial = encode(first, vertices(first), 0);
        current[initial] = 1;
        live.push_back(initial);
        for (int placed = 1; placed < width; ++placed) {
            if (std::chrono::steady_clock::now() >= deadline)
                throw std::runtime_error("wall budget exhausted");
            const int remaining = width - placed - 1;
            for (int key : live) {
                const Count ways = current[key];
                current[key] = 0;
                const int cut = key % bins;
                const int up = key / bins % (target + 1);
                const int last = key / bins / (target + 1);
                for (const Step& step : outgoing[last]) {
                    const int next_cut = cut + step.cut;
                    if (next_cut > cap) break;
                    if (next_cut + lower[step.to][first] > cap) continue;
                    const int next_up = up + step.up;
                    if (next_up > target || next_up + height * remaining < target) continue;
                    const int next_key = encode(step.to, next_up, next_cut);
                    if (next[next_key] == 0) next_live.push_back(next_key);
                    add_exact(next[next_key], ways);
                }
            }
            current.swap(next);
            live.swap(next_live);
            next_live.clear();
        }
        std::array<Count, 3> per_first{};
        for (int key : live) {
            const int up = key / bins % (target + 1);
            const int last = key / bins / (target + 1);
            const int total_cut = key % bins + cost[last][first];
            if (up == target && (total_cut == 32 || total_cut == 34 || total_cut == 36))
                add_exact(per_first[(total_cut - 32) / 2], current[key]);
            current[key] = 0;
        }
        live.clear();
        for (std::size_t bin = 0; bin < result.size(); ++bin)
            for (int member = 0; member < orbit_size; ++member)
                add_exact(result[bin], per_first[bin]);
    }
    return result;
}
}  // namespace

int main() {
    try {
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(100);
        for (int width = 16; width <= 62; width += 2) {
            const auto counts = count_board(width, deadline);
            std::cout << "{\"h\":7,\"C\":" << width
                      << ",\"B32\":" << counts[0] << ",\"B34\":" << counts[1]
                      << ",\"B36\":" << counts[2] << "}" << std::endl;
        }
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
