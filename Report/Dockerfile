FROM python:3.13-alpine

RUN apk add --no-cache curl
WORKDIR /app
COPY AWSDDNSReport.py ./
ENTRYPOINT ["python3", "-u", "/app/AWSDDNSReport.py"]
