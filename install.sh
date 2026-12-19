#!/usr/bin/env bash
# One-line install on the server:
#   curl -fsSL https://raw.githubusercontent.com/JOwen-ster/arr-stack/main/install.sh | sudo bash
# Pass installer flags after -s --, e.g.:  ... | sudo bash -s -- --dry-run
# Re-run (pulls the latest code first):  sudo bash /opt/arr-stack/src/install.sh
# From any other checkout, the installer runs that checkout's code as-is.
set -euo pipefail

REPO_URL="https://github.com/JOwen-ster/arr-stack.git"
BRANCH="main"
STACK_DIR="/opt/arr-stack"
SRC_DIR="${STACK_DIR}/src"
VENV_DIR="${STACK_DIR}/.venv"

# apt must never stop for a prompt: needrestart's "restart services?" dialog hung fresh 26.04 installs.
# Exported so the Python installer's apt and Docker steps inherit it too.
export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a

# Empty when piped from curl
SELF="${BASH_SOURCE[0]:-}"
SCRIPT_DIR=""
if [[ -n "${SELF}" && -f "${SELF}" ]]; then
    SCRIPT_DIR="$(cd "$(dirname "${SELF}")" && pwd)"
fi

# stdin is the curl pipe when piped; give the wizard the real terminal when there is one
run_with_tty() {
    if : 2>/dev/null </dev/tty; then
        exec "$@" </dev/tty
    fi
    exec "$@"
}

update_source() {
    if ! command -v git >/dev/null 2>&1; then
        echo "==> Installing git..."
        apt-get update -qq </dev/null
        apt-get install -y -qq git ca-certificates </dev/null
    fi

    if [[ -d "${SRC_DIR}/.git" ]]; then
        echo "==> Updating ${SRC_DIR}..."
        git -C "${SRC_DIR}" fetch --quiet origin "${BRANCH}"
        git -C "${SRC_DIR}" checkout --quiet "${BRANCH}"
        git -C "${SRC_DIR}" pull --quiet --ff-only origin "${BRANCH}"
    else
        echo "==> Cloning ${REPO_URL} into ${SRC_DIR}..."
        mkdir -p "${STACK_DIR}"
        git clone --quiet --branch "${BRANCH}" "${REPO_URL}" "${SRC_DIR}"
    fi
}

# Wrapped in main so a half-downloaded script never runs partially
main() {
    if [[ "${EUID}" -ne 0 ]]; then
        if [[ -n "${SCRIPT_DIR}" ]]; then
            echo "This installer needs root privileges for apt, Docker, and mount management."
            echo "Re-running with sudo..."
            exec sudo -E bash "${SELF}" "$@"
        fi
        echo "Run as root: curl -fsSL <url>/install.sh | sudo bash" >&2
        exit 1
    fi

    # Piped, or run from the managed checkout: pull first, then restart from the fresh copy
    if [[ -z "${ARR_SOURCE_UPDATED:-}" && ( -z "${SCRIPT_DIR}" || "${SCRIPT_DIR}" == "${SRC_DIR}" ) ]]; then
        update_source
        export ARR_SOURCE_UPDATED=1
        run_with_tty bash "${SRC_DIR}/install.sh" "$@"
    fi
    local app_dir="${SCRIPT_DIR:-${SRC_DIR}}"

    echo "==> Checking Python 3 and venv/ensurepip support..."
    if ! command -v python3 >/dev/null 2>&1 || ! python3 -c "import venv, ensurepip" >/dev/null 2>&1; then
        echo "==> Installing python3 and python3-venv..."
        apt-get update -qq </dev/null
        # python3-venv bundles pip via ensurepip; python3-pip would drag in gcc/g++ for nothing
        apt-get install -y -qq --no-install-recommends python3 python3-venv </dev/null
    fi

    mkdir -p "${STACK_DIR}"
    if [[ ! -x "${VENV_DIR}/bin/pip" ]]; then
        rm -rf "${VENV_DIR}"
        echo "==> Creating isolated virtual environment at ${VENV_DIR}..."
        python3 -m venv "${VENV_DIR}"
    fi

    echo "==> Installing arr-installer dependencies from ${app_dir}..."
    "${VENV_DIR}/bin/pip" install --quiet --upgrade pip
    "${VENV_DIR}/bin/pip" install --quiet --editable "${app_dir}"

    echo "==> Launching interactive *arr stack installer..."
    run_with_tty "${VENV_DIR}/bin/arr-installer" "$@"
}

main "$@"
