#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'USAGE'
Bootstrap the Control_PC ROS 2 workspace on another PC.

This script is intentionally conservative:
- installs ROS 2 Jazzy and common system dependencies on Ubuntu when needed
- runs rosdep for workspace dependencies
- optionally installs Python YOLO dependencies
- builds the workspace with colcon

Usage:
  scripts/bootstrap_control_pc.sh [options]

Options:
  --ros-distro NAME       ROS distro to use. Default: jazzy
  --with-yolo             Install ultralytics with pip --user
  --with-realsense        Install RealSense ROS packages when available
  --skip-apt              Skip apt/ROS package installation
  --skip-rosdep           Skip rosdep install
  --skip-build            Skip colcon build
  --yes                   Non-interactive apt/rosdep mode
  --dry-run               Print commands without executing them
  -h, --help              Show this help

Examples:
  scripts/bootstrap_control_pc.sh --yes --with-yolo --with-realsense
  scripts/bootstrap_control_pc.sh --skip-apt --yes
USAGE
}

ROS_DISTRO="${ROS_DISTRO:-jazzy}"
INSTALL_YOLO=0
INSTALL_REALSENSE=0
SKIP_APT=0
SKIP_ROSDEP=0
SKIP_BUILD=0
ASSUME_YES=0
DRY_RUN=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --ros-distro)
      ROS_DISTRO="${2:?--ros-distro requires a value}"
      shift 2
      ;;
    --with-yolo)
      INSTALL_YOLO=1
      shift
      ;;
    --with-realsense)
      INSTALL_REALSENSE=1
      shift
      ;;
    --skip-apt)
      SKIP_APT=1
      shift
      ;;
    --skip-rosdep)
      SKIP_ROSDEP=1
      shift
      ;;
    --skip-build)
      SKIP_BUILD=1
      shift
      ;;
    --yes|-y)
      ASSUME_YES=1
      shift
      ;;
    --dry-run)
      DRY_RUN=1
      shift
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

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
APT_YES=()
ROSDEP_YES=()
if [[ "${ASSUME_YES}" -eq 1 ]]; then
  APT_YES=(-y)
  ROSDEP_YES=(-y)
fi

run() {
  echo "+ $*"
  if [[ "${DRY_RUN}" -eq 0 ]]; then
    "$@"
  fi
}

run_sudo() {
  if ! command -v sudo >/dev/null 2>&1; then
    echo "sudo is required for system package installation." >&2
    exit 1
  fi
  run sudo "$@"
}

install_ros_apt_repo() {
  local codename
  codename="$(. /etc/os-release && printf '%s' "${UBUNTU_CODENAME:-}")"
  if [[ -z "${codename}" ]]; then
    codename="$(lsb_release -cs)"
  fi

  if [[ -f /etc/apt/sources.list.d/ros2.list ]]; then
    return
  fi

  run_sudo apt-get update
  run_sudo apt-get install "${APT_YES[@]}" software-properties-common curl gnupg lsb-release
  run_sudo add-apt-repository "${APT_YES[@]}" universe
  run_sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
    -o /usr/share/keyrings/ros-archive-keyring.gpg
  echo "+ add ROS 2 apt source for ${codename}"
  if [[ "${DRY_RUN}" -eq 0 ]]; then
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu ${codename} main" \
      | sudo tee /etc/apt/sources.list.d/ros2.list >/dev/null
  fi
}

install_apt_dependencies() {
  if [[ "${SKIP_APT}" -eq 1 ]]; then
    return
  fi

  if [[ -r /etc/os-release ]]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    if [[ "${ID:-}" != "ubuntu" ]]; then
      echo "Warning: this script is written for Ubuntu. Detected ID=${ID:-unknown}." >&2
    fi
  fi

  if [[ ! -d "/opt/ros/${ROS_DISTRO}" ]]; then
    install_ros_apt_repo
    run_sudo apt-get update
    run_sudo apt-get install "${APT_YES[@]}" "ros-${ROS_DISTRO}-desktop"
  fi

  run_sudo apt-get update
  local packages=(
    build-essential
    cmake
    curl
    git
    gnupg
    lsb-release
    pkg-config
    python3-colcon-common-extensions
    python3-grpcio
    python3-numpy
    python3-opencv
    python3-pip
    python3-protobuf
    python3-rosdep
    python3-serial
    python3-tk
    python3-vcstool
    python3-yaml
    qtbase5-dev
  )

  if [[ "${INSTALL_REALSENSE}" -eq 1 ]]; then
    packages+=("ros-${ROS_DISTRO}-realsense2-camera" librealsense2-utils)
  fi

  run_sudo apt-get install "${APT_YES[@]}" "${packages[@]}"
}

run_rosdep() {
  if [[ "${SKIP_ROSDEP}" -eq 1 ]]; then
    return
  fi

  # shellcheck disable=SC1091
  source "/opt/ros/${ROS_DISTRO}/setup.bash"

  if [[ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]]; then
    run_sudo rosdep init
  fi
  run rosdep update
  run rosdep install --from-paths "${WORKSPACE_ROOT}/src" --ignore-src \
    --rosdistro "${ROS_DISTRO}" --skip-keys "librealsense2" -r "${ROSDEP_YES[@]}"
}

install_python_extras() {
  if [[ "${INSTALL_YOLO}" -ne 1 ]]; then
    return
  fi

  run python3 -m pip install --user --break-system-packages ultralytics
}

ensure_local_env() {
  if [[ ! -f "${WORKSPACE_ROOT}/.env.controlpc" && -f "${WORKSPACE_ROOT}/.env.controlpc.example" ]]; then
    run cp "${WORKSPACE_ROOT}/.env.controlpc.example" "${WORKSPACE_ROOT}/.env.controlpc"
    echo "Created .env.controlpc from example. Edit CONTROL_PC_GRPC_TOKEN before using the Spring bridge."
  fi
}

build_workspace() {
  if [[ "${SKIP_BUILD}" -eq 1 ]]; then
    return
  fi

  # shellcheck disable=SC1091
  source "/opt/ros/${ROS_DISTRO}/setup.bash"
  run colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=RelWithDebInfo
}

main() {
  cd "${WORKSPACE_ROOT}"
  echo "Workspace: ${WORKSPACE_ROOT}"
  echo "ROS distro: ${ROS_DISTRO}"

  install_apt_dependencies
  run_rosdep
  install_python_extras
  ensure_local_env
  build_workspace

  cat <<EOF

Bootstrap complete.

Next shell:
  cd ${WORKSPACE_ROOT}
  source /opt/ros/${ROS_DISTRO}/setup.bash
  source install/setup.bash
  source .env.controlpc

Read:
  docs/SETUP_CONTROL_PC.md
EOF
}

main "$@"
