// Reads and edits the text of MangoHud.conf. Lines we don't own stay exactly as they are.
#pragma once

#include <QByteArray>
#include <optional>

namespace kizz {

// The value MangoHud would use: the last one wins, "#" starts a comment, a name without "=" means 1
std::optional<QByteArray> hudOption(const QByteArray &text, const QByteArray &key);

// Changes the line MangoHud would use, or adds one at the end
QByteArray withHudOption(const QByteArray &text, const QByteArray &key, const QByteArray &value);

// What we write when there is no file yet
QByteArray newHudConfig();

bool hudShown(const QByteArray &text);

// Frames per second, 0 for no cap. MangoHud allows a list, the first one is used at the start
int frameCap(const QByteArray &text);

// Only these can be set from the window
bool isKnownCap(int fps);

} // namespace kizz
