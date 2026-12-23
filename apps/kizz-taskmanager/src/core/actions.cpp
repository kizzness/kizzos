#include "actions.h"

#include "protect.h"

#include <csignal>

#include <sys/pidfd.h>
#include <sys/resource.h>
#include <unistd.h>

namespace kizz {

int KernelSignalPort::open(int pid)
{
    return ::pidfd_open(pid, 0);
}

bool KernelSignalPort::send(int handle, int signal)
{
    return ::pidfd_send_signal(handle, signal, nullptr, 0) == 0;
}

void KernelSignalPort::close(int handle)
{
    ::close(handle);
}

bool KernelSignalPort::lowerPriority(int thread, int nice)
{
    return ::setpriority(PRIO_PROCESS, static_cast<id_t>(thread), nice) == 0;
}

Actions::Actions(const ProcReader &reader, SignalPort &port, unsigned uid, int selfPid)
    : m_reader(reader)
    , m_port(port)
    , m_uid(uid)
    , m_self(selfPid)
{
}

Refusal Actions::check(const ProcId &id) const
{
    if (id.pid <= 1)
        return Refusal::Protected;
    const auto p = m_reader.read(id.pid);
    if (!p || p->state == 'Z' || p->state == 'X')
        return Refusal::Gone;
    if (p->id.start != id.start)
        return Refusal::Reused;
    // Unknown owner counts as somebody else's.
    if (!p->uid || !p->euid || *p->uid != m_uid || *p->euid != m_uid)
        return Refusal::NotYours;

    // Ourselves, and whatever we were started from.
    int up = m_self;
    for (int depth = 0; depth < 64 && up > 1; ++depth) {
        if (up == id.pid)
            return Refusal::Self;
        const auto parent = m_reader.readStat(up);
        if (!parent)
            break;
        up = parent->ppid;
    }
    if (isCritical(*p))
        return Refusal::Protected;
    return Refusal::None;
}

ActionResult Actions::signal(const std::vector<ProcId> &ids, std::initializer_list<int> signals)
{
    ActionResult out;
    for (const ProcId &id : ids) {
        if (id.pid <= 1) {
            ++out.refused;
            continue;
        }
        // Pin first, check second. After the check, the handle can't move to
        // another process, so there is no gap for a reused pid to slip into.
        const int handle = m_port.open(id.pid);
        const Refusal why = check(id);
        if (why == Refusal::Gone || why == Refusal::Reused) {
            ++out.gone;
        } else if (why != Refusal::None) {
            ++out.refused;
        } else if (handle < 0) {
            ++out.failed;
        } else {
            bool ok = true;
            for (const int s : signals)
                ok = m_port.send(handle, s) && ok;
            ok ? ++out.done : ++out.failed;
        }
        if (handle >= 0)
            m_port.close(handle);
    }
    return out;
}

ActionResult Actions::terminate(const std::vector<ProcId> &ids)
{
    // A paused program can't react to anything until it runs again.
    return signal(ids, {SIGTERM, SIGCONT});
}

ActionResult Actions::kill(const std::vector<ProcId> &ids)
{
    return signal(ids, {SIGKILL});
}

ActionResult Actions::pause(const std::vector<ProcId> &ids)
{
    return signal(ids, {SIGSTOP});
}

ActionResult Actions::resume(const std::vector<ProcId> &ids)
{
    return signal(ids, {SIGCONT});
}

ActionResult Actions::lowerPriority(const std::vector<ProcId> &ids)
{
    ActionResult out;
    for (const ProcId &id : ids) {
        const Refusal why = check(id);
        if (why == Refusal::Gone || why == Refusal::Reused) {
            ++out.gone;
            continue;
        }
        if (why != Refusal::None) {
            ++out.refused;
            continue;
        }
        // Linux keeps a priority per thread, so every thread needs it.
        bool any = false;
        for (const int thread : m_reader.threads(id.pid))
            any = m_port.lowerPriority(thread, kLowNice) || any;
        any ? ++out.done : ++out.failed;
    }
    return out;
}

std::vector<ProcId> Actions::alive(const std::vector<ProcId> &ids) const
{
    std::vector<ProcId> out;
    for (const ProcId &id : ids) {
        const auto p = m_reader.readStat(id.pid);
        if (p && p->id == id && p->state != 'Z' && p->state != 'X')
            out.push_back(id);
    }
    return out;
}

} // namespace kizz
