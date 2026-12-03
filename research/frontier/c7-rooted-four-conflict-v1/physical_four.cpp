#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <stdexcept>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace {
constexpr int old_count = 367;
constexpr int space = 16807;
constexpr int union_size = 7;
constexpr int target = 8;
using Clock = std::chrono::steady_clock;
using Key = std::uint64_t;
using Point = std::array<int, 5>;

struct Removal {
    std::array<int, union_size> index{};
    int size = 0;

    Key key() const {
        Key result = 0;
        for (int i = 0; i < size; ++i)
            result |= static_cast<Key>(index[i] + 1) << (9 * i);
        return result;
    }
};

struct Outsider {
    int word;
    int degree;
};

struct Group {
    Removal removal;
    std::vector<Outsider> words;
};

struct Counters {
    std::uint64_t unions = 0;
    std::uint64_t anchored = 0;
    std::uint64_t full_pools = 0;
};

Point decode(int word) {
    Point point{};
    for (int& value : point) {
        value = word % 7;
        word /= 7;
    }
    return point;
}

bool conflict(const Point& a, const Point& b) {
    for (std::size_t i = 0; i < a.size(); ++i) {
        const int diff = (a[i] - b[i] + 7) % 7;
        if (diff != 0 && diff != 1 && diff != 6) return false;
    }
    return true;
}

std::vector<int> read_base(const char* file) {
    std::FILE* stream = std::fopen(file, "rb");
    if (!stream) throw std::runtime_error("could not open base word file");
    std::vector<int> base;
    int number;
    int status;
    while ((status = std::fscanf(stream, "%d", &number)) == 1) base.push_back(number);
    std::fclose(stream);
    if (status != EOF || base.size() != old_count)
        throw std::runtime_error("base file has wrong count: " + std::to_string(base.size()));
    if (base.front() < 0 || base.back() >= space
        || std::adjacent_find(base.begin(), base.end(),
            [](int a, int b) { return a >= b; }) != base.end())
        throw std::runtime_error("base file has out-of-range or unordered words");
    return base;
}

bool join(const Removal& a, const Removal& b, Removal& out) {
    int i = 0, j = 0;
    while (i < a.size || j < b.size) {
        int next;
        if (j == b.size || (i < a.size && a.index[i] < b.index[j])) {
            next = a.index[i++];
        } else if (i == a.size || b.index[j] < a.index[i]) {
            next = b.index[j++];
        } else {
            next = a.index[i++];
            ++j;
        }
        if (out.size == union_size) return false;
        out.index[out.size++] = next;
    }
    return out.size > a.size;
}

class Search {
public:
    explicit Search(std::vector<int> base) : old(std::move(base)), points(space) {
        std::vector<bool> in_base(space);
        for (int word = 0; word < space; ++word) points[word] = decode(word);
        for (int word : old) in_base[word] = true;
        for (int i = 0; i < old_count; ++i)
            for (int j = i + 1; j < old_count; ++j)
                if (conflict(points[old[i]], points[old[j]]))
                    throw std::runtime_error("base is not independent");

        lookup.reserve(12000);
        for (int word = 0; word < space; ++word) {
            if (in_base[word]) continue;
            Removal removal;
            int degree = 0;
            for (int i = 0; i < old_count; ++i) {
                if (!conflict(points[word], points[old[i]])) continue;
                if (degree < union_size) removal.index[degree] = i;
                ++degree;
            }
            if (degree == 0) throw std::runtime_error("base has a zero-conflict outsider");
            if (degree > 4) continue;
            ++census[degree];
            removal.size = degree;
            const auto [loc, inserted] = lookup.try_emplace(removal.key(), groups.size());
            if (inserted) {
                const auto index = groups.size();
                groups.push_back({removal, {}});
                for (int i = 0; i < degree; ++i) incident[removal.index[i]].push_back(index);
            }
            groups[loc->second].words.push_back({word, degree});
        }
    }

    const std::array<int, 5>& histogram() const { return census; }

    bool self_test() const {
        std::vector<Outsider> toy;
        for (int a : {0, 2, 4})
            for (int b : {0, 2, 4})
                if (toy.size() < target)
                    toy.push_back({a + 7 * b, toy.empty() ? 4 : 3});
        std::vector<int> found;
        if (!candidate(toy, found) || found.size() != target) return false;
        toy.front().degree = 3;
        found.clear();
        return !candidate(toy, found) && found.empty();
    }

    Counters run_root(int root, Clock::time_point deadline) {
        Counters count;
        std::vector<Removal> stack;
        std::unordered_set<Key> seen;
        seen.reserve(48000);
        for (auto id : incident[root]) {
            const Removal& seed = groups[id].removal;
            if (seed.index[0] == root && seen.insert(seed.key()).second)
                stack.push_back(seed);
        }

        std::uint64_t steps = 0;
        while (!stack.empty()) {
            if ((++steps & 4095U) == 1 && Clock::now() >= deadline)
                throw std::runtime_error("wall budget before next completed root");
            const Removal current = stack.back();
            stack.pop_back();
            if (current.size == union_size) {
                ++count.unions;
                if (check_pool(current, count)) return count;
                continue;
            }

            for (int i = 0; i < current.size; ++i) {
                for (auto id : incident[current.index[i]]) {
                    const Removal& other = groups[id].removal;
                    if (other.index[0] < root) continue;
                    bool already_considered = false;
                    for (int j = 0; j < i; ++j) {
                        if (std::binary_search(other.index.begin(), other.index.begin() + other.size,
                                               current.index[j])) {
                            already_considered = true;
                            break;
                        }
                    }
                    if (already_considered) continue;
                    Removal combined;
                    if (join(current, other, combined) && seen.insert(combined.key()).second)
                        stack.push_back(combined);
                }
            }
        }
        return count;
    }

    const std::vector<int>& additions() const { return found_words; }
    const std::vector<int>& deletions() const { return found_removals; }

private:
    std::vector<int> old;
    std::vector<Point> points;
    std::vector<Group> groups;
    std::unordered_map<Key, std::size_t> lookup;
    std::array<std::vector<std::size_t>, old_count> incident;
    std::array<int, 5> census{};
    std::vector<int> found_words, found_removals;

    bool complete(const std::vector<int>& active, int need, std::vector<int>& chosen) const {
        if (need == 0) return true;
        for (std::size_t i = 0; i + static_cast<std::size_t>(need) <= active.size(); ++i) {
            const int word = active[i];
            std::vector<int> compatible;
            for (std::size_t j = i + 1; j < active.size(); ++j)
                if (!conflict(points[word], points[active[j]])) compatible.push_back(active[j]);
            chosen.push_back(word);
            if (complete(compatible, need - 1, chosen)) return true;
            chosen.pop_back();
        }
        return false;
    }

    bool candidate(const std::vector<Outsider>& pool, std::vector<int>& chosen) const {
        for (std::size_t anchor = 0; anchor < pool.size(); ++anchor) {
            if (pool[anchor].degree != 4) continue;
            const int word = pool[anchor].word;
            std::vector<int> first;
            for (std::size_t j = 0; j < pool.size(); ++j) {
                if (j == anchor || (j < anchor && pool[j].degree == 4)) continue;
                if (!conflict(points[word], points[pool[j].word])) first.push_back(pool[j].word);
            }
            chosen.push_back(word);
            if (complete(first, target - 1, chosen)) return true;
            chosen.pop_back();
        }
        return false;
    }

    bool check_pool(const Removal& current, Counters& count) {
        std::vector<Outsider> pool;
        bool anchor = false;
        for (unsigned subset = 1; subset < (1U << union_size); ++subset) {
            const int size = __builtin_popcount(subset);
            if (size > 4) continue;
            Key key = 0;
            unsigned remaining = subset;
            int digit = 0;
            while (remaining) {
                const int i = __builtin_ctz(remaining);
                key |= static_cast<Key>(current.index[i] + 1) << (9 * digit++);
                remaining &= remaining - 1;
            }
            const auto group = lookup.find(key);
            if (group == lookup.end()) continue;
            const auto& words = groups[group->second].words;
            pool.insert(pool.end(), words.begin(), words.end());
            anchor |= size == 4;
        }
        if (!anchor) return false;
        ++count.anchored;
        if (pool.size() < target) return false;
        ++count.full_pools;
        if (!candidate(pool, found_words)) return false;

        std::vector<int> combined = found_words;
        for (int i = 0; i < current.size; ++i) found_removals.push_back(old[current.index[i]]);
        for (int word : old)
            if (!std::binary_search(found_removals.begin(), found_removals.end(), word))
                combined.push_back(word);
        if (combined.size() != 368) throw std::runtime_error("witness wrong size");
        for (std::size_t i = 0; i < combined.size(); ++i)
            for (std::size_t j = i + 1; j < combined.size(); ++j)
                if (conflict(points[combined[i]], points[combined[j]]))
                    throw std::runtime_error("witness contains confusable words");
        return true;
    }
};

void print_list(const std::vector<int>& values) {
    std::cout << '[';
    for (std::size_t i = 0; i < values.size(); ++i)
        std::cout << (i ? "," : "") << values[i];
    std::cout << ']';
}
}  // namespace

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw std::runtime_error("usage: verifier base.txt roots wall_seconds");
        const int roots = std::stoi(argv[2]), seconds = std::stoi(argv[3]);
        if (roots < 1 || roots > old_count || seconds < 1)
            throw std::runtime_error("invalid root selection or wall budget");
        const auto deadline = Clock::now() + std::chrono::seconds(seconds);
        Search search(read_base(argv[1]));
        if (!search.self_test()) throw std::runtime_error("positive or missing-anchor control failed");
        const auto& h = search.histogram();
        std::cout << "{\"input\":\"pinned 367-word C7 base\",\"eligible_by_degree\":[" << h[1] << ',' << h[2]
                  << ',' << h[3] << ',' << h[4] << "],\"requested_prefix\":" << roots
                  << ",\"positive_control\":true}" << std::endl;

        std::uint64_t total = 0, anchored = 0, full_pools = 0;
        for (int root = 0; root < roots; ++root) {
            const Counters c = search.run_root(root, deadline);
            if (!search.additions().empty()) {
                std::cout << "{\"status\":\"VERIFIED_GAIN\",\"root\":" << root << ",\"added\":";
                print_list(search.additions());
                std::cout << ",\"removed\":";
                print_list(search.deletions());
                std::cout << "}" << std::endl;
                return 0;
            }
            std::cout << "{\"root\":" << root << ",\"connected_unions\":" << c.unions
                      << ",\"degree_four_unions\":" << c.anchored
                      << ",\"pools_of_at_least_eight\":" << c.full_pools << "}" << std::endl;
            total += c.unions;
            anchored += c.anchored;
            full_pools += c.full_pools;
        }
        std::cout << "{\"status\":\"" << (roots == old_count ? "EXHAUSTED_ALL_ROOTS_NO_GAIN" : "EXHAUSTED_ROOT_PREFIX_NO_GAIN")
                  << "\",\"roots\":" << roots << ",\"connected_unions\":" << total
                  << ",\"degree_four_unions\":" << anchored << ",\"pools_of_at_least_eight\":" << full_pools << "}" << std::endl;
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
