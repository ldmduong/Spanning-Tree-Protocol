set -eu
cd simulations
for c in K1 K2 K3 K4 K5 K6 K7_STP K7_RSTP; do
    d=../out/check-display/$c
    mkdir -p "$d"
    ../src/stp_dbg -u Cmdenv -n .:../src -c "$c" --cmdenv-express-mode=false --result-dir="$d" > "$d/cmdenv.log" 2>&1
done
python3 check_stp.py ../out/check-display
