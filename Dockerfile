# The live website, for a host like Render. On a Windows computer use start.bat instead.

FROM node:22-slim AS website
WORKDIR /site
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /zappr/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./
COPY --from=website /site/dist /zappr/frontend/dist
# Train the model now, so the website starts faster.
RUN python -c "from app import ml; ml.get()" && python -m compileall -q app \
    && useradd --create-home zappr && chown -R zappr /zappr/backend
USER zappr
# Anyone may open a demo shop. Each visitor gets a separate copy.
ENV PUBLIC_DEMO=1 DEMO_LOGIN=0 PYTHONUNBUFFERED=1
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --log-level warning --no-proxy-headers"]
