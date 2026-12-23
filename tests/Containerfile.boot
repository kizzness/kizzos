# Test-only copy of the image with a throwaway user that logs in by itself. Never uploaded.
ARG IMAGE
FROM ${IMAGE}
RUN useradd -m -G wheel tester && \
    mkdir -p /etc/sddm.conf.d /etc/plasmalogin.conf.d /var/lib/plasma-setup && \
    printf '[Autologin]\nUser=tester\nSession=plasma\nRelogin=false\n' | \
      tee /etc/sddm.conf.d/zz-test.conf /etc/plasmalogin.conf.d/zz-test.conf >> /etc/plasmalogin.conf && \
    systemctl disable plasma-setup.service && systemctl mask plasma-setup.service
COPY report.sh /usr/libexec/kizz-test-report
COPY report.service /usr/lib/systemd/system/kizz-test-report.service
RUN chmod 0755 /usr/libexec/kizz-test-report && systemctl enable kizz-test-report.service
