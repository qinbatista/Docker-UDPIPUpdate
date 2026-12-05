import logging
import os
import subprocess
import sys
import time
from logging.handlers import RotatingFileHandler


def build_curl_command():
    endpoint = os.environ.get("AWS_LAMBDA")
    curl_config = os.environ.get("AWS_DDNS_CURL_CONFIG")
    if bool(endpoint) == bool(curl_config):
        raise ValueError("Set exactly one of AWS_LAMBDA and AWS_DDNS_CURL_CONFIG.")

    command = ["curl", "--disable"]
    command.extend(["--url", endpoint] if endpoint else ["--config", curl_config])
    method = os.environ.get("AWS_DDNS_HTTP_METHOD")
    if method:
        command.extend(["--request", method])
    command.extend(["--ipv4", "--globoff", "--silent", "--fail", "--proto", "=https", "--connect-timeout", "8", "--max-time", "25"])
    command.extend(["--max-filesize", "65536", "--write-out", "\n%{http_code}"])
    return command


def report_once(command):
    result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", check=False)
    response, separator, status = result.stdout.rpartition("\n")
    if result.returncode or not separator or not status.startswith("2"):
        logging.warning("DDNS request failed (HTTP %s, curl exit %d)", status if status.isdecimal() else "000", result.returncode)
        return False

    if "DNS record updated successfully!" in response:
        logging.info("DDNS request succeeded (HTTP %s). DNS record updated successfully!", status)
    else:
        logging.info("DDNS request succeeded (HTTP %s).", status)
    return True


def main():
    try:
        command = build_curl_command()
        interval = int(os.environ.get("AWS_DDNS_INTERVAL_SECONDS", "3600"))
        if interval < 1:
            raise ValueError("AWS_DDNS_INTERVAL_SECONDS must be positive.")
    except ValueError as error:
        sys.exit(f"DDNS configuration error: {error}")

    handlers = [logging.StreamHandler()]
    log_file = os.environ.get("AWS_DDNS_LOG_FILE")
    if log_file:
        handlers.append(RotatingFileHandler(log_file, maxBytes=128 * 1024, backupCount=1, encoding="utf-8", delay=True))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers)

    if sys.argv[1:] == ["--once"]:
        return 0 if report_once(command) else 1

    align_interval = os.environ.get("AWS_DDNS_ALIGN_INTERVAL", "1") == "1"
    while True:
        report_once(command)
        time.sleep(interval - time.time() % interval if align_interval else interval)


if __name__ == "__main__":
    sys.exit(main())
