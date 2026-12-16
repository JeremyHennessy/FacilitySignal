"""Verify the live Chromium bootstrap control flow without downloading software."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / "scripts" / "install_regulatory_live_browser.sh"
STUB = """#!/usr/bin/env bash
if [[ ${1:-} == - ]]; then
    cat > /dev/null
    echo launch >> "$STUB_LOG"
    count=$(grep -c '^launch$' "$STUB_LOG")
    if [[ $count == 1 ]]; then exit "$INITIAL_EXIT"; fi
    exit "$FINAL_EXIT"
fi
echo "$*" >> "$STUB_LOG"
case "$*" in
  '-m playwright install chromium') exit "$DOWNLOAD_EXIT" ;;
  '-m playwright install-deps chromium') exit "$APT_EXIT" ;;
  *) exit 77 ;;
esac
"""
INSTALL = "-m playwright install chromium"
DEPS = "-m playwright install-deps chromium"

class LiveBrowserBootstrapTest(unittest.TestCase):
    def run_case(self, *, initial=0, final=0, download=0, apt=0):
        with tempfile.TemporaryDirectory() as p:
            path = Path(p)
            stub = path / "python"
            stub.write_text(STUB)
            stub.chmod(0o755)
            log = path / "trace"
            env = dict(os.environ, PATH=str(path)+os.pathsep+os.environ["PATH"],
                       STUB_LOG=str(log), INITIAL_EXIT=str(initial), FINAL_EXIT=str(final),
                       DOWNLOAD_EXIT=str(download), APT_EXIT=str(apt))
            proc = subprocess.run(["bash", str(BOOT)], env=env, text=True,
                                  capture_output=True, timeout=10)
            return proc.returncode, log.read_text().splitlines()

    def test_existing_libraries_do_not_contact_apt(self):
        self.assertEqual(self.run_case(apt=100), (0,[INSTALL,"launch"]))

    def test_missing_libraries_do_not_skip_real_launch(self):
        self.assertEqual(self.run_case(initial=42), (0,[INSTALL,"launch",DEPS,"launch"]))

    def test_download_failure_does_not_retry_or_contact_apt(self):
        self.assertEqual(self.run_case(download=23), (23,[INSTALL]))

    def test_apt_failure_is_terminal(self):
        self.assertEqual(self.run_case(initial=42,apt=100), (100,[INSTALL,"launch",DEPS]))

    def test_still_broken_after_install_is_terminal(self):
        self.assertEqual(self.run_case(initial=42,final=43), (43,[INSTALL,"launch",DEPS,"launch"]))

if __name__ == "__main__":
    unittest.main()
