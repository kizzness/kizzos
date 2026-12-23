// Turns the answers of kizz-care into what the "Storage and health" card shows. No side effects
#pragma once

#include <QByteArray>
#include <QString>
#include <QVariantMap>

namespace kizz {

// kizz-care storage --json: {known, measuredAt, space, history, downloads: [text], items: [{id, name, note, size, empty}]}
QVariantMap parseStorage(const QByteArray &json);

// kizz-care health --json: {known, calm, space, lines: [{text, detail, problem, resume}]}. calm is empty when there are lines
QVariantMap parseHealth(const QByteArray &json);

// kizz-care clean --json: the sentence for the user, or empty
QString parseCleaned(const QByteArray &json);

// Sample answers for --demo
QByteArray demoStorage();
QByteArray demoHealth();

} // namespace kizz
