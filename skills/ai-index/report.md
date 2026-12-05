# Direct AWS Lambda reporter

`Report/AWSDDNSReport.py` runs an IPv4 HTTPS request through curl and logs its outcome without exposing the endpoint or response body. Its command builder accepts a private endpoint or an existing private curl configuration. The main loop reports on startup and at the start of each hour by default. `--once` sends one request and exits with its result.

The `aws-ddns-report` image owns the executable. The host owns the endpoint, HTTP method, schedule, and optional rotating log path. See the [direct reporter deployment guide](../../README.md#start-a-direct-reporter).
