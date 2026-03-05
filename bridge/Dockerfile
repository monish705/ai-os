FROM ubuntu:24.04

# Install system tools with limited capabilities
RUN apt-get update && apt-get install -y \
    systemctl \
    net-tools \
    iproute2 \
    docker.io \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /bridge

CMD ["/bin/bash"]
