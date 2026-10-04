FROM node:24-alpine AS frontend
WORKDIR /frontend
COPY tracker/package.json tracker/package-lock.json ./
RUN npm ci
COPY tracker/public ./public
COPY tracker/src ./src
COPY tracker/tailwind.config.js ./tailwind.config.js
COPY tracker/tsconfig.json ./tsconfig.json
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/app/data/tracker.db \
    ASSET_DIR=/app/models \
    FRONTEND_DIR=/app/static
WORKDIR /app
COPY requirements.txt .
# Keep the matching PyTorch/TorchVision pair with Python 3.12 ARM64 wheels.
RUN pip install --no-cache-dir torch==2.9.1 torchvision==0.24.1 \
        --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt \
    && pip uninstall -y opencv-python \
    && pip install --no-cache-dir --force-reinstall --no-deps opencv-python-headless==4.12.0.88
RUN pip install --no-cache-dir wsproto==1.2.0 shapely==2.1.2
COPY src ./src
COPY models/detection ./models/detection
COPY models/tracking ./models/tracking
COPY --from=frontend /frontend/build ./static
RUN mkdir -p /app/data /app/photo /app/log /app/backup
EXPOSE 8000
CMD ["uvicorn", "main:app", "--app-dir", "/app/src", "--host", "0.0.0.0", "--port", "8000"]
