# Channel RTL

Both Verilog files are unmodified imports from 2AMLogic/gf180-tmds-tx at
`88355642da7f81456837d66e126772418f4397b6`. Their paths in that repository
match their paths here. The upstream file headers are retained and refer to
GF180 design records. The upstream Apache License 2.0 is identical to this
repository's license. [Pinned source](https://github.com/2AMLogic/gf180-tmds-tx/tree/88355642da7f81456837d66e126772418f4397b6/rtl)
· [License](../LICENSE)

Run `sha256sum -c rtl/SHA256SUMS` from the repository root to verify both
files offline. The channel simulation connects the encoder's four-stage
pipeline to the serializer's two-bit output. [Regression](../verification/README.md)
