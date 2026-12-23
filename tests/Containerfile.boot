# Test-only copy of the image with a throwaway user that logs in by itself. Never uploaded.
ARG IMAGE
FROM ${IMAGE}
COPY test-user.sh /tmp/test-user.sh
RUN bash /tmp/test-user.sh && rm /tmp/test-user.sh
# A password for the lock and login screens, and a way to log out by name
RUN echo tester:kizz | chpasswd && \
    printf '#!/bin/sh\nexec busctl --user call org.kde.Shutdown /Shutdown org.kde.Shutdown logout\n' > /usr/bin/kizz-test-leave && chmod 0755 /usr/bin/kizz-test-leave
# Puts a copy of our Start menu with a mistake in it into the user's own folder, which Plasma reads first
RUN printf '#!/bin/sh\nset -e\nd=$HOME/.local/share/plasma/plasmoids\nmkdir -p "$d"\ncp -r /usr/share/plasma/plasmoids/org.kizzos.start "$d/"\necho "this is a mistake {" >> "$d/org.kizzos.start/contents/ui/main.qml"\n' \
    > /usr/bin/kizz-test-break-start && chmod 0755 /usr/bin/kizz-test-break-start
# A service of the user that fails, so the health card has something to say
RUN printf '#!/bin/sh\nexec systemd-run --user --unit=bluetooth --description="Bluetooth service" --service-type=oneshot /usr/bin/false\n' > /usr/bin/kizz-test-fail && chmod 0755 /usr/bin/kizz-test-fail
# File History: its test, and one word for each picture
COPY kizz-history/desktop.py /usr/libexec/kizz-test-history
COPY kizz-history/desktop.service /usr/lib/systemd/system/kizz-test-home.service
COPY kizz-history/buttons.service /usr/lib/systemd/system/kizz-test-buttons.service
RUN for word in open window missing; do \
      printf '#!/bin/sh\nexec python3 /usr/libexec/kizz-test-history %s\n' "$word" > "/usr/bin/kizz-test-$word" && chmod 0755 "/usr/bin/kizz-test-$word"; \
    done && systemctl enable kizz-test-home.service
# The Kizz Scan window: test files, and a threat list with one harmless made-up threat
COPY kizz-scan/desktop.py /usr/libexec/kizz-test-scan
COPY kizz-scan/watch.service /usr/lib/systemd/system/kizz-test-scan.service
RUN mkdir /usr/share/kizz-test-scan && \
    printf 'Kizz.Test:0:*:%s\n' "$(printf KIZZ-HARMLESS-TEST-THREAT | od -An -v -tx1 | tr -d ' \n')" > /usr/share/kizz-test-scan/test.ndb && \
    printf '#!/bin/sh\nexec python3 /usr/libexec/kizz-test-scan window\n' > /usr/bin/kizz-test-viruses && chmod 0755 /usr/bin/kizz-test-viruses && \
    printf '#!/bin/sh\nexec python3 /usr/libexec/kizz-test-scan long\n' > /usr/bin/kizz-test-long && chmod 0755 /usr/bin/kizz-test-long
# The Backup window with a pretend USB stick
COPY kizz-backup/watch.sh /usr/libexec/kizz-test-backup
COPY kizz-backup/watch.service /usr/lib/systemd/system/kizz-test-backup.service
COPY kizz-backup/stick.sh /usr/bin/kizz-test-stick
RUN chmod 0755 /usr/bin/kizz-test-stick
# The lock and sign-in screens: says in the log which one was really shown, and breaks ours when asked
COPY kizz-screens/watch.sh /usr/libexec/kizz-test-screens
COPY kizz-screens/watch.service /usr/lib/systemd/system/kizz-test-screens.service
RUN printf '#!/bin/sh\nexec touch /tmp/kizz-break-screens\n' > /usr/bin/kizz-test-break-screens && chmod 0755 /usr/bin/kizz-test-break-screens
COPY power.sh /usr/libexec/kizz-test-power
COPY report.sh /usr/libexec/kizz-test-report
COPY report.service /usr/lib/systemd/system/kizz-test-report.service
RUN chmod 0755 /usr/libexec/kizz-test-report && systemctl enable kizz-test-report.service
