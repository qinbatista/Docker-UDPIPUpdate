# Repository ownership

`Client` owns the reporter and `Server` owns the receiver. The GitHub image workflow publishes the tested client index and builds the receiver image when its source changes. Client endpoints and report keys belong in the runtime. DNS provider credentials belong with the receiver's private deployment.
