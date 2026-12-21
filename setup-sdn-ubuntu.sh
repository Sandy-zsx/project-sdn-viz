#!/usr/bin/env bash
set -euo pipefail
source /etc/os-release
[[ "$ID:$VERSION_ID" == ubuntu:22.04 ]] || { echo 'Requires Ubuntu 22.04'; exit 1; }
sudo apt-get update
sudo apt-get install -y mininet openvswitch-switch iperf python3-venv python3-dev build-essential
v=/opt/ryu-venv
if [[ ! -e "$v" ]]; then sudo python3 -m venv "$v"; fi
sudo "$v/bin/python" -m pip install 'pip<24.1' 'setuptools==57.5.0' 'wheel<0.42'
sudo "$v/bin/python" -m pip install --no-build-isolation 'ryu==4.34' 'eventlet==0.30.2' 'dnspython==1.16.0' 'oslo.config<9' 'oslo.i18n<6'
site="$v/lib/python3.10/site-packages"
sudo sed -i 's/socket_timeout = eventlet.timeout.wrap_is_timeout(socket.timeout)/socket_timeout = socket.timeout/' "$site/eventlet/greenio/base.py"
sudo sed -i 's/_original_pyio.open\>/\0.__func__/g; s/.__func__.__func__/.__func__/g' "$site/eventlet/greenio/py3.py"
echo 'import os; os.environ.setdefault("EVENTLET_NO_GREENDNS", "yes")' | sudo tee "$site/ryu_compat.pth" >/dev/null
"$v/bin/python" -m pip check
"$v/bin/ryu-manager" --version
mn --version
sudo service openvswitch-switch start
sudo ovs-vsctl show
sudo mn --controller none --switch ovs,failMode=standalone --topo single,2 --test pingall
