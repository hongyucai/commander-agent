FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY commander ./commander
RUN pip install --no-cache-dir .

RUN useradd --create-home --shell /usr/sbin/nologin commander
USER commander

ENTRYPOINT ["commander"]
CMD ["demo", "--scenario", "market", "--no-push"]
