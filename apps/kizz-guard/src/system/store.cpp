#include "store.h"

#include "names.h"

#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QLockFile>
#include <QSaveFile>
#include <QStandardPaths>

using namespace Qt::StringLiterals;

namespace kizz::guard {

Store::Store(QString path)
    : m_path(std::move(path))
{
}

QString Store::defaultPath()
{
    return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + u"/kizz-guard/rules.json"_s;
}

Rules Store::read() const
{
    QFile file(m_path);
    const QFileInfo info(m_path);
    if (!info.exists() && !info.isSymLink())
        return {};
    if (!info.isFile() || !file.open(QIODevice::ReadOnly)) {
        Rules broken;
        broken.ok = false;
        broken.problem = u"The rules file can't be opened."_s;
        return broken;
    }
    return parseRules(file.read(1024 * 1024 + 1));
}

bool Store::set(const std::string &key, Rule rule, QString *error) const
{
    const auto fail = [&](const QString &why) {
        *error = why;
        return false;
    };
    if (!validKey(key))
        return fail(u"That isn't an app ID."_s);
    if (!QDir().mkpath(QFileInfo(m_path).path()))
        return fail(u"The settings folder can't be created."_s);
    // Two changes at once must not lose one of them
    QLockFile lock(m_path + u".lock"_s);
    if (!lock.tryLock(3000))
        return fail(u"Another program is changing the rules. Try again."_s);
    Rules rules = read();
    if (!rules.ok)
        return fail(rules.problem + u" Nothing was changed. \"kizz-guard reset-rules\" starts a new one and keeps the old file."_s);
    if (rule == Rule::None)
        rules.apps.erase(key);
    else
        rules.apps[key] = rule;
    QSaveFile file(m_path);
    if (!file.open(QIODevice::WriteOnly) || file.write(writeRules(rules)) < 0 || !file.commit())
        return fail(u"The rules can't be saved: %1"_s.arg(file.errorString()));
    return true;
}

bool Store::reset(QString *error) const
{
    if (!QFileInfo::exists(m_path))
        return true;
    const QString aside = m_path + u'.' + QDateTime::currentDateTimeUtc().toString(u"yyyyMMdd-HHmmss"_s) + u".old"_s;
    if (QFile::rename(m_path, aside))
        return true;
    *error = u"The old rules file can't be renamed."_s;
    return false;
}

} // namespace kizz::guard
