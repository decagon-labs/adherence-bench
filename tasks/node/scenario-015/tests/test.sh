#!/bin/bash
set -uo pipefail
mkdir -p /logs/verifier
exec /opt/adherence-bench/.venv/bin/python -m adherence_bench.grading.verify
