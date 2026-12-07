# syntax=docker/dockerfile:1
#
# KernelScope in containers. Two images from one file:
#   backend   FastAPI backend plus the experiment programs. They share one image
#             (and one container) because the backend can only see processes in
#             its own PID namespace.
#   frontend  the built dashboard, served by nginx.
#
# Use docker compose (docker-compose.yml) rather than building by hand: it adds
# the SYS_PTRACE capability that strace and gdb need.

# ---- experiments: compile the C test programs on the same base as the runtime ----
FROM python:3.12-slim AS experiments
RUN apt-get update \
 && apt-get install -y --no-install-recommends gcc libc6-dev \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY experiments/ experiments/
RUN bash experiments/build.sh

# ---- backend ----
FROM python:3.12-slim AS backend
# strace: system-call tracing. gdb: optional stack traces. procps: pmap and ps.
RUN apt-get update \
 && apt-get install -y --no-install-recommends strace gdb procps \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app backend/app
COPY --from=experiments /src/experiments/bin experiments/bin
# so `docker compose exec backend cpu_hog` finds the experiment programs
ENV PATH="/app/experiments/bin:${PATH}" \
    PYTHONUNBUFFERED=1
# kernelscope.db is created in the working directory; /data is a volume, so
# investigation history survives container restarts
WORKDIR /data
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
CMD ["uvicorn", "app.main:app", "--app-dir", "/app/backend", "--host", "0.0.0.0", "--port", "8000"]

# ---- frontend: build with node, serve with nginx ----
FROM node:22-slim AS frontend-build
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM nginx:1.27-alpine AS frontend
COPY --from=frontend-build /src/frontend/dist /usr/share/nginx/html
EXPOSE 80
