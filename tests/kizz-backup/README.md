# Kizz Backup

"Backup" in Start copies the user's own files to a USB drive and gets them back. Nothing runs in the background, nothing goes online.
File History keeps earlier versions on the *same* drive, so it doesn't help when the drive breaks. This does.

| File | |
|---|---|
| `system_files/usr/bin/kizz-backup` | the program: windows (kdialog) and commands, see `kizz-backup --help` |
| `system_files/usr/share/applications/org.kizzos.backup.desktop` | Start menu entry |
| `system_files/usr/bin/kizz-care` | the health check shows "Last backup: 12 Dec, on 'KIZZ USB'". "No backup yet" is never a warning |
| `build_files/makeicons.py` | the icon |

## What is on the drive

```
kizzOS Backup/<computer>-<user>/
  kizz-backup.json   shows that the folder is ours. Without it nothing in there is touched
  READ ME.txt        explains the folders to people
  Latest/            the newest copy of every file
  Older/<backup>/    files that were changed or deleted after that backup
  Lists/<backup>     what belongs to a backup, with a hash of every file
  New <number>/      a backup that isn't finished
```

**Why one current copy plus older files, and not hard links:** most USB drives are exFAT, FAT32 or NTFS and can't share files between versions,
so that way is needed anyway. One way for all drives means one thing to test. It takes the same space, and by hand it's
the easiest to read: everything is in `Latest`. The price: an old version isn't one complete folder. The program puts it together from the lists.

## How a backup runs

1. New and changed files go to `New <number>`: written under another name, `fsync`, read back from the drive, compared by hash, renamed.
2. The list is written the same way. **From here on the backup counts.** Until here nothing of the earlier ones was touched.
3. Old files move from `Latest` to `Older`, new ones from `New` to `Latest`. These are only renames.

If it's cut off in step 1, the next backup uses what is there after comparing it. In step 3, the next one finishes the moves first. Reading works
at any moment, because a file is looked for in every place it can be in and its hash is compared.

- Unchanged means same size, date and change date. If only a date differs, the content is compared.
- A file that can't be read, keeps changing or is too big keeps its last copy, and is listed as not copied.
- If the newest list is damaged, the next backup compares every file instead of trusting dates.

## Which versions stay

The newest 3, all of the last 30 days, then the newest of each month for a year, then the newest of each year. Nothing goes if a list
can't be read, or if there's more than a year between the last two backups (maybe the clock is wrong). If the drive is too full, the window
asks before it removes the oldest ones (`--make-room` in the command). The newest backup is never removed.

## What isn't backed up

Everything in the home folder is, hidden settings too, except:

| Left out | Why |
|---|---|
| `.cache`, caches of Flatpak apps and browsers, `.thumbnails`, the search index | made again by themselves |
| the bin | the user deleted it |
| installed Flatpak apps, containers | downloaded again. The apps' own data is kept |
| Steam games | downloaded again. `userdata` and the Windows user folders with saved games are kept |
| `.snapshots`, `.kizz-history` | snapshots |
| `.local/share/kizz-scan` | files that were set aside as dangerous |
| "I'm open on this computer" marks of browsers | would keep the browser from starting on another computer |
| other drives inside the home folder, sockets | not the user's files here. Other drives are listed as not copied |

Links are written into the list, never followed.

## Names

Signs that Windows drives can't hold become a number, `a: b?.txt` is `a%3A b%3F.txt` on the drive. If two names only differ in big and small letters,
one gets a mark like `%~1a2b3c4d`. The list has the real names. On FAT32, files over 4 GB are listed as not copied.

## Getting files back

An existing file with other content is never replaced: it's called `letter (before restore 23 Dec 14.05).odt` afterwards. For hidden files the note
comes at the very end, so that programs don't load both. If a link or file is where a folder has to be, the folder is called `... (from backup)`.
A damaged copy never takes the real name. All backups on a drive can be picked, also those of another computer or user name. Links into the old home folder
lead to the new one.

## Limits

- The drive isn't encrypted. The window says so once.
- Files are copied one after the other, not frozen at one moment. Open programs (browsers, virtual machines) should be closed.
- Renamed or moved files are copied again. Tags and stars from Files aren't kept. Files with two names (hard links) become two files.
- Many small files are slow, because each one is written out and read back.
- Only drives that `lsblk` calls USB or removable are offered. A card in a built-in slot may not be.
- After installing the system again, the computer has a new number and starts a new backup next to the old one.
- Settings that contain the old user name inside a file aren't rewritten.
- If the power fails while something is restored, a hidden `.kizz-restore-...` file can stay behind.
- FAT32 and exFAT have no journal. After a power cut the drive itself can have errors. The hashes find them, but only a drive check repairs them.

## Tests

`python3 tests/kizz-backup/test_kizz_backup.py`, 63 tests, about 25 seconds, on Linux and Windows. The drive is a folder, the home folder is in memory.
The most important one cuts a first, second and thinning backup off at every single change it makes and compares all versions afterwards.

Not tested yet: real drives (exFAT, FAT32, NTFS, pulling one out), the real kdialog windows, and `lsblk`, `syncfs`, `renameat2` and `systemd-inhibit` on kizzOS.

## On real drive formats
`real.py` makes drives out of files (ext4, btrfs, exFAT, FAT32, NTFS), backs up, kills the program in the middle, makes the drive fail in the
middle, and compares every version that comes back. It needs Linux and root, so only on a test machine: `.github/workflows/backup-drives.yml`
runs it. After a drive failed, NTFS is marked as not clean and Linux may refuse to open it. The test clears that with `ntfsfix -d`.
On a real computer that means: plug it into Windows once, or let Files repair it.
