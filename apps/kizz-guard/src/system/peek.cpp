#include "peek.h"

#include "procreader.h"
#include "text.h"

#include <sstream>

namespace fs = std::filesystem;

namespace kizz::guard {

namespace {

// Names browsers, download tools and torrent apps give a file that isn't finished
bool unfinished(const std::string &path)
{
    const std::string low = lower(path);
    for (const char *end : {".crdownload", ".part", ".partial", ".opdownload", ".download", ".aria2", ".!qb"})
        if (low.ends_with(end))
            return true;
    return false;
}

} // namespace

Peek peekAt(int pid, const fs::path &proc)
{
    Peek out;
    const fs::path dir = proc / std::to_string(pid);
    const auto stat = readFile(dir / "stat");
    const size_t close = stat ? stat->rfind(')') : std::string::npos;
    if (close == std::string::npos)
        return out;
    // After the name: state, parent, group, session, terminal
    std::istringstream in(stat->substr(close + 1));
    std::string state;
    long long parent = 0, group = 0, session = 0, terminal = 0;
    if (!(in >> state >> parent >> group >> session >> terminal))
        return out;
    out.terminal = terminal != 0;

    std::error_code ec;
    fs::directory_iterator it(dir / "fd", ec);
    if (ec)
        return out;
    for (const fs::directory_iterator end; !ec && it != end; it.increment(ec)) {
        std::error_code gone;
        std::string target = fs::read_symlink(it->path(), gone).string();
        if (gone || target.empty() || target[0] != '/')
            continue;
        if (target.ends_with(" (deleted)"))
            target.resize(target.size() - 10);
        if (target.starts_with("/dev/video"))
            out.recording = true;
        else if (target.starts_with("/dev/snd/pcm"))
            (target.back() == 'c' ? out.recording : out.playing) = true;
        else if (unfinished(target))
            out.downloading = true;
    }
    out.seen = !ec;
    return out;
}

} // namespace kizz::guard
