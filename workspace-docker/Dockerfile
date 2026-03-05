FROM ubuntu:24.04

# Install minimal tools for task execution
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    curl \
    wget \
    git \
    vim \
    && rm -rf /var/lib/apt/lists/*

# Create workspace directory
RUN mkdir -p /workspace
WORKDIR /workspace

# Non-root user for security
RUN useradd -m -s /bin/bash aiuser
USER aiuser

CMD ["/bin/bash"]
