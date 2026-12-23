# Test-only copy of the image with a throwaway user that logs in by itself. Never uploaded.
ARG IMAGE
FROM ${IMAGE}
COPY test-user.sh /tmp/test-user.sh
RUN bash /tmp/test-user.sh && rm /tmp/test-user.sh
# A password for the lock and login screens, and a way to log out by name
RUN echo tester:kizz | chpasswd && \
    printf '#!/bin/sh\nexec busctl --user call org.kde.Shutdown /Shutdown org.kde.Shutdown logout\n' > /usr/bin/kizz-test-leave && chmod 0755 /usr/bin/kizz-test-leave
COPY report.sh /usr/libexec/kizz-test-report
COPY report.service /usr/lib/systemd/system/kizz-test-report.service
RUN chmod 0755 /usr/libexec/kizz-test-report && systemctl enable kizz-test-report.service
