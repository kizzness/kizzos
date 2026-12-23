// A very small test runner, plus a builder for fake /proc trees.
#pragma once

#include "types.h"

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <sstream>

#include <unistd.h>

namespace test {

struct Case {
    const char *name;
    std::function<void()> run;
};
inline std::vector<Case> &cases()
{
    static std::vector<Case> all;
    return all;
}
inline int &failures()
{
    static int n = 0;
    return n;
}
struct Register {
    Register(const char *name, std::function<void()> f) { cases().push_back({name, std::move(f)}); }
};

template <class T> std::string show(const T &v)
{
    std::ostringstream o;
    o << std::boolalpha << v;
    return o.str();
}
template <class T> std::string show(const std::optional<T> &v) { return v ? show(*v) : "nothing"; }

inline void report(const char *file, int line, const std::string &text)
{
    ++failures();
    std::cout << "    FAIL " << std::filesystem::path(file).filename().string() << ":" << line << "  " << text << "\n";
}

inline int runAll()
{
    for (const Case &c : cases()) {
        const int before = failures();
        try {
            c.run();
        } catch (const std::exception &e) {
            report(c.name, 0, std::string("threw: ") + e.what());
        }
        std::cout << (failures() == before ? "ok    " : "FAIL  ") << c.name << "\n";
    }
    std::cout << cases().size() << " tests, " << failures() << " failed checks\n";
    return failures() || cases().empty() ? 1 : 0;
}

// A folder that disappears with the test.
class TempDir
{
public:
    TempDir()
    {
        std::string t = (std::filesystem::temp_directory_path() / "kizz-test-XXXXXX").string();
        if (!mkdtemp(t.data()))
            throw std::runtime_error("no temp folder");
        path = t;
    }
    ~TempDir()
    {
        std::error_code ec;
        std::filesystem::remove_all(path, ec);
    }
    TempDir(const TempDir &) = delete;
    TempDir &operator=(const TempDir &) = delete;
    std::filesystem::path path;
};

inline void write(const std::filesystem::path &p, const std::string &text)
{
    std::filesystem::create_directories(p.parent_path());
    std::ofstream out(p, std::ios::binary | std::ios::trunc);
    out << text;
    if (!out)
        throw std::runtime_error("cannot write " + p.string());
}

inline std::string slurp(const std::filesystem::path &p)
{
    std::ifstream in(p, std::ios::binary);
    std::ostringstream o;
    o << in.rdbuf();
    return o.str();
}

constexpr uint64_t MB = 1024 * 1024;

struct FakeProc {
    int pid = 100;
    int ppid = 1;
    std::string comm = "app";
    std::vector<std::string> args = {};
    std::string exe = {};
    std::string cgroup = "/";
    unsigned uid = 1000;
    uint64_t start = 5000;
    uint64_t ticks = 0;
    char state = 'S';
    int nice = 0;
    uint64_t rss = 10 * MB;
    std::optional<uint64_t> pss = {};
    std::optional<std::pair<uint64_t, uint64_t>> io = {};
    bool kernel = false;
    bool joinArgsWithSpaces = false;
};

// Writes files in the same shape the kernel does.
class FakeRoot
{
public:
    std::filesystem::path proc() const { return m_dir.path / "proc"; }
    std::filesystem::path sys() const { return m_dir.path / "sys"; }
    std::filesystem::path dir() const { return m_dir.path; }

    FakeRoot()
    {
        std::filesystem::create_directories(sys());
        system(0, 0);
        memory(16000, 8000);
    }

    void system(uint64_t busy, uint64_t idle)
    {
        write(proc() / "stat",
              "cpu  " + std::to_string(busy) + " 0 0 " + std::to_string(idle) + " 0 0 0 0 0 0\ncpu0 1 2 3 4\nbtime 1700000000\n");
    }
    void memory(uint64_t totalMb, uint64_t freeMb, uint64_t swapTotalMb = 0, uint64_t swapFreeMb = 0)
    {
        const auto kb = [](uint64_t mb) { return std::to_string(mb * 1024) + " kB\n"; };
        write(proc() / "meminfo", "MemTotal:       " + kb(totalMb) + "MemFree:        " + kb(1) + "MemAvailable:   " + kb(freeMb)
                                      + "SwapTotal:      " + kb(swapTotalMb) + "SwapFree:       " + kb(swapFreeMb));
    }
    void add(const FakeProc &p)
    {
        const auto dir = proc() / std::to_string(p.pid);
        std::filesystem::remove_all(dir);
        std::ostringstream stat;
        stat << p.pid << " (" << p.comm << ") " << p.state << ' ' << p.ppid << " 1 1 0 -1 " << (p.kernel ? 0x00200040 : 0x400000)
             << " 0 0 0 0 " << p.ticks << " 0 0 0 20 " << p.nice << " 1 0 " << p.start << " 1000000 "
             << p.rss / static_cast<uint64_t>(sysconf(_SC_PAGESIZE)) << " 184467440 1 1 0 0 0 0 0 0 0 0 0 0 17 0 0 0 0 0 0\n";
        write(dir / "stat", stat.str());
        write(dir / "status", "Name:\t" + p.comm + "\nUid:\t" + std::to_string(p.uid) + "\t" + std::to_string(p.uid) + "\t0\t0\n");
        std::string cmd;
        for (size_t i = 0; i < p.args.size(); ++i) {
            cmd += p.args[i];
            if (!p.joinArgsWithSpaces || i + 1 == p.args.size())
                cmd += '\0';
            else
                cmd += ' ';
        }
        write(dir / "cmdline", cmd);
        write(dir / "cgroup", "0::" + p.cgroup + "\n");
        if (p.pss)
            write(dir / "smaps_rollup",
                  "00400000-7fff ---p 00000000 00:00 0 [rollup]\nRss:  99999999 kB\nPss:  " + std::to_string(*p.pss / 1024)
                      + " kB\nPss_Anon: 5 kB\n");
        if (p.io)
            write(dir / "io", "rchar: 1\nwchar: 2\nread_bytes: " + std::to_string(p.io->first)
                                  + "\nwrite_bytes: " + std::to_string(p.io->second) + "\ncancelled_write_bytes: 0\n");
        std::filesystem::create_directories(dir / "task" / std::to_string(p.pid));
        if (!p.exe.empty())
            std::filesystem::create_symlink(p.exe, dir / "exe");
    }
    void openFiles(int pid) { std::filesystem::create_directories(proc() / std::to_string(pid) / "fd"); }
    void drm(int pid, int fd, const std::string &info, const std::string &node = "/dev/dri/renderD128")
    {
        openFiles(pid);
        const auto dir = proc() / std::to_string(pid);
        const auto link = dir / "fd" / std::to_string(fd);
        std::filesystem::remove(link);
        std::filesystem::create_symlink(node, link);
        write(dir / "fdinfo" / std::to_string(fd), info);
    }
    void remove(int pid) { std::filesystem::remove_all(proc() / std::to_string(pid)); }

private:
    TempDir m_dir;
};

} // namespace test

#define TEST_CAT2(a, b) a##b
#define TEST_CAT(a, b) TEST_CAT2(a, b)
#define TEST(name)                                                                                                             \
    static void TEST_CAT(testFn, __LINE__)();                                                                                  \
    static const test::Register TEST_CAT(testReg, __LINE__)(name, TEST_CAT(testFn, __LINE__));                                 \
    static void TEST_CAT(testFn, __LINE__)()
#define CHECK(x)                                                                                                               \
    do {                                                                                                                       \
        if (!(x))                                                                                                              \
            test::report(__FILE__, __LINE__, #x);                                                                              \
    } while (0)
#define EQUAL(got, want)                                                                                                       \
    do {                                                                                                                       \
        const auto g_ = (got);                                                                                                 \
        const auto w_ = (want);                                                                                                \
        if (!(g_ == w_))                                                                                                       \
            test::report(__FILE__, __LINE__, std::string(#got) + "\n         got:  " + test::show(g_) + "\n         want: " + test::show(w_)); \
    } while (0)
#define NEAR(got, want)                                                                                                        \
    do {                                                                                                                       \
        const std::optional<double> g_ = (got);                                                                                \
        if (!g_ || std::fabs(*g_ - (want)) > 0.01)                                                                             \
            test::report(__FILE__, __LINE__, std::string(#got) + " got " + test::show(g_) + ", want " + test::show(want));     \
    } while (0)
#define REQUIRE(x)                                                                                                             \
    do {                                                                                                                       \
        if (!(x)) {                                                                                                            \
            test::report(__FILE__, __LINE__, #x);                                                                              \
            return;                                                                                                            \
        }                                                                                                                      \
    } while (0)
#define TEST_MAIN                                                                                                              \
    int main() { return test::runAll(); }
