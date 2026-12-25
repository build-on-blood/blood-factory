# provenance-stamp

Appends a provenance stamp to a document and checks it later.

Plain-name port of the Blood Grimoire spell "Mark of Blood" (see [../NOTICE](../NOTICE)). Adapted with permission.

Declared caps: `[.Stdio]`.

## Use

```sh
blood build --release --opt 3 -o provenance_stamp
```

Input on stdin:

```text
stamp: <handler>
<body>  |  check
<stamped document>
```

Host: `python3 host/provenance_stamp.py stamp|check|verify`

Measured on Blood 0.0.22: blood test 3/3, release binary 158128 bytes, dual `--release --opt 3` builds byte-identical, sha256 `fb2e55a43ae4cfaf0961ceb7fe2b59f362bfa02f613b34bf98c57fd40d434688`. Full results: [../RECEIPTS.md](../RECEIPTS.md).
