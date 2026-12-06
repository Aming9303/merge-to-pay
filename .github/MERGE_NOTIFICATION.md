# Merge notification

`workflows/merge-to-pay.yml` sends one JSON request after a pull request is
merged. It uses no checkout, token or repository permissions. Repository and
number enter the shell through environment variables, not expression expansion
inside executable shell text. PR titles and descriptions are not used.

The job prints JSON-escaped `decision` and `reason` fields. HTTP errors, invalid
JSON, missing fields and an agent `ERROR` fail the job. A `DECLINE` is reported
without claiming payment. There is intentionally no automatic retry: submitting
again may perform proof work, and a notification is not payment confirmation.

To run the local fixture checks, install Python 3, PyYAML, bash, curl and jq:

```sh
python -m pip install PyYAML==6.0.3
python apps/merge-to-pay/test/merge-workflow.test.py
```

These tests parse the workflow and execute its actual shell, replacing only the
fixed agent URL with a loopback HTTP server. They never call the live agent or
send a transaction. The default Node test command does not discover this Python
test; run the command above explicitly. Hosted GitHub event delivery and actual
proof/payment are not established by fixture tests.
