# Repository ownership

`Client` owns the UDP sender, `Server` owns the UDP receiver, and `Report` owns direct Lambda reporting. The GitHub workflow publishes `aws-ddns-client`, `aws-ddns-server`, and `aws-ddns-report` for the same commit. Report keys, AWS Lambda endpoints, and machine-specific settings belong in each host's private runtime configuration.
