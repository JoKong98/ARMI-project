#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

RUN_BUILD=1
RUN_NAMED_POSES=0
POSES=(ready folded straight_reach sweep_left sweep_center_high sweep_right)

usage() {
  cat <<'EOF'
Usage: scripts/hardware-bringup-smoke.sh [options]

Checks the current hardware CAD bring-up model without requiring real hardware.

Options:
  --skip-build          Skip colcon build.
  --named-poses         Launch headless MoveIt and execute representative named poses.
  --poses "a b c"       Override named poses used with --named-poses.
  -h, --help            Show this help.
EOF
}

while (($#)); do
  case "$1" in
    --skip-build)
      RUN_BUILD=0
      shift
      ;;
    --named-poses)
      RUN_NAMED_POSES=1
      shift
      ;;
    --poses)
      if (($# < 2)); then
        echo "Missing value for --poses" >&2
        exit 2
      fi
      # shellcheck disable=SC2206
      POSES=($2)
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

set +u
source /opt/ros/jazzy/setup.bash
if [[ -f install/setup.bash ]]; then
  source install/setup.bash
fi
set -u

tmp_dir="$(mktemp -d)"
cleanup() {
  if [[ -n "${launch_pid:-}" ]] && kill -0 "${launch_pid}" 2>/dev/null; then
    kill -INT -- "-${launch_pid}" 2>/dev/null || kill -INT "${launch_pid}" 2>/dev/null || true
    for _ in {1..20}; do
      if ! kill -0 "${launch_pid}" 2>/dev/null; then
        break
      fi
      sleep 0.25
    done
    if kill -0 "${launch_pid}" 2>/dev/null; then
      kill -TERM -- "-${launch_pid}" 2>/dev/null || kill -TERM "${launch_pid}" 2>/dev/null || true
    fi
    wait "${launch_pid}" 2>/dev/null || true
  fi
  rm -rf "${tmp_dir}"
}
trap cleanup EXIT

echo "== Generate and parse URDF =="
xacro src/parametric_arm_description/urdf/parametric_arm.urdf.xacro > "${tmp_dir}/description.urdf"
check_urdf "${tmp_dir}/description.urdf" >/dev/null
xacro src/parametric_arm_moveit_config/config/parametric_arm.urdf.xacro > "${tmp_dir}/moveit.urdf"
check_urdf "${tmp_dir}/moveit.urdf" >/dev/null

echo "== Validate SRDF link references and group-state joint limits =="
python3 - "${tmp_dir}/moveit.urdf" src/parametric_arm_moveit_config/config/parametric_arm.srdf <<'PY'
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

urdf_path = Path(sys.argv[1])
srdf_path = Path(sys.argv[2])

urdf = ET.parse(urdf_path).getroot()
srdf = ET.parse(srdf_path).getroot()

links = {link.attrib["name"] for link in urdf.findall("link")}
joint_limits = {}
for joint in urdf.findall("joint"):
    name = joint.attrib.get("name")
    limit = joint.find("limit")
    if name and limit is not None:
        lower = float(limit.attrib.get("lower", "-inf"))
        upper = float(limit.attrib.get("upper", "inf"))
        joint_limits[name] = (lower, upper)

missing_links = []
for elem in srdf.findall("disable_collisions"):
    link1 = elem.attrib["link1"]
    link2 = elem.attrib["link2"]
    if link1 not in links or link2 not in links:
        missing_links.append((link1, link2))

out_of_bounds = []
for state in srdf.findall("group_state"):
    state_name = state.attrib.get("name", "<unnamed>")
    for joint in state.findall("joint"):
        joint_name = joint.attrib["name"]
        value = float(joint.attrib["value"])
        if joint_name not in joint_limits:
            continue
        lower, upper = joint_limits[joint_name]
        eps = 1e-6
        if value < lower - eps or value > upper + eps:
            out_of_bounds.append((state_name, joint_name, value, lower, upper))

if missing_links:
    print("Missing SRDF disable-collision link references:")
    for link1, link2 in missing_links:
        print(f"  {link1} - {link2}")
if out_of_bounds:
    print("SRDF group-state joint values outside URDF limits:")
    for state_name, joint_name, value, lower, upper in out_of_bounds:
        print(f"  {state_name}: {joint_name}={value} not in [{lower}, {upper}]")

if missing_links or out_of_bounds:
    raise SystemExit(1)

print(
    f"OK: {len(links)} links, {len(joint_limits)} limited joints, "
    f"{len(srdf.findall('disable_collisions'))} disabled collision pairs"
)
PY

if ((RUN_BUILD)); then
  echo "== Build parametric arm packages =="
  colcon build --mixin release --packages-select \
    parametric_arm_description \
    parametric_arm_interfaces \
    parametric_arm_dynamixel_hardware \
    parametric_arm_control \
    parametric_arm_moveit_config \
    parametric_arm_mtc
  set +u
  source install/setup.bash
  set -u
fi

if ((RUN_NAMED_POSES)); then
  echo "== Launch headless MoveIt and execute named poses =="
  setsid ros2 launch parametric_arm_moveit_config demo.launch.py \
    use_rviz:=false \
    use_command_server:=true \
    use_ros2_control:=true \
    use_dummy_hardware:=true \
    use_workspace_table:=false &
  launch_pid=$!

  for _ in {1..60}; do
    if ros2 service list | grep -qx "/go_to_named_pose"; then
      break
    fi
    sleep 0.5
  done

  if ! ros2 service list | grep -qx "/go_to_named_pose"; then
    echo "Timed out waiting for /go_to_named_pose" >&2
    exit 1
  fi

  for pose in "${POSES[@]}"; do
    echo "-- named pose: ${pose}"
    ros2 run parametric_arm_control arm_agent_client named "${pose}" --duration 1.0
  done
fi

echo "Hardware bring-up smoke test passed."
