param(
    [ValidateSet("all", "unit", "integration")]
    [string]$Suite = "all"
)

$ErrorActionPreference = "Stop"

switch ($Suite) {
    "unit" {
        python -m pytest -q -m "not integration"
    }
    "integration" {
        python -m pytest -q -m "integration"
    }
    default {
        python -m compileall tradbot tests
        python -m pytest -q
    }
}
