// Exact low-deficit row transfer for the three supported half-filled square tori.
#include <algorithm>
#include <charconv>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <string_view>
#include <vector>

using Count = std::uint64_t;

static int bits(unsigned value) {
    int count = 0;
    while (value != 0) {
        value &= value - 1;
        ++count;
    }
    return count;
}

static bool parse_integer(std::string_view text, int &value) {
    const char *end = text.data() + text.size();
    const auto result = std::from_chars(text.data(), end, value);
    return result.ec == std::errc{} && result.ptr == end;
}

static bool add_count(Count &total, Count increment) {
    if (increment > std::numeric_limits<Count>::max() - total) {
        std::cerr << "count overflow\n";
        return false;
    }
    total += increment;
    return true;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        std::cerr << "usage: low_boundary_transfer L m output.json\n";
        return 2;
    }
    int L = 0;
    int m = 0;
    if (!parse_integer(argv[1], L) || !parse_integer(argv[2], m) ||
        (L != 6 && L != 8 && L != 10) || m != L / 2) {
        std::cerr << "supported (L, m) pairs are (6, 3), (8, 4), and (10, 5)\n";
        return 2;
    }
    const int masks = 1 << L;
    const int target = L * m;
    const int max_boundary = 12;
    const int stride_boundary = max_boundary + 1;
    const int stride_selected = target + 1;
    const std::size_t state_size = static_cast<std::size_t>(masks) * stride_selected * stride_boundary;
    std::vector<int> horizontal(masks, 0);
    std::vector<int> selected(masks, 0);
    std::vector<int> vertical(static_cast<std::size_t>(masks) * masks, 0);
    for (int mask = 0; mask < masks; ++mask) {
        selected[mask] = bits(static_cast<unsigned>(mask));
        const int rotated = ((mask << 1) | (mask >> (L - 1))) & (masks - 1);
        // The checkerboard has all edges disagreeing.  The deficit d is
        // therefore the number of same-spin edges, not the disagreement
        // count used by the ordinary transfer script.
        horizontal[mask] = L - bits(static_cast<unsigned>(mask ^ rotated));
        for (int other = 0; other < masks; ++other) {
            vertical[static_cast<std::size_t>(mask) * masks + other] = L - bits(static_cast<unsigned>(mask ^ other));
        }
    }
    std::vector<Count> totals(max_boundary + 1, 0);
    std::vector<Count> current(state_size), next(state_size);
    auto index = [stride_selected, stride_boundary](int previous, int chosen, int boundary) {
        return (static_cast<std::size_t>(previous) * stride_selected + chosen) * stride_boundary + boundary;
    };
    for (int first = 0; first < masks; ++first) {
        if (selected[first] > target || horizontal[first] > max_boundary) continue;
        std::fill(current.begin(), current.end(), 0);
        current[index(first, selected[first], horizontal[first])] = 1;
        for (int row = 1; row < L; ++row) {
            std::fill(next.begin(), next.end(), 0);
            for (int previous = 0; previous < masks; ++previous) {
                for (int chosen = 0; chosen <= target; ++chosen) {
                    const int remaining_rows = L - row - 1;
                    for (int boundary = 0; boundary <= max_boundary; ++boundary) {
                        const Count ways = current[index(previous, chosen, boundary)];
                        if (ways == 0) continue;
                        for (int next_mask = 0; next_mask < masks; ++next_mask) {
                            const int next_chosen = chosen + selected[next_mask];
                            if (next_chosen > target || next_chosen + remaining_rows * L < target) continue;
                            const int next_boundary = boundary + horizontal[next_mask] + vertical[static_cast<std::size_t>(previous) * masks + next_mask];
                            if (next_boundary > max_boundary) continue;
                            if (!add_count(next[index(next_mask, next_chosen, next_boundary)], ways)) return 4;
                        }
                    }
                }
            }
            current.swap(next);
        }
        for (int last = 0; last < masks; ++last) {
            const int seam = vertical[static_cast<std::size_t>(last) * masks + first];
            for (int boundary = 0; boundary <= max_boundary; ++boundary) {
                const Count ways = current[index(last, target, boundary)];
                if (ways == 0) continue;
                const int total_boundary = boundary + seam;
                if (total_boundary <= max_boundary && !add_count(totals[total_boundary], ways)) return 4;
            }
        }
    }
    std::ofstream file(argv[3], std::ios::binary | std::ios::trunc);
    if (!file) return 3;
    file << "{\n"
         << "  \"schema\": \"mathcase-ising-low-boundary-transfer-v1\",\n"
         << "  \"L\": " << L << ",\n"
         << "  \"m\": " << m << ",\n"
         << "  \"N\": " << L * L << ",\n"
         << "  \"max_boundary\": " << max_boundary << ",\n"
         << "  \"boundary_counts\": {\n";
    bool first_entry = true;
    for (int boundary = 0; boundary <= max_boundary; ++boundary) {
        if (!first_entry) file << ",\n";
        first_entry = false;
        file << "    \"" << boundary << "\": " << totals[boundary];
    }
    file << "\n  },\n  \"status\": \"PASS_EXACT_LOW_BOUNDARY_TRANSFER\"\n}\n";
    file.close();
    if (!file) {
        std::cerr << "could not write output\n";
        return 3;
    }
    std::cout << "PASS_EXACT_LOW_BOUNDARY_TRANSFER L=" << L << " m=" << m << "\n";
    return 0;
}
