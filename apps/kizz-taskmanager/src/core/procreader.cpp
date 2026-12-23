#include "procreader.h"

#include <algorithm>
#include <cctype>
#include <cerrno>
#include <charconv>
#include <cstring>
#include <sstream>

#include <fcntl.h>
#include <unistd.h>

namespace fs = std::filesystem;

namespace kizz {

namespace {

std::optional<uint64_t> number(std::string_view s)
{
    while (!s.empty() && std::isspace(static_cast<unsigned char>(s.front())))
        s.remove_prefix(1);
    uint64_t v = 0;
    const auto r = std::from_chars(s.data(), s.data() + s.size(), v);
    if (r.ec != std::errc())
        return std::nullopt;
    return v;
}

// Calls fn(key, value) for each "key: value" line.
template <class F> void eachField(const std::string &text, F fn)
{
    size_t pos = 0;
    while (pos < text.size()) {
        size_t end = text.find('\n', pos);
        if (end == std::string::npos)
            end = text.size();
        const std::string_view line(text.data() + pos, end - pos);
        const size_t colon = line.find(':');
        if (colon != std::string_view::npos)
            fn(line.substr(0, colon), line.substr(colon + 1));
        pos = end + 1;
    }
}

bool startsWith(std::string_view s, std::string_view prefix)
{
    return s.substr(0, prefix.size()) == prefix;
}

std::optional<int> pidFromName(const std::string &name)
{
    int pid = 0;
    const auto r = std::from_chars(name.data(), name.data() + name.size(), pid);
    if (r.ec != std::errc() || r.ptr != name.data() + name.size() || pid <= 0)
        return std::nullopt;
    return pid;
}

std::vector<int> numericEntries(const fs::path &dir)
{
    std::vector<int> out;
    std::error_code ec;
    for (fs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec)) {
        if (const auto n = pidFromName(it->path().filename().string()))
            out.push_back(*n);
    }
    std::sort(out.begin(), out.end());
    return out;
}

} // namespace

std::optional<std::string> readFile(const fs::path &path)
{
    const int fd = ::open(path.c_str(), O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return std::nullopt;
    std::string out;
    char buf[8192];
    for (;;) {
        const ssize_t n = ::read(fd, buf, sizeof buf);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            ::close(fd);
            return std::nullopt;
        }
        if (n == 0)
            break;
        out.append(buf, static_cast<size_t>(n));
    }
    ::close(fd);
    return out;
}

// Arguments are separated by NUL. Chromium rewrites its helpers' command line
// into one long string with spaces, so that case is split again.
std::vector<std::string> splitArgs(const std::string &raw)
{
    std::vector<std::string> out;
    std::string cur;
    for (const char c : raw) {
        if (c == '\0') {
            if (!cur.empty())
                out.push_back(std::move(cur));
            cur.clear();
        } else {
            cur += c;
        }
    }
    if (!cur.empty())
        out.push_back(std::move(cur));

    if (out.size() == 1 && out[0].find(" --type=") != std::string::npos) {
        std::istringstream in(out[0]);
        out.clear();
        for (std::string word; in >> word;)
            out.push_back(word);
    }
    return out;
}

ProcReader::ProcReader(fs::path proc, fs::path sys)
    : m_proc(std::move(proc))
    , m_sys(std::move(sys))
    , m_page(static_cast<uint64_t>(::sysconf(_SC_PAGESIZE)))
{
}

std::vector<int> ProcReader::pids() const
{
    return numericEntries(m_proc);
}

std::vector<int> ProcReader::threads(int pid) const
{
    return numericEntries(m_proc / std::to_string(pid) / "task");
}

std::optional<RawProc> ProcReader::readStat(int pid) const
{
    const auto text = readFile(m_proc / std::to_string(pid) / "stat");
    if (!text)
        return std::nullopt;
    // The name is in brackets and may itself contain brackets and spaces.
    const size_t open = text->find('(');
    const size_t close = text->rfind(')');
    if (open == std::string::npos || close == std::string::npos || close < open)
        return std::nullopt;

    std::vector<std::string> f;
    std::istringstream in(text->substr(close + 1));
    for (std::string word; in >> word;)
        f.push_back(word);
    if (f.size() < 22)
        return std::nullopt;

    const auto ppid = number(f[1]), flags = number(f[6]), utime = number(f[11]), stime = number(f[12]),
               start = number(f[19]), rss = number(f[21]);
    if (!ppid || !utime || !stime || !start)
        return std::nullopt;

    RawProc p;
    p.id = {pid, *start};
    p.comm = text->substr(open + 1, close - open - 1);
    p.state = f[0][0];
    p.ppid = static_cast<int>(*ppid);
    p.kernel = flags && (*flags & 0x00200000); // PF_KTHREAD
    p.cpuTicks = *utime + *stime;
    p.nice = std::atoi(f[16].c_str());
    p.rssBytes = rss.value_or(0) * m_page;
    return p;
}

void ProcReader::readIdentity(RawProc &p) const
{
    const fs::path dir = m_proc / std::to_string(p.id.pid);
    // The owner of the folder is not enough: sandboxed browser tabs belong to
    // the user but their folder belongs to root.
    if (const auto status = readFile(dir / "status")) {
        eachField(*status, [&](std::string_view k, std::string_view v) {
            if (k != "Uid")
                return;
            std::istringstream in{std::string(v)};
            unsigned real = 0, effective = 0;
            if (in >> real >> effective) {
                p.uid = real;
                p.euid = effective;
            }
        });
    }
    if (const auto cmd = readFile(dir / "cmdline"))
        p.args = splitArgs(*cmd);
    if (const auto cg = readFile(dir / "cgroup")) {
        std::istringstream in(*cg);
        for (std::string line; std::getline(in, line);) {
            if (startsWith(line, "0::"))
                p.cgroup = line.substr(3);
        }
    }
    std::error_code ec;
    const fs::path exe = fs::read_symlink(dir / "exe", ec);
    if (!ec) {
        p.exe = exe.string();
        // Shown after an update replaced the file of a running program.
        const std::string gone = " (deleted)";
        if (p.exe.size() > gone.size() && p.exe.ends_with(gone))
            p.exe.resize(p.exe.size() - gone.size());
    }
}

void ProcReader::readIo(RawProc &p) const
{
    const auto text = readFile(m_proc / std::to_string(p.id.pid) / "io");
    if (!text)
        return;
    eachField(*text, [&](std::string_view k, std::string_view v) {
        if (k == "read_bytes")
            p.ioRead = number(v);
        else if (k == "write_bytes")
            p.ioWrite = number(v);
    });
}

std::optional<RawProc> ProcReader::read(int pid) const
{
    auto p = readStat(pid);
    if (p) {
        readIdentity(*p);
        readIo(*p);
    }
    return p;
}

std::optional<uint64_t> ProcReader::readPss(int pid) const
{
    const auto text = readFile(m_proc / std::to_string(pid) / "smaps_rollup");
    if (!text)
        return std::nullopt;
    std::optional<uint64_t> pss;
    eachField(*text, [&](std::string_view k, std::string_view v) {
        if (k == "Pss")
            if (const auto kb = number(v))
                pss = *kb * 1024;
    });
    return pss;
}

GpuRead ProcReader::readGpu(int pid) const
{
    GpuRead out;
    const fs::path dir = m_proc / std::to_string(pid);
    std::error_code ec;
    fs::directory_iterator it(dir / "fd", ec);
    if (ec)
        return out;
    out.readable = true;

    for (const fs::directory_iterator end; !ec && it != end; it.increment(ec)) {
        std::error_code linkError;
        const std::string target = fs::read_symlink(it->path(), linkError).string();
        if (linkError)
            continue;
        if (startsWith(target, "/dev/nvidia")) {
            out.opaque = true;
            continue;
        }
        if (!startsWith(target, "/dev/dri/"))
            continue;
        const auto info = readFile(dir / "fdinfo" / it->path().filename());
        if (!info) {
            out.opaque = true;
            continue;
        }

        GpuClient c;
        std::string device, client;
        std::optional<uint64_t> vram, vramOld;
        eachField(*info, [&](std::string_view k, std::string_view v) {
            const auto trimmed = [&] {
                std::string s(v);
                s.erase(0, s.find_first_not_of(" \t"));
                s.erase(s.find_last_not_of(" \t") + 1);
                return s;
            };
            const auto bytes = [&]() -> std::optional<uint64_t> {
                const auto n = number(v);
                if (!n)
                    return n;
                if (v.find("KiB") != std::string_view::npos)
                    return *n * 1024;
                if (v.find("MiB") != std::string_view::npos)
                    return *n * 1024 * 1024;
                return n;
            };
            const auto engine = [&](std::string_view prefix) { return std::string(k.substr(prefix.size())); };
            if (k == "drm-pdev") {
                device = trimmed();
            } else if (k == "drm-client-id") {
                client = trimmed();
            } else if (startsWith(k, "drm-engine-capacity-")) {
                return;
            } else if (startsWith(k, "drm-engine-")) {
                if (const auto n = number(v))
                    c.busyNs[engine("drm-engine-")] = *n;
            } else if (startsWith(k, "drm-total-cycles-")) {
                if (const auto n = number(v))
                    c.totalCycles[engine("drm-total-cycles-")] = *n;
            } else if (startsWith(k, "drm-cycles-")) {
                if (const auto n = number(v))
                    c.cycles[engine("drm-cycles-")] = *n;
            } else if (k == "drm-resident-vram" || k == "drm-resident-vram0") {
                vram = bytes();
            } else if (k == "drm-memory-vram") {
                vramOld = bytes();
            }
        });
        c.vramBytes = vram ? vram : vramOld;
        if (client.empty() || (c.busyNs.empty() && c.cycles.empty())) {
            // Card nodes used only for display setup also land here. Without
            // an engine line there is nothing honest to report.
            out.opaque = true;
            continue;
        }
        c.id = device + "#" + client;
        const bool seen = std::any_of(out.clients.begin(), out.clients.end(),
                                      [&](const GpuClient &o) { return o.id == c.id; });
        if (!seen)
            out.clients.push_back(std::move(c));
    }
    return out;
}

SystemRaw ProcReader::readSystem() const
{
    SystemRaw s;
    if (const auto text = readFile(m_proc / "stat")) {
        std::istringstream in(*text);
        for (std::string line; std::getline(in, line);) {
            std::istringstream words(line);
            std::string key;
            words >> key;
            if (key == "cpu") {
                // user nice system idle iowait irq softirq steal
                uint64_t v[8] = {}, total = 0;
                int n = 0;
                while (n < 8 && words >> v[n])
                    total += v[n++];
                if (n >= 5) {
                    s.cpuTotal = total;
                    s.cpuIdle = v[3] + v[4];
                }
            } else if (key == "btime") {
                uint64_t t = 0;
                if (words >> t)
                    s.bootTime = t;
            }
        }
    }
    if (const auto text = readFile(m_proc / "meminfo")) {
        eachField(*text, [&](std::string_view k, std::string_view v) {
            std::optional<uint64_t> *dest = k == "MemTotal" ? &s.memTotal
                : k == "MemAvailable"                       ? &s.memAvailable
                : k == "SwapTotal"                          ? &s.swapTotal
                : k == "SwapFree"                           ? &s.swapFree
                                                            : nullptr;
            if (dest)
                if (const auto kb = number(v))
                    *dest = *kb * 1024;
        });
    }
    if (const auto text = readFile(m_proc / "swaps")) {
        std::istringstream in(*text);
        std::string line;
        std::getline(in, line); // header
        bool any = false, zram = true;
        while (std::getline(in, line)) {
            if (line.empty())
                continue;
            any = true;
            zram = zram && startsWith(line, "/dev/zram");
        }
        if (any)
            s.swapIsZram = zram;
    }
    const auto pressure = [&](const char *what) -> std::optional<double> {
        const auto text = readFile(m_proc / "pressure" / what);
        const size_t at = text ? text->find("some avg10=") : std::string::npos;
        if (at == std::string::npos)
            return std::nullopt;
        return std::strtod(text->c_str() + at + std::strlen("some avg10="), nullptr);
    };
    s.memPressure = pressure("memory");
    s.ioPressure = pressure("io");
    if (const auto text = readFile(m_proc / "net" / "dev")) {
        struct Nic {
            uint64_t rx, tx;
            bool real;
        };
        std::vector<Nic> nics;
        eachField(*text, [&](std::string_view k, std::string_view v) {
            std::string name(k);
            name.erase(0, name.find_first_not_of(' '));
            // Traffic through a VPN or container also crosses the real card.
            // Counting both would double it.
            for (const char *skip : {"lo", "veth", "docker", "podman", "br-", "virbr", "tun", "tap", "wg", "proton", "pvpn", "ipv6leak"}) {
                if (name == skip || (std::strcmp(skip, "lo") != 0 && startsWith(name, skip)))
                    return;
            }
            std::istringstream in{std::string(v)};
            uint64_t f[9] = {};
            for (auto &x : f)
                if (!(in >> x))
                    return;
            std::error_code ec;
            nics.push_back({f[0], f[8], fs::exists(m_sys / "class" / "net" / name / "device", ec)});
        });
        const bool haveReal = std::any_of(nics.begin(), nics.end(), [](const Nic &n) { return n.real; });
        for (const Nic &n : nics) {
            if (haveReal && !n.real)
                continue;
            s.netRx = s.netRx.value_or(0) + n.rx;
            s.netTx = s.netTx.value_or(0) + n.tx;
        }
    }
    std::error_code ec;
    for (fs::directory_iterator it(m_sys / "class" / "drm", ec), end; !ec && it != end; it.increment(ec)) {
        const auto name = it->path().filename().string();
        if (!startsWith(name, "card") || name.find('-') != std::string::npos)
            continue;
        if (const auto text = readFile(it->path() / "device" / "gpu_busy_percent"))
            if (const auto n = number(*text))
                s.gpuBusy = std::max(s.gpuBusy.value_or(0), static_cast<double>(*n));
    }
    return s;
}

} // namespace kizz
