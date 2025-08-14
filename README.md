                            ----    NVIDIA Control Panel Automation (Windows)   -------
                            
A Python script that automatically configures common NVIDIA Control Panel settings , no manual clicking needed.

What it does:
Adjust Image Settings with Preview , Set to Use the advanced 3D image settings , Apply
Configure Surround, PhysX , Set Processor: GPU (not CPU/Auto) , Apply
Change Resolution (per monitor), Pick highest resolution under PC (up to 2560 * 1440) and highest refresh rate → Apply
Adjust Desktop Size and Position , Set to No scaling , Apply

Requirements :
Windows 10 or 11
NVIDIA Control Panel installed (Microsoft Store or NVIDIA drivers)
Python 3.8+
pywinauto, pywin32, screeninfo (installed via requirements.txt)

Quick Start :
# 1. Create a virtual environment (optional but recommended)
python -m venv .venv
. .venv/Scripts/activate    # PowerShell: .\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run normally (applies changes)
python nvidia_control_panel_automation.py

# OR run in dry-run mode (logs steps, no changes , safe for testing without NVIDIA GPU)
python nvidia_control_panel_automation.py --dry-run

Command-line Options :
--dry-run         Log intended actions, don't click anything
--timeout N       Timeout per UI step in seconds (default: 20)
--log FILE        Custom log file path (default: ./nvcp_automation.log)


How It Works :
Launches NVIDIA Control Panel (control.exe /name NVIDIA.Display)
Navigates the left-hand menu to each target page
Applies the correct setting using pywinauto (UIA backend)
Handles multiple monitors where possible
Logs every step for easy troubleshooting

Troubleshooting :
Run with --dry-run first to confirm the UI labels match your system
If your NVIDIA Control Panel is in another language, edit labels in nvcp_helpers.py
If a setting isn't applied, send the generated nvcp_automation.log for review
