// Exact low-boundary row transfer for a wrapped rows x cols torus.
// This is a separate compiled control for the rectangular extension.
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

using Count = std::uint64_t;

static int bits(unsigned value) {
    return __builtin_popcount(value);
}

int main(int argc, char **argv) {
    if (argc != 4) {
        std::cerr << "usage: low_boundary_transfer_rect rows cols output.json\n";
        return 2;
    }
    const int rows = std::stoi(argv[1]);
    const int cols = std::stoi(argv[2]);
    const std::string output = argv[3];
    if (rows < 3 || cols < 3 || rows * cols % 2 != 0 || cols > 15) return 2;

    const int masks = 1 << cols;
    const int total_sites = rows * cols;
    const int target = total_sites / 2;
    const int max_boundary = 12;
    const int stride_boundary = max_boundary + 1;
    const int stride_selected = target + 1;
    const std::size_t state_size = static_cast<std::size_t>(masks) * stride_selected * stride_boundary;
    std::vector<int> horizontal(masks, 0);
    std::vector<int> selected(masks, 0);
    std::vector<int> vertical(static_cast<std::size_t>(masks) * masks, 0);

    for (int mask = 0; mask < masks; ++mask) {
        selected[mask] = bits(static_cast<unsigned>(mask));
        const int rotated = ((mask << 1) | (mask >> (cols - 1))) & (masks - 1);
        horizontal[mask] = cols - bits(static_cast<unsigned>(mask ^ rotated));
        for (int other = 0; other < masks; ++other) {
            vertical[static_cast<std::size_t>(mask) * masks + other] =
                cols - bits(static_cast<unsigned>(mask ^ other));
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
        for (int row = 1; row < rows; ++row) {
            std::fill(next.begin(), next.end(), 0);
            const int remaining_rows = rows - row - 1;
            for (int previous = 0; previous < masks; ++previous) {
                for (int chosen = 0; chosen <= target; ++chosen) {
                    for (int boundary = 0; boundary <= max_boundary; ++boundary) {
                        const Count ways = current[index(previous, chosen, boundary)];
                        if (ways == 0) continue;
                        for (int next_mask = 0; next_mask < masks; ++next_mask) {
                            const int next_chosen = chosen + selected[next_mask];
                            if (next_chosen > target || next_chosen + remaining_rows * cols < target) continue;
                            const int next_boundary = boundary + horizontal[next_mask] +
                                vertical[static_cast<std::size_t>(previous) * masks + next_mask];
                            if (next_boundary > max_boundary) continue;
                            next[index(next_mask, next_chosen, next_boundary)] += ways;
                        }
                    }
                }
            }
            current.swap(next);
        }
        for (int last = 0; last < masks; ++last) {
            for (int boundary = 0; boundary <= max_boundary; ++boundary) {
                const Count ways = current[index(last, target, boundary)];
                if (ways == 0) continue;
                const int total_boundary = boundary + vertical[static_cast<std::size_t>(last) * masks + first];
                if (total_boundary <= max_boundary) totals[total_boundary] += ways;
            }
        }
    }

    std::ofstream file(output, std::ios::binary | std::ios::trunc);
    if (!file) return 3;
    file << "{\n"
         << "  \"schema\": \"mathcase-ising-rect-low-boundary-transfer-v1\",\n"
         << "  \"rows\": " << rows << ",\n"
         << "  \"cols\": " << cols << ",\n"
         << "  \"N\": " << total_sites << ",\n"
         << "  \"target_ones\": " << target << ",\n"
         << "  \"max_boundary\": " << max_boundary << ",\n"
         << "  \"boundary_counts\": {\n";
    for (int boundary = 0; boundary <= max_boundary; ++boundary) {
        if (boundary != 0) file << ",\n";
        file << "    \"" << boundary << "\": " << totals[boundary];
    }
    file << "\n  },\n  \"status\": \"PASS_EXACT_RECT_LOW_BOUNDARY_TRANSFER\"\n}\n";
    std::cout << "PASS_EXACT_RECT_LOW_BOUNDARY_TRANSFER rows=" << rows << " cols=" << cols << "\n";
    return file.good() ? 0 : 3;
}
