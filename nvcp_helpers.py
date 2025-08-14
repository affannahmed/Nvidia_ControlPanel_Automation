import time
import logging
import re
from typing import Optional, List

from pywinauto.application import Application
from pywinauto.timings import TimeoutError as PywinautoTimeoutError
from pywinauto.controls.uia_controls import TreeItemWrapper
from pywinauto import uia_defines


# ---- Label constants (adjust if your NVIDIA Control Panel is localized) ----
LBL_ADJUST_IMAGE = "Adjust image settings with preview"
LBL_PHYSX = "Configure Surround, PhysX"
LBL_CHANGE_RES = "Change resolution"
LBL_SIZE_POS = "Adjust desktop size and position"

# ---- Common buttons/labels  ----
LBL_APPLY = "Apply"
LBL_OK = "OK"
LBL_YES = "Yes"
LBL_NO = "No"

# ----  PhysX heuristics  -----
GPU_KEYWORDS = ["GeForce", "RTX", "GTX", "Quadro", "NVIDIA", "GPU"]

# -----  Regex for resolutions like '2560 x 1440' or '2560x1440' -----
RES_PATTERN = re.compile(r"(\d{3,4})\s*[x×]\s*(\d{3,4})")

def _norm(text: str) -> str:
    return (text or "").strip().lower()

def _contains_any(text: str, words: List[str]) -> bool:
    t = _norm(text)
    return any(w.lower() in t for w in words)

def wait_for_window(app: Application, title_regex: str, timeout_s: int = 20):
    start = time.time()
    while time.time() - start < timeout_s:
        try:
            win = app.window(title_re=title_regex)
            if win.exists() and win.is_visible():
                return win
        except Exception:
            pass
        time.sleep(0.5)
    raise TimeoutError(f"Window '{title_regex}' not found in {timeout_s}s")

def open_nvcp(timeout_s: int = 20, dry_run: bool = False) -> Optional[Application]:
    """Launch NVIDIA Control Panel via control.exe. Return pywinauto Application or None if dry-run."""
    import subprocess, sys
    cmd = ["control.exe", "/name", "NVIDIA.Display"]
    logging.info("Launching NVIDIA Control Panel: %s", " ".join(cmd))
    if dry_run:
        logging.info("[DRY-RUN] Skipping launch")
        return None
    try:
        p = subprocess.Popen(cmd, shell=False)
    except FileNotFoundError:
        # Fallback: try to run known binary (may vary by install)
        alt = r"C:\\Windows\\System32\\nvcplui.exe"
        logging.info("control.exe not available; trying %s", alt)
        p = subprocess.Popen([alt], shell=False)
    # Connect via UIA
    app = Application(backend="uia").connect(title_re=r".*NVIDIA Control Panel.*", timeout=timeout_s)
    return app

def _find_left_nav_item(nvcp_win, label: str, timeout_s: int):
    """Find a left navigation tree item by fuzzy label."""
    deadline = time.time() + timeout_s
    label_l = _norm(label)
    while time.time() < deadline:
        try:
            tree = nvcp_win.child_window(control_type="Tree")
            for ti in tree.descendants(control_type="TreeItem"):

                name = _norm(getattr(ti.element_info, 'name', '') or '')
                if label_l in name:
                    return TreeItemWrapper(ti.element_info)
        except Exception:
            pass
        time.sleep(0.5)
    raise TimeoutError(f"Left nav item not found: '{label}' in {timeout_s}s")


def _click_apply(nvcp_win, dry_run: bool):
    try:
        apply_btn = nvcp_win.child_window(title_re="^Apply$", control_type="Button")
        if dry_run:
            logging.info("[DRY-RUN] Would click Apply")
        else:
            apply_btn.click_input()
            time.sleep(0.5)
    except Exception as e:
        logging.warning("Apply button not found or click failed: %s", e)


def set_adjust_image_settings(nvcp_win, timeout_s: int, dry_run: bool):
    item = _find_left_nav_item(nvcp_win, LBL_ADJUST_IMAGE, timeout_s)
    logging.info("Navigating: %s", LBL_ADJUST_IMAGE)
    if not dry_run:
        item.select().click_input()
        time.sleep(1.0)
    else:
        logging.info("[DRY-RUN] Would open page")

    # Look for radio: "Use the advanced 3D image settings"
    # We match partial to be robust.
    target_phrase = "advanced 3d image settings"
    radios = nvcp_win.descendants(control_type="RadioButton")
    chose = False
    for rb in radios:
        name = _norm(getattr(rb.element_info, 'name', '') or '')
        if target_phrase in name:
            logging.info("Selecting radio: %s", rb.element_info.name)
            if dry_run:
                logging.info("[DRY-RUN] Would select radio")
            else:
                try:
                    rb.click_input()
                    chose = True
                    break
                except Exception as e:
                    logging.warning("Radio click failed: %s", e)
    if not chose and not dry_run:
        logging.warning("Did not find the exact radio; page may vary.")
    _click_apply(nvcp_win, dry_run)


def set_physx_to_gpu(nvcp_win, timeout_s: int, dry_run: bool):
    item = _find_left_nav_item(nvcp_win, LBL_PHYSX, timeout_s)
    logging.info("Navigating: %s", LBL_PHYSX)
    if not dry_run:
        item.select().click_input()
        time.sleep(1.0)
    else:
        logging.info("[DRY-RUN] Would open page")

    # Find combo labeled Processor:
    # Heuristic: pick the first ComboBox whose current/expand items include an NVIDIA/GPU-like entry.
    combos = nvcp_win.descendants(control_type="ComboBox")
    picked = False
    for cb in combos:
        try:
            # Expand to read items
            if not dry_run:
                cb.expand()
            items = cb.descendants(control_type="ListItem")
            names = [getattr(it.element_info, 'name', '') or '' for it in items]
            logging.info("Combo options: %s", names)
            # Find GPU-like option
            gpu_like = None
            for name in names:
                if _contains_any(name, GPU_KEYWORDS) and not _contains_any(name, ["cpu", "auto"]):
                    gpu_like = name
                    break
            if gpu_like:
                logging.info("Selecting GPU entry: %s", gpu_like)
                if dry_run:
                    logging.info("[DRY-RUN] Would select '%s'", gpu_like)
                else:
                    # Click the matching item
                    for it in items:
                        if _norm(getattr(it.element_info, 'name','')) == _norm(gpu_like):
                            it.click_input()
                            picked = True
                            break
            if picked:
                break
            # Collapse before moving on
            if not dry_run:
                cb.collapse()
        except Exception as e:
            logging.debug("Combo inspect failed: %s", e)

    if not picked:
        logging.warning("Could not positively identify a GPU option in PhysX combo.")
    _click_apply(nvcp_win, dry_run)


def _parse_res(text: str):
    m = RES_PATTERN.search(text or "")
    if not m:
        return None
    w = int(m.group(1)); h = int(m.group(2))
    return w, h

def _resolution_score(res_text: str, max_w: int = 2560, max_h: int = 1440):
    rh = _parse_res(res_text)
    if not rh:
        return -1
    w, h = rh
    if w > max_w or h > max_h:
        return -1
    # Prefer larger area
    return w * h

def set_change_resolution(nvcp_win, timeout_s: int, dry_run: bool):
    item = _find_left_nav_item(nvcp_win, LBL_CHANGE_RES, timeout_s)
    logging.info("Navigating: %s", LBL_CHANGE_RES)
    if not dry_run:
        item.select().click_input()
        time.sleep(1.2)
    else:
        logging.info("[DRY-RUN] Would open page")

    # Heuristic: page usually has a list of displays (1,2,3 ...) and a resolution list grouped by categories
    # We will try to iterate displays (if present), then in the resolution area prefer group 'PC' and select
    # the highest <= 2560x1440 with the highest refresh rate (handled by separate rate control).

    # Step A) Iterate displays
    # Some driver versions use a List / DataGrid of displays with thumbnails. We try to find selectable list items.
    displays = nvcp_win.descendants(control_type="ListItem")
    display_like = [d for d in displays if re.search(r"^\s*\d+\s*$", (getattr(d.element_info, 'name','') or '').strip())]
    if not display_like:
        # Fallback: accept any clickable list items as potential displays (best effort)
        display_like = displays[:]
    if not display_like:
        logging.info("No explicit display list found; proceeding on single-display assumption.")
        display_like = [None]

    for idx, disp in enumerate(display_like, start=1):
        if disp is not None:
            logging.info("Selecting display #%s (%s)", idx, getattr(disp.element_info, 'name',''))
            if dry_run:
                logging.info("[DRY-RUN] Would select display %s", idx)
            else:
                try:
                    disp.click_input()
                    time.sleep(0.5)
                except Exception:
                    pass

        # Step B) Find resolution list under 'PC' category if present
        # Many builds use a Tree (category -> resolutions). If not, there may be a simple List.
        best_item = None
        best_score = -1

        # Try Tree first
        trees = nvcp_win.descendants(control_type="Tree")
        for tr in trees:
            try:
                # Find 'PC' node
                for ti in tr.descendants(control_type="TreeItem"):
                    name = getattr(ti.element_info, 'name','') or ''
                    if _norm(name) == 'pc':
                        # Browse children items (resolutions)
                        for child in ti.children():
                            cname = getattr(child, 'name', '') or getattr(child.element_info, 'name','') or ''
                            sc = _resolution_score(cname)
                            if sc > best_score:
                                best_score = sc
                                best_item = child
            except Exception:
                pass

        if best_item is None:
            # Fallback: scan all list items for resolution-like strings, prefer with 'PC' nearby
            all_li = nvcp_win.descendants(control_type="ListItem")
            for li in all_li:
                nm = getattr(li.element_info, 'name','') or ''
                if _parse_res(nm):
                    sc = _resolution_score(nm)
                    if sc > best_score:
                        best_score = sc
                        best_item = li

        if best_item is not None:
            logging.info("Selecting resolution: %s", getattr(best_item, 'name', getattr(best_item.element_info,'name','')))
            if dry_run:
                logging.info("[DRY-RUN] Would select resolution")
            else:
                try:
                    # Some 'TreeItem' requires expand/click; handle both
                    if hasattr(best_item, 'click_input'):
                        best_item.click_input()
                    else:
                        from pywinauto.controls.uia_controls import TreeItemWrapper
                        TreeItemWrapper(best_item.element_info).click_input()
                    time.sleep(0.5)
                except Exception as e:
                    logging.warning("Resolution selection failed: %s", e)
        else:
            logging.warning("No suitable PC resolution <= 2560x1440 found; leaving unchanged.")

        # Step C) Refresh rate: find a ComboBox or List for refresh rates; pick the highest.
        rate_chosen = False
        combos = nvcp_win.descendants(control_type="ComboBox")
        for cb in combos:
            try:
                if not dry_run:
                    cb.expand()
                items = cb.descendants(control_type="ListItem")
                # Identify refresh-like entries, e.g., '144Hz', '165 Hz'
                rates = []
                for it in items:
                    nm = getattr(it.element_info, 'name','') or ''
                    m = re.search(r"(\d+)\s*hz", nm, re.I)
                    if m:
                        rates.append((int(m.group(1)), it))
                if rates:
                    rates.sort(key=lambda x: x[0], reverse=True)
                    top_hz, top_item = rates[0]
                    logging.info("Selecting highest refresh: %s Hz", top_hz)
                    if dry_run:
                        logging.info("[DRY-RUN] Would select %s Hz", top_hz)
                    else:
                        top_item.click_input()
                        rate_chosen = True
                        break
                if not dry_run:
                    cb.collapse()
            except Exception:
                pass

        if not rate_chosen:
            logging.info("Refresh rate control not found or unchanged.")

    _click_apply(nvcp_win, dry_run)


def set_no_scaling(nvcp_win, timeout_s: int, dry_run: bool):
    item = _find_left_nav_item(nvcp_win, LBL_SIZE_POS, timeout_s)
    logging.info("Navigating: %s", LBL_SIZE_POS)
    if not dry_run:
        item.select().click_input()
        time.sleep(1.0)
    else:
        logging.info("[DRY-RUN] Would open page")

    # Look for scaling radio or combo containing 'No scaling'
    target = "no scaling"
    chosen = False
    for rb in nvcp_win.descendants(control_type="RadioButton"):
        name = _norm(getattr(rb.element_info, 'name','') or '')
        if target in name:
            logging.info("Selecting radio: %s", rb.element_info.name)
            if dry_run:
                logging.info("[DRY-RUN] Would select radio")
            else:
                try:
                    rb.click_input()
                    chosen = True
                    break
                except Exception as e:
                    logging.warning("Radio click failed: %s", e)
    if not chosen:
        # Try a ComboBox with No scaling option
        combos = nvcp_win.descendants(control_type="ComboBox")
        for cb in combos:
            try:
                if not dry_run:
                    cb.expand()
                items = cb.descendants(control_type="ListItem")
                for it in items:
                    nm = _norm(getattr(it.element_info, 'name','') or '')
                    if target in nm:
                        logging.info("Selecting 'No scaling' from combo")
                        if dry_run:
                            logging.info("[DRY-RUN] Would select 'No scaling'")
                        else:
                            it.click_input()
                            chosen = True
                            break
                if not dry_run:
                    cb.collapse()
                if chosen:
                    break
            except Exception:
                pass

    if not chosen:
        logging.warning("Could not find 'No scaling' control; page may vary.")
    _click_apply(nvcp_win, dry_run)
