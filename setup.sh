#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo "Cách dùng"
    echo "  bash setup.sh          Cài môi trường, chạy K1–K10, dựng CSV, biểu đồ và PDF"
    echo "  bash setup.sh K3       Build và mở K3 trong Qtenv"
    echo "  Chọn K1, K2, K3, K4, K5, K6, K7_STP hoặc K7_RSTP."
}

if (( $# > 1 )); then
    usage >&2
    exit 2
fi
config=${1:-}
case "$config" in
    -h|--help) usage; exit 0 ;;
    ""|K1|K2|K3|K4|K5|K6|K7_STP|K7_RSTP) ;;
    *) usage >&2; exit 2 ;;
esac

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
project_dir=$(pwd -P)
install_dir="$HOME/.local/share/et4230-stp"
omnetpp=omnetpp-6.5.0

workspace="$project_dir"
while [[ ! -d "$workspace/.opp_env_workspace" && "$workspace" != / ]]; do
    workspace=$(dirname -- "$workspace")
done
if [[ "$workspace" == / && ! -d /.opp_env_workspace ]]; then
    workspace="$install_dir/workspace"
fi

if [[ ! -f "$workspace/.opp_env_workspace/.nixless" ]] && ! command -v nix >/dev/null; then
    echo "Cài Nix trong Linux/WSL2 rồi mở lại terminal Bash và chạy setup.sh." >&2
    echo "Hướng dẫn: https://github.com/omnetpp/opp_env/blob/main/INSTALL.md" >&2
    exit 1
fi

if command -v opp_env >/dev/null; then
    opp_env_cmd=$(command -v opp_env)
elif [[ -x "$HOME/opp-venv/bin/opp_env" ]]; then
    opp_env_cmd="$HOME/opp-venv/bin/opp_env"
elif [[ -x "$HOME/.local/bin/opp_env" ]]; then
    opp_env_cmd="$HOME/.local/bin/opp_env"
else
    venv="$install_dir/opp-venv"
    opp_env_cmd="$venv/bin/opp_env"
    if [[ ! -x "$opp_env_cmd" ]]; then
        mkdir -p -- "$install_dir"
        if ! python3 -m venv "$venv"; then
            echo "Cần Python 3 và venv. Trên Ubuntu: sudo apt install python3-venv" >&2
            exit 1
        fi
        "$venv/bin/python" -m pip install opp-env
    fi
fi

if [[ ! -d "$workspace/.opp_env_workspace" ]]; then
    mkdir -p -- "$workspace"
    "$opp_env_cmd" init -w "$workspace"
fi
if [[ ! -e "$workspace/$omnetpp/lib/liboppsim_dbg.so" ]]; then
    "$opp_env_cmd" install -w "$workspace" "$omnetpp"
fi

if [[ -n "$config" ]]; then
    exec "$opp_env_cmd" run -w "$workspace" "$omnetpp" -c "
        make MODE=debug &&
        cd simulations &&
        exec ../src/stp_dbg -u Qtenv -n .:../src -c $config -r 0
    "
fi

exec "$opp_env_cmd" run -w "$workspace" "$omnetpp" -c '
set -eu
python3 -m pip install -r requirements.txt
bash scripts/run_suite.sh
run_dir=$(printf "%s\n" out/runs/* | sort | tail -n 1)
python3 simulations/check_stp.py "$run_dir" > "$run_dir/check-stp.txt"
python3 scripts/extract_metrics.py "$run_dir"
python3 scripts/check_results.py "$run_dir"
python3 scripts/plot_results.py "$run_dir"
python3 report/build_results_report.py --run-dir "$run_dir"
cat "$run_dir/check-stp.txt"
echo "CSV: results/summary.csv"
echo "Biểu đồ: plots/"
echo "PDF: report/Giai_thich_ket_qua_ET4230_De05.pdf"
'
