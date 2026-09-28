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
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY web_api/requirements.txt .
# Keep the matching PyTorch/TorchVision pair with Python 3.12 ARM64 wheels.
RUN pip install --no-cache-dir torch==2.9.1 torchvision==0.24.1 \
        --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt \
    && pip uninstall -y opencv-python \
    && pip install --no-cache-dir --force-reinstall --no-deps opencv-python-headless==4.12.0.88
RUN pip install --no-cache-dir wsproto==1.2.0 shapely==2.1.2
COPY web_api/main.py .
COPY image_processing/*.py ./
COPY persistence ./persistence
COPY image_processing/matrix ./matrix
COPY image_processing/models ./models
COPY image_processing/tracker ./tracker
COPY --from=frontend /frontend/build ./static
RUN mkdir -p /app/data /app/photo /app/log /app/backup
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
