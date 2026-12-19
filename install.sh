#!/usr/bin/env bash
# One-line install on the server:
#   curl -fsSL https://raw.githubusercontent.com/JOwen-ster/arr-stack/main/install.sh | sudo bash
# Pass installer flags after -s --, e.g.:  ... | sudo bash -s -- --dry-run
set -euo pipefail

REPO_URL="https://github.com/JOwen-ster/arr-stack.git"
BRANCH="main"
SRC_DIR="/opt/arr-stack/src"

# Wrapped in main so a half-downloaded script never runs partially
main() {
    if [[ "${EUID}" -ne 0 ]]; then
        echo "Run as root: curl -fsSL <url>/install.sh | sudo bash" >&2
        exit 1
    fi

    if ! command -v git >/dev/null 2>&1; then
        echo "==> Installing git..."
        export DEBIAN_FRONTEND=noninteractive
        apt-get update -qq
        apt-get install -y -qq git ca-certificates
    fi

    if [[ -d "${SRC_DIR}/.git" ]]; then
        echo "==> Updating ${SRC_DIR}..."
        git -C "${SRC_DIR}" fetch --quiet origin "${BRANCH}"
        git -C "${SRC_DIR}" checkout --quiet "${BRANCH}"
        git -C "${SRC_DIR}" pull --quiet --ff-only origin "${BRANCH}"
    else
        echo "==> Cloning ${REPO_URL} into ${SRC_DIR}..."
        mkdir -p "$(dirname "${SRC_DIR}")"
        git clone --quiet --branch "${BRANCH}" "${REPO_URL}" "${SRC_DIR}"
    fi

    # stdin is the curl pipe; give the wizard the real terminal when there is one
    if : 2>/dev/null </dev/tty; then
        exec bash "${SRC_DIR}/automated_arr/install.sh" "$@" </dev/tty
    fi
    exec bash "${SRC_DIR}/automated_arr/install.sh" "$@"
}

main "$@"
