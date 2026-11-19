set -euo pipefail
cd out/review-visual
source ~/opp-venv/bin/activate
g++ -shared -fPIC -o capture.so capture.cc $(pkg-config --cflags --libs Qt6Widgets)
mkdir -p qtenv
opp_env run omnetpp-6.5.0 -c '
cd simulations
QT_QPA_PLATFORM=offscreen REVIEW_CAPTURE=../qtenv/K1 LD_PRELOAD=../capture.so timeout 12s ../src/stp_dbg \
    -u Qtenv -n .:../src -c K1 -r 0 -Xev=52 \
    --record-eventlog=true --result-dir=../qtenv --eventlog-file=../qtenv/K1.elog > ../qtenv/K1.log 2>&1
'
