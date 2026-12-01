FROM python:3.11-slim
WORKDIR /srv/promotion
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY app ./app
COPY examples ./examples
COPY data/sales/source-registry.json data/sales/reference-facts.json ./data/sales/
COPY data/sales/starter-v1/inputs/shop.json data/sales/starter-v1/inputs/catalog.json data/sales/starter-v1/inputs/customers.json data/sales/starter-v1/inputs/shipping.json data/sales/starter-v1/inputs/promotions.json data/sales/starter-v1/inputs/historical-orders.json data/sales/starter-v1/inputs/conversations.json ./data/sales/starter-v1/inputs/
COPY data/sales/scenarios-v1/inputs/catalog.json data/sales/scenarios-v1/inputs/customers.json data/sales/scenarios-v1/inputs/historical-orders.json data/sales/scenarios-v1/inputs/shipping.json data/sales/scenarios-v1/inputs/promotions.json data/sales/scenarios-v1/inputs/scenarios.json ./data/sales/scenarios-v1/inputs/
RUN useradd --create-home --uid 10001 promotion && mkdir /state && chown promotion:promotion /state
ENV PROMOTION_DB=/state/promotion.sqlite3
ENV PROMOTION_LEDGER_DB=/state/promotion.sqlite3
VOLUME ["/state"]
EXPOSE 8000
USER promotion
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready',timeout=3)"
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log", "--no-proxy-headers", "--timeout-keep-alive", "5", "--limit-concurrency", "32"]
