ARG PYTHON_BASE=python:3.12-slim
FROM ${PYTHON_BASE}
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=npc_source behavior.py control.py farm_policy.ag /app/npc/
COPY --from=npc_source vendor /app/npc/vendor
COPY main.py .
COPY static ./static
COPY --from=portraits resident-48-*-down-0.png ./static/portraits/
USER 10001
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
