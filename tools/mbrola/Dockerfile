FROM debian:trixie-slim
RUN sed -i 's/^Components: main$/Components: main contrib non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources && apt-get update -qq && apt-get install -y -qq --no-install-recommends espeak-ng mbrola mbrola-cz1 mbrola-cz2 >/dev/null && rm -rf /var/lib/apt/lists/*
