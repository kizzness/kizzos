// Closing, pausing and slowing down processes, with the checks that keep it
// from ever hitting the wrong one.
#pragma once

#include "procreader.h"

namespace kizz {

// The only door to the kernel, so tests can watch what would be sent.
class SignalPort
{
public:
    virtual ~SignalPort() = default;
    // Pins the process: a handle keeps meaning the same process even if its
    // pid is reused. Returns a negative number if it can't be opened.
    virtual int open(int pid) = 0;
    virtual bool send(int handle, int signal) = 0;
    virtual void close(int handle) = 0;
    virtual bool lowerPriority(int thread, int nice) = 0;
};

class KernelSignalPort : public SignalPort
{
public:
    int open(int pid) override;
    bool send(int handle, int signal) override;
    void close(int handle) override;
    bool lowerPriority(int thread, int nice) override;
};

enum class Refusal {
    None,
    Gone,      // already closed
    Reused,    // the pid now belongs to something else
    NotYours,  // another user's, or running with special rights
    Protected, // the desktop needs it
    Self       // this task manager, or what it runs inside
};

struct ActionResult {
    int done = 0;
    int gone = 0;
    int refused = 0;
    int failed = 0;
};

class Actions
{
public:
    static constexpr int kLowNice = 10;

    Actions(const ProcReader &reader, SignalPort &port, unsigned uid, int selfPid);

    Refusal check(const ProcId &id) const;

    ActionResult terminate(const std::vector<ProcId> &ids); // ask to close
    ActionResult kill(const std::vector<ProcId> &ids);      // no questions asked
    ActionResult pause(const std::vector<ProcId> &ids);
    ActionResult resume(const std::vector<ProcId> &ids);
    ActionResult lowerPriority(const std::vector<ProcId> &ids);

    // The ones that are still the same running process.
    std::vector<ProcId> alive(const std::vector<ProcId> &ids) const;

private:
    ActionResult signal(const std::vector<ProcId> &ids, std::initializer_list<int> signals);

    const ProcReader &m_reader;
    SignalPort &m_port;
    unsigned m_uid;
    int m_self;
};

} // namespace kizz
