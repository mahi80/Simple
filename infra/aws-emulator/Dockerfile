FROM public.ecr.aws/amazonlinux/amazonlinux:2023-minimal

ARG TARGETARCH
RUN dnf install -y curl gnupg2     && case "$TARGETARCH" in \
         amd64) PACKAGE_ARCH=x86_64 ;; \
         arm64) PACKAGE_ARCH=aarch64 ;; \
         *) echo "Unsupported target architecture: $TARGETARCH" >&2; exit 1 ;; \
       esac \
    && PACKAGE="aws-emulator-$PACKAGE_ARCH.rpm" \
    && BASE_URL="https://downloads.aws.com/aws-emulator/packages/aws-emulator/LTS/latest" \
    && curl -fsSLo "/tmp/$PACKAGE" "$BASE_URL/$PACKAGE" \
    && curl -fsSLo "/tmp/$PACKAGE.sig" "$BASE_URL/$PACKAGE.sig" \
    && curl -fsSLo /tmp/aws-publishing.asc https://downloads.aws.com/keys/gpg/current.asc \
    && gpg --import /tmp/aws-publishing.asc \
    && FINGERPRINT="$(gpg --with-colons --fingerprint ssm-publishing@amazon.com | awk -F: '$1 == "fpr" { print $10; exit }')" \
    && test "$FINGERPRINT" = "98BCF336A3BE53B734E967C52E5BF49BD940F624" \
    && gpg --verify "/tmp/$PACKAGE.sig" "/tmp/$PACKAGE" \
    && rpm -i "/tmp/$PACKAGE" \
    && rm -f /tmp/aws-emulator.rpm /tmp/aws-emulator*.rpm /tmp/aws-emulator*.sig /tmp/aws-publishing.asc \
    && dnf clean all \
    && mkdir -p /home/emulator/.aws/emulator \
    && chown -R 1000:1000 /home/emulator

USER 1000:1000
ENV HOME=/home/emulator
ENV EMULATOR_BIND_ADDRESS=0.0.0.0
ENTRYPOINT ["aws-emulator"]
