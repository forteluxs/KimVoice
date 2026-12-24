#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/sdk/python"
exec .venv-mcp/bin/python integrations/mcp_server.py
