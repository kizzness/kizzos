# Kizz Scan

Checks files with ClamAV, only while the computer isn't in use or when the user asks. Nothing stays running
except `swayidle`, which waits for 10 minutes without use and stops the scan when the user is back.

- Bad downloads are set aside and can be put back. Bad files anywhere else are only reported, so a wrong alarm
  can't break a project. Nothing is deleted or uploaded, and there are no notifications.
- Automatic scans are skipped on battery, while Studio or a Steam game runs, or with less than 3000 MB free.

## build.sh lines
```bash
dnf5 install -y swayidle kdialog
chmod 0755 /usr/bin/kizz-scan
systemctl --global enable kizz-scan-idle.service
```

## Tests
In the built image, with the real scanner and a harmless made-up threat (copy `tests/` to `/tmp/t` first):
```bash
KIZZ_TEST_REAL=1 KIZZ_SCAN_SCRIPT=/usr/bin/kizz-scan python3 /tmp/t/test_kizz_scan.py -v
```
Without `KIZZ_TEST_REAL` a stand-in engine is used, so it also runs in a plain `fedora:45` container or on Windows.

## Not proven yet
- Anything with the real `clamscan`, KDE or systemd. So far only the stand-in tests ran, on Windows.
- Idle start and stop on Plasma. KWin and swayidle both support the same idle protocol in their source.
- The windows, the progress bar and its Cancel button (`kdialog` and `qdbus-qt6`), and the right-click entry.
- Memory and time on the 8 GB laptop.
- A real EICAR check needs the full threat list, so do it on the laptop.

## Not built yet
Marks on downloads in Files and the browser, blocking a dangerous file from opening, a proper window in our look.