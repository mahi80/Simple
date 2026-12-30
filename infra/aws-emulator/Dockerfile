FROM public.ecr.aws/amazonlinux/amazonlinux:2023-minimal

RUN dnf install -y curl     && curl -fsSL "https://downloads.aws.com/aws-emulator/packages/aws-emulator/LTS/latest/aws-emulator-$(uname -m).rpm"        -o /tmp/aws-emulator.rpm     && rpm -i /tmp/aws-emulator.rpm     && rm -f /tmp/aws-emulator.rpm     && dnf clean all     && mkdir -p /home/emulator/.aws/emulator     && chown -R 1000:1000 /home/emulator

USER 1000:1000
ENV HOME=/home/emulator
ENV EMULATOR_BIND_ADDRESS=0.0.0.0
ENTRYPOINT ["aws-emulator"]
