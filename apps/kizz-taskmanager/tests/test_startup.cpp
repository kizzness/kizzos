#include "check.h"

#include "startup.h"

#include <algorithm>

using namespace kizz;
using namespace test;
namespace fs = std::filesystem;

namespace {

struct Rig {
    TempDir dir;
    fs::path user = dir.path / "home/.config/autostart", system = dir.path / "etc/xdg/autostart";
    Startup startup{user, {system}};

    const std::string chat = "# keep me\n[Desktop Entry]\nName=Chat\nIcon=chat\nExec=chat --quiet\n\n[Desktop Action x]\nHidden=odd\n";
    Rig()
    {
        write(system / "chat.desktop", chat);
        write(system / "org.kde.plasmashell.desktop", "[Desktop Entry]\nName=Plasma\nExec=plasmashell\n");
        write(system / "gnome-only.desktop", "[Desktop Entry]\nName=Other\nExec=x\nOnlyShowIn=GNOME;Unity;\n");
        write(system / "not-kde.desktop", "[Desktop Entry]\nName=Other2\nExec=x\nNotShowIn=KDE;\n");
        write(user / "mine.desktop", "[Desktop Entry]\nName=Mine\nExec=/home/x/mine.sh\nHidden=false\n");
    }
    std::optional<StartupItem> item(const std::string &id) const
    {
        for (const auto &i : startup.list())
            if (i.id == id)
                return i;
        return std::nullopt;
    }
};

} // namespace

TEST("list: both folders, other desktops' entries left out, needed ones locked and last")
{
    Rig r;
    const auto all = r.startup.list();
    EQUAL(all.size(), 3u);
    EQUAL(all[0].name, "Chat");
    EQUAL(all[1].name, "Mine");
    EQUAL(all[2].name, "Plasma");
    CHECK(all[0].enabled && all[1].enabled && all[2].enabled);
    CHECK(all[0].fromSystem && !all[1].fromSystem);
    CHECK(!all[0].locked && !all[1].locked && all[2].locked);
}

TEST("system entry: off writes only a user file, on removes it again")
{
    Rig r;
    fs::remove_all(r.user); // the folder may not exist yet
    REQUIRE(r.startup.setEnabled("chat.desktop", false));
    EQUAL(slurp(r.system / "chat.desktop"), r.chat);
    const std::string text = slurp(r.user / "chat.desktop");
    CHECK(text.find("[Desktop Entry]\nHidden=true\n") != std::string::npos);
    CHECK(text.find("Exec=chat --quiet") != std::string::npos);
    CHECK(text.find("[Desktop Action x]\nHidden=odd") != std::string::npos);
    REQUIRE(r.item("chat.desktop"));
    CHECK(!r.item("chat.desktop")->enabled);
    EQUAL(r.item("chat.desktop")->name, "Chat");

    REQUIRE(r.startup.setEnabled("chat.desktop", true));
    CHECK(!fs::exists(r.user / "chat.desktop"));
    CHECK(r.item("chat.desktop")->enabled);
}

TEST("user entry: off and on again keeps everything else")
{
    Rig r;
    REQUIRE(r.startup.setEnabled("mine.desktop", false));
    CHECK(!r.item("mine.desktop")->enabled);
    REQUIRE(r.startup.setEnabled("mine.desktop", true));
    CHECK(r.item("mine.desktop")->enabled);
    EQUAL(slurp(r.user / "mine.desktop"), "[Desktop Entry]\nName=Mine\nExec=/home/x/mine.sh\n");
}

TEST("a link is replaced, the installed app's own file is not changed")
{
    Rig r;
    const fs::path app = r.dir.path / "share/applications/tool.desktop";
    const std::string text = "[Desktop Entry]\nName=Tool\nExec=tool\n";
    write(app, text);
    fs::create_symlink(app, r.user / "tool.desktop");
    REQUIRE(r.startup.setEnabled("tool.desktop", false));
    EQUAL(slurp(app), text);
    CHECK(!r.item("tool.desktop")->enabled);
}

TEST("an off switch made by another program can be turned on")
{
    Rig r;
    write(r.user / "chat.desktop", "[Desktop Entry]\nHidden=true\n");
    REQUIRE(r.item("chat.desktop"));
    EQUAL(r.item("chat.desktop")->name, "Chat");
    CHECK(!r.item("chat.desktop")->enabled);
    REQUIRE(r.startup.setEnabled("chat.desktop", true));
    CHECK(r.item("chat.desktop")->enabled);
    CHECK(slurp(r.user / "chat.desktop").find("Exec=chat --quiet") != std::string::npos);

    write(r.user / "g.desktop", "[Desktop Entry]\nName=G\nExec=g\nX-GNOME-Autostart-enabled=false\n");
    CHECK(!r.item("g.desktop")->enabled);
    REQUIRE(r.startup.setEnabled("g.desktop", true));
    CHECK(r.item("g.desktop")->enabled);
}

TEST("locked, unknown and strange entries are refused with a reason")
{
    Rig r;
    for (const std::string id : {"org.kde.plasmashell.desktop", "nothere.desktop", "../../evil.desktop", "", "chat"}) {
        std::string why;
        CHECK(!r.startup.setEnabled(id, false, &why));
        CHECK(!why.empty());
    }
    CHECK(!fs::exists(r.user / "org.kde.plasmashell.desktop"));
}

TEST_MAIN
