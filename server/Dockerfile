FROM alpine:3.20

RUN mkdir /config /server

COPY alexa.py /server/alexa.py
COPY server.py /server/server.py
COPY requirements.txt /server/requirements.txt

ENV ASL_CONFIG_PATH="/config"
ENV CHROME_DRIVER="/usr/bin/chromedriver"

RUN apk add --no-cache \
    ca-certificates \
    chromium \
    chromium-chromedriver \
    python3 \
    py3-pip \
    && pip3 install --break-system-packages --no-cache-dir -r /server/requirements.txt \
    && rm /server/requirements.txt

EXPOSE 4000

ENTRYPOINT ["python3", "/server/server.py"]
