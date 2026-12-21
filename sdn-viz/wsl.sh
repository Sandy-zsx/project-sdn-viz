#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [[ ${1:-} == stop ]]; then
  systemctl stop viz-web viz-agent viz-ryu viz-p4 viz-fusion
  exit
fi
export P3_ROOT=$(realpath ../project3)
spec="$PWD/run/wsl-grid.json"
mkdir -p run
if [[ ! -f "$spec" ]]; then cp topology_specs/p3_grid4x4.json "$spec"; fi
service openvswitch-switch start
if ! systemctl is-active --quiet viz-agent; then
  for i in {1..16}; do
    [[ $(ovs-vsctl --if-exists get Bridge "s$i" external_ids:sdnviz 2>/dev/null) == *wsl-grid* ]] || continue
    ovs-vsctl --if-exists del-br "s$i"
    for j in {1..5}; do ip link del "s$i-eth$j" 2>/dev/null || true; done
  done
fi
start() {
  unit=$1
  shift
  systemctl is-active --quiet "$unit" || systemd-run --collect --unit="$unit" --working-directory="$PWD" --setenv="P3_ROOT=$P3_ROOT" --setenv="P3_TRACE_DIR=$P3_ROOT/results/traces" --setenv="SDNVIZ_SPEC=$spec" "$@"
}
start viz-p4 --uid=nobody /opt/p4-venv/bin/python "$P3_ROOT/../project4/server.py"
start viz-fusion /opt/p4-venv/bin/python "$P3_ROOT/../project4/fusion_worker.py"
start viz-ryu --setenv=P4_PIPELINE=1 --uid=nobody /opt/ryu-venv/bin/ryu-manager --wsapi-host 127.0.0.1 --ofp-listen-host 127.0.0.1 --observe-links ryu.app.ofctl_rest "$P3_ROOT/ryu_app/project3_controller.py"
start viz-agent /usr/bin/python3 mininet_agent.py --no-cli --spec "$spec" --controller-port 6653
start viz-web --uid=nobody /opt/sdn-viz/bin/python app.py --host 127.0.0.1 --port 8000
for i in {1..60}; do
  if curl -fsS localhost:8080/api/health 2>/dev/null | grep -Eq '"ready": *true'; then
    curl -fsS -H 'Content-Type: application/json' -d '{"duration":6}' localhost:9000/pingall || continue
    for i in {1..16}; do ovs-vsctl --if-exists set Bridge "s$i" external_ids:sdnviz=wsl-grid; done
    echo "http://127.0.0.1:8000/"
    while systemctl is-active --quiet viz-web; do sleep 5; done
    exit
  fi
  sleep 1
done
exit 1
