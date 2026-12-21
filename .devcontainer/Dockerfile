# Image tags are indicative (spec section 2); run `ffmpeg -version` after the first build.
FROM mcr.microsoft.com/devcontainers/base:bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
      ffmpeg espeak-ng libsndfile1 git curl ca-certificates \
      fonts-noto-core fonts-noto-cjk fonts-noto-color-emoji fonts-dejavu-core fonts-liberation fontconfig \
    && rm -rf /var/lib/apt/lists/* && fc-cache -f

# uv (pinned)
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /usr/local/bin/

# Node LTS for agent CLIs and Playwright
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends nodejs && rm -rf /var/lib/apt/lists/*

# Playwright browser + its system libraries, in a shared path
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN npx --yes playwright install --with-deps chromium && chmod -R a+rx /ms-playwright

USER vscode
RUN uv python install 3.12
