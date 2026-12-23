#pragma once

#include <QByteArray>
#include <QObject>
#include <QStringList>
#include <functional>

// Runs a fixed program with a list of arguments, without a shell and without blocking the window
class Runner : public QObject
{
    Q_OBJECT

public:
    using QObject::QObject;
    // code is -1 if the program couldn't start, crashed or took too long. out is empty unless code is 0
    using Done = std::function<void(int code, const QByteArray &out)>;
    void run(const QString &program, const QStringList &args, Done done, int timeoutMs = 10000);
};
