#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests/stageBB -p 'test_*.py' -v
if [[ -d "$HOME/Applications/B-Boy Companion FM803 USB Lab.app" ]]; then
  python3 scripts/install-companion-fm803-v1439.py --check
else
  echo 'INFO: Original Companion 0.14.38 not installed in this environment; Mac installer check skipped.'
  echo 'Installer is independently exercised by Stage BB tests with a synthetic app tree.'
fi
printf '\nSTAGE BB CHECKS PASSED. To install the separate Mac app:\npython3 scripts/install-companion-fm803-v1439.py --install\n'
