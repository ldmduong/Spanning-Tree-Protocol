#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
project_dir=$(pwd -P)
run_id=$(date -u +%Y%m%dT%H%M%SZ)
run_dir="$project_dir/out/runs/$run_id"
make MODE=debug
binary="$project_dir/src/stp_dbg"

if [[ ! -x "$binary" && -x "$binary.exe" ]]; then
    binary="$binary.exe"
fi
if [[ ! -x "$binary" ]]; then
    echo "Build the project first with: make MODE=debug" >&2
    exit 1
fi

mkdir -p "$run_dir"
cd "$project_dir/simulations"

run_one() {
    local config=$1
    local name=$2
    shift 2
    local dir="$run_dir/$name"
    mkdir -p "$dir"
    echo "Running $name"
    "$binary" -u Cmdenv -n .:../src -c "$config" "$@" --cmdenv-express-mode=false \
        --result-dir="$dir" > "$dir/cmdenv.log" 2>&1
}

for config in K1 K2 K3 K4 K5 K6 K7_STP K7_RSTP K8_CONN_TRANSITION K8_LIGHT K9_MEDIUM K10_HIGH; do
    run_one "$config" "$config"
done

for protocol in STP RSTP; do
    for run in 0 1 2 3 4; do
        run_one "K9_SCALE_$protocol" "K9_SCALE_${protocol}_RUN$run" -r "$run"
    done
done
