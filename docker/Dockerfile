FROM --platform=linux/amd64 ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    QNX_SDP_ROOT=/opt/qnx800

# Install host build tools, QEMU for QNX x86_64 validation, SSH/SCP, and Python 3.
# Note: QNX SDP 8.0 is proprietary and must NOT be baked into this image.
# Mount your licensed SDP directory at runtime, e.g.:
#   docker run --rm -it -v /path/to/qnx800:/opt/qnx800:ro portwright:latest
RUN apt-get update && apt-get install -y --no-install-recommends \
    autoconf \
    automake \
    build-essential \
    ca-certificates \
    cmake \
    curl \
    git \
    libtool \
    make \
    meson \
    ninja-build \
    openssh-client \
    pkg-config \
    python3 \
    python3-pip \
    python3-venv \
    qemu-system-x86 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY rules ./rules
COPY toolchains ./toolchains
COPY targets ./targets

RUN python3 -m venv /opt/portwright-venv \
    && /opt/portwright-venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/portwright-venv/bin/pip install --no-cache-dir -e ".[dev]"

ENV PATH="/opt/portwright-venv/bin:${PATH}"

# Helper entrypoint hint: users source /opt/qnx800/qnxsdp-env.sh when SDP is mounted.
CMD ["/bin/bash"]
