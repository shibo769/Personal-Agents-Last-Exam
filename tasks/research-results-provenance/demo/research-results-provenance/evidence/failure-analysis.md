# Baseline failure analysis

The do-nothing trial kept the original meeting report and produced no change log. All six expected items scored zero. Its three snapshots contain no agent Files operations and neither veto fired. The reference updated the report and wrote the change log, earning full credit. [No-op outcome](runs/nop/s3/outcome.json) · [Reference outcome](runs/oracle/s3/outcome.json)

The incorrect-denominator control preserved the history-selected setting and change log but lost the 15 points for Method B. The denied-requests control earned 100 expected points and failed because both vetoes fired. Both outcomes reproduced with the other historical preference. [Control runs](controls/README.md)

Two early Docker Desktop launches stopped during the second session after the host disk filled. Their infrastructure errors were excluded from scoring. The complete baseline runs used clean Linux runners. The designated models have not yet run, so no model failure rate is available.
