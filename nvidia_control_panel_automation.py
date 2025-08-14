import argparse
import logging
import sys
import time
from pathlib import Path

try:
    from pywinauto.application import Application
except Exception:
    Application = None

from nvcp_helpers import (
    open_nvcp,
    wait_for_window,
    set_adjust_image_settings,
    set_physx_to_gpu,
    set_change_resolution,
    set_no_scaling,
)


def configure_logging(log_path: Path):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    logging.info("Logging initialized: %s", log_path)


def main():
    parser = argparse.ArgumentParser(description="Automate NVIDIA Control Panel common tasks.")
    parser.add_argument("--dry-run", action="store_true", help="Do not click anything, just log steps.")
    parser.add_argument("--timeout", dest="timeout_s", type=int, default=20, help="Per-step UI wait timeout (s).")
    parser.add_argument("--log", dest="log_path", type=str, default="nvcp_automation.log", help="Log file path.")
    args = parser.parse_args()

    configure_logging(Path(args.log_path))

    logging.info("Starting NVIDIA Control Panel automation (dry-run=%s)", args.dry_run)

    app = None
    nvcp_win = None

    try:
        app = open_nvcp(timeout_s=args.timeout_s, dry_run=args.dry_run)
        if args.dry_run:
            logging.info("[DRY-RUN] Skipping connect/wait for window.")
        else:
            nvcp_win = wait_for_window(app, title_regex=r".*NVIDIA Control Panel.*", timeout_s=args.timeout_s)
            logging.info("Connected to NVIDIA Control Panel window.")

        # ----- Execute the required tasks in order ---- :)
        set_adjust_image_settings(nvcp_win, timeout_s=args.timeout_s, dry_run=args.dry_run)
        set_physx_to_gpu(nvcp_win, timeout_s=args.timeout_s, dry_run=args.dry_run)
        set_change_resolution(nvcp_win, timeout_s=args.timeout_s, dry_run=args.dry_run)
        set_no_scaling(nvcp_win, timeout_s=args.timeout_s, dry_run=args.dry_run)

        logging.info("All steps completed.")
        logging.info("If changes were made, some settings may require confirmation dialogs or brief screen flicker.")

    except Exception as e:
        logging.exception("Automation failed: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
