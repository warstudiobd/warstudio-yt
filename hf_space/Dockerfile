# WarStudio Blender Renderer — Hugging Face Space image.
#
# Blender is installed from the official tarball rather than apt: Ubuntu 22.04
# ships a 3.x build, and BLENDER_EEVEE_NEXT only exists from Blender 4.2 on.
# The apt package would make the default engine in app.py fail outright.

FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# ── System packages ────────────────────────────────────────────────────────
# The long lib list is Blender's own runtime dependency set. It needs X11 and
# GL libraries even when rendering headless, because the binary links them at
# startup regardless of whether a display exists.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        xz-utils \
        git \
        ffmpeg \
        python3 \
        python3-pip \
        libx11-6 \
        libxi6 \
        libxrender1 \
        libxfixes3 \
        libxext6 \
        libxkbcommon0 \
        libxcomposite1 \
        libxdamage1 \
        libxrandr2 \
        libxcursor1 \
        libxxf86vm1 \
        libgl1 \
        libglx-mesa0 \
        libegl1 \
        libgles2 \
        libsm6 \
        libice6 \
        libfontconfig1 \
        libfreetype6 \
        libgomp1 \
        libstdc++6 \
        libgcc-s1 \
        libnss3 \
        libdbus-1-3 \
    && rm -rf /var/lib/apt/lists/*

# ── Blender ────────────────────────────────────────────────────────────────
# Several versions are tried in order so a single retired release URL does not
# break the build. Override with --build-arg BLENDER_VERSIONS="4.4.0" to pin.
ARG BLENDER_VERSIONS="4.2.11 4.2.3 4.2.0"

RUN set -eux; \
    mkdir -p /opt; \
    installed=""; \
    for version in ${BLENDER_VERSIONS}; do \
        major="$(echo "${version}" | cut -d. -f1-2)"; \
        url="https://download.blender.org/release/Blender${major}/blender-${version}-linux-x64.tar.xz"; \
        echo "Trying ${url}"; \
        if curl -fsSL --retry 3 --retry-delay 2 -o /tmp/blender.tar.xz "${url}"; then \
            tar -xJf /tmp/blender.tar.xz -C /opt; \
            rm -f /tmp/blender.tar.xz; \
            installed="${version}"; \
            break; \
        fi; \
        echo "  unavailable, trying the next version"; \
    done; \
    if [ -z "${installed}" ]; then \
        echo "ERROR: no Blender release could be downloaded" >&2; \
        exit 1; \
    fi; \
    blender_dir="$(find /opt -maxdepth 1 -type d -name 'blender-*-linux-x64' | head -n1)"; \
    ln -sf "${blender_dir}/blender" /usr/local/bin/blender; \
    # Fail the build now rather than at first request if the binary cannot run.
    blender --version | head -n1

# ── Python dependencies ────────────────────────────────────────────────────
RUN pip3 install --no-cache-dir --upgrade pip \
    && pip3 install --no-cache-dir fastapi uvicorn pydantic

# ── Reference material (optional, not a runtime dependency) ────────────────
# Kept because the skill scripts are useful reading when extending the scene
# presets in app.py. Nothing here is imported or executed: these are markdown
# instruction files and scripts meant to be driven by an interactive AI agent
# with a GUI Blender open, which does not exist in this container.
# A clone failure must not break the image.
RUN git clone --depth 1 https://github.com/mromidev/claude-blender-skills.git /opt/claude-blender-skills \
    || echo "WARNING: claude-blender-skills could not be cloned; continuing without it"

# ── Runtime user ───────────────────────────────────────────────────────────
# HF Spaces runs containers as uid 1000. Blender needs a writable HOME for its
# config and crash logs.
RUN useradd --create-home --uid 1000 user
ENV HOME=/home/user \
    BLENDER_USER_CONFIG=/home/user/.config/blender \
    BLENDER_USER_SCRIPTS=/home/user/.config/blender/scripts

WORKDIR /app
COPY --chown=user:user app.py /app/app.py

USER user

EXPOSE 7860

# 7860 is what README.md declares as app_port.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
