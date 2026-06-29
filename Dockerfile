# Small, production-ready image for the alarmclock CLI.
FROM python:3.12-slim

# Don't write .pyc files; flush stdout/stderr (so ring messages appear immediately).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # Persist alarms on a mounted volume by default.
    ALARMCLOCK_DATA_FILE=/data/alarms.json

WORKDIR /app

# Install the package. README.md is required because pyproject references it.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . \
    && mkdir -p /data

# Run as a non-root user.
RUN useradd --create-home app && chown -R app /data
USER app

VOLUME ["/data"]

ENTRYPOINT ["alarmclock"]
CMD ["--help"]
