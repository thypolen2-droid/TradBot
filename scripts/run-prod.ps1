param(
    [int]$Port = 8000,
    [string]$HostAddress = "127.0.0.1"
)

$ErrorActionPreference = "Stop"

python -m tradbot.cli init-db
python -m uvicorn tradbot.api.app:create_app --factory --host $HostAddress --port $Port
