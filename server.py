import ctypes
from ctypes import wintypes
from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import time
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP
import mss
from PIL import Image, ImageDraw, ImageFont
import pyautogui
import pygetwindow as gw
import pyperclip
import win32api
import win32con
import win32gui
import win32ui

# Safety: moving mouse to top-left screen corner aborts PyAutoGUI actions.
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.04

BASE_DIR = Path(r"D:\SCC\logicworks-gui-mcp")
SCREENSHOT_PATH = BASE_DIR / "screen.png"
LW_ROOT = Path(r"D:\SCC\LogicWorks 4.0")
LW_EXE = LW_ROOT / "Program" / "LogicWorks.exe"
LW_LIB_DIR = LW_ROOT / "LIBS"

mcp = FastMCP("logicworks-gui")

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def _get_process_name(hwnd: int) -> str:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(512)
        size = wintypes.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(handle)
    return ""


def _find_lw_window() -> gw.Win32Window:
    """Locate the main LogicWorks 4.0 window."""
    candidates: list[tuple[int, gw.Win32Window]] = []
    for win in gw.getAllWindows():
        title = (win.title or "").strip()
        if not title:
            continue
        hwnd = getattr(win, "_hWnd", 0)
        proc = _get_process_name(hwnd) if hwnd else ""
        is_lw_proc = proc in {"logicworks.exe", "lw.exe"}
        title_lower = title.lower()
        is_lw_title = (
            "logicworks" in title_lower
            and "antigravity" not in title_lower
            and "visual studio" not in title_lower
            and "powershell" not in title_lower
        )
        if is_lw_proc or is_lw_title:
            area = max(0, win.width) * max(0, win.height)
            score = (10_000_000 if is_lw_proc else 0) + area
            candidates.append((score, win))

    if not candidates:
        raise RuntimeError(
            "LogicWorks window not found. Make sure LogicWorks.exe is running."
        )

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def _bring_to_front(win: gw.Win32Window, maximize: bool = True) -> None:
    hwnd = getattr(win, "_hWnd", 0)
    fg_hwnd = user32.GetForegroundWindow()
    if fg_hwnd and _get_process_name(fg_hwnd) in {"logicworks.exe", "lw.exe"}:
        if maximize and not win.isMaximized:
            win.maximize()
            time.sleep(0.15)
        return

    if win.isMinimized:
        win.restore()
        time.sleep(0.15)
    if maximize and not win.isMaximized:
        win.maximize()
        time.sleep(0.15)

    target_hwnd = user32.GetLastActivePopup(hwnd) if hwnd else 0
    if not target_hwnd:
        target_hwnd = hwnd

    if target_hwnd:
        SW_RESTORE = 9
        if user32.IsIconic(target_hwnd):
            user32.ShowWindow(target_hwnd, SW_RESTORE)
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0
        if fg_tid and fg_tid != cur_tid:
            user32.AttachThreadInput(cur_tid, fg_tid, True)
            user32.SetForegroundWindow(target_hwnd)
            user32.AttachThreadInput(cur_tid, fg_tid, False)
        else:
            user32.SetForegroundWindow(target_hwnd)
    else:
        try:
            win.activate()
        except Exception:
            pass
    time.sleep(0.12)


def _window_rect(win: gw.Win32Window) -> tuple[int, int, int, int]:
    return int(win.left), int(win.top), int(win.width), int(win.height)


def _rel_to_screen(x: int, y: int) -> tuple[int, int, dict[str, Any]]:
    win = _find_lw_window()
    left, top, width, height = _window_rect(win)
    if x < 0 or y < 0 or x >= width or y >= height:
        raise ValueError(
            f"Coordinates ({x}, {y}) are outside LogicWorks window size ({width}x{height})."
        )
    return left + x, top + y, {
        "title": win.title,
        "left": left,
        "top": top,
        "width": width,
        "height": height,
    }


@mcp.tool()
def list_logicworks_libraries() -> dict[str, Any]:
    """List installed LogicWorks 4.0 library (.clf) files."""
    if not LW_LIB_DIR.exists():
        return {"error": f"Library folder not found: {LW_LIB_DIR}"}
    libs = sorted(
        [
            {"name": p.name, "path": str(p), "size_bytes": p.stat().st_size}
            for p in LW_LIB_DIR.iterdir()
            if p.suffix.lower() == ".clf"
        ],
        key=lambda item: item["name"].lower(),
    )
    return {"library_dir": str(LW_LIB_DIR), "count": len(libs), "libraries": libs}


@mcp.tool()
def launch_logicworks(circuit_path: str = "") -> dict[str, Any]:
    """Launch LogicWorks 4.0 in the interactive desktop session, optionally opening a .cct file."""
    if not LW_EXE.exists():
        raise FileNotFoundError(f"LogicWorks.exe not found at {LW_EXE}")

    args = [str(LW_EXE)]
    if circuit_path.strip():
        cct = Path(circuit_path.strip())
        if not cct.exists():
            raise FileNotFoundError(f"Circuit file not found: {circuit_path}")
        args.append(str(cct))

    proc = subprocess.Popen(
        args,
        cwd=str(LW_EXE.parent),
        creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
    )
    return {"pid": proc.pid, "args": args}


@mcp.tool()
def focus_logicworks(maximize: bool = True) -> dict[str, Any]:
    """Bring the LogicWorks window to the foreground, optionally maximize it, and return its dimensions."""
    win = _find_lw_window()
    _bring_to_front(win, maximize=maximize)
    win = _find_lw_window()
    left, top, width, height = _window_rect(win)
    return {
        "title": win.title,
        "left": left,
        "top": top,
        "width": width,
        "height": height,
    }


def _capture_window_image(win: gw.Win32Window) -> Image.Image:
    """Capture window image via Win32 PrintWindow (works reliably even when BitBlt/mss fails), falling back to mss."""
    hwnd = getattr(win, "_hWnd", 0)
    left, top, width, height = _window_rect(win)
    if hwnd:
        try:
            hwnd_dc = win32gui.GetWindowDC(hwnd)
            mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
            save_dc = mfc_dc.CreateCompatibleDC()
            save_bmp = win32ui.CreateBitmap()
            save_bmp.CreateCompatibleBitmap(mfc_dc, width, height)
            save_dc.SelectObject(save_bmp)
            res = user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 2)
            if not res:
                res = user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 0)
            bmpinfo = save_bmp.GetInfo()
            bmpstr = save_bmp.GetBitmapBits(True)
            img = Image.frombuffer(
                "RGB",
                (bmpinfo["bmWidth"], bmpinfo["bmHeight"]),
                bmpstr,
                "raw",
                "BGRX",
                0,
                1,
            )
            win32gui.DeleteObject(save_bmp.GetHandle())
            save_dc.DeleteDC()
            mfc_dc.DeleteDC()
            win32gui.ReleaseDC(hwnd, hwnd_dc)
            if res:
                return img.convert("RGBA")
        except Exception:
            pass

    with mss.mss() as sct:
        vmon = sct.monitors[0]
        v_left, v_top = int(vmon["left"]), int(vmon["top"])
        v_right = v_left + int(vmon["width"])
        v_bottom = v_top + int(vmon["height"])

        g_left = max(left, v_left)
        g_top = max(top, v_top)
        g_right = min(left + width, v_right)
        g_bottom = min(top + height, v_bottom)
        g_width = max(1, g_right - g_left)
        g_height = max(1, g_bottom - g_top)

        raw = sct.grab({"left": g_left, "top": g_top, "width": g_width, "height": g_height})
        captured = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")

    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 255))
    canvas.paste(captured.convert("RGBA"), (g_left - left, g_top - top))
    return canvas


@mcp.tool()
def screenshot_logicworks(
    with_grid: bool = True,
    grid_step: int = 50,
    out_name: str = "screen.png",
) -> dict[str, Any]:
    """Capture the LogicWorks window to D:\\SCC\\logicworks-gui-mcp\\<out_name> with an optional coordinate grid."""
    win = _find_lw_window()
    _bring_to_front(win, maximize=False)
    win = _find_lw_window()
    left, top, width, height = _window_rect(win)
    if width <= 0 or height <= 0:
        raise RuntimeError(f"Invalid LogicWorks window dimensions: {width}x{height}")

    canvas = _capture_window_image(win)

    if with_grid and grid_step >= 10:
        overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        font = ImageFont.load_default()
        line_color = (255, 0, 128, 85)
        text_bg = (0, 0, 0, 170)
        text_fg = (255, 255, 0, 240)

        for x in range(0, width, grid_step):
            draw.line([(x, 0), (x, height)], fill=line_color, width=1)
            label = str(x)
            draw.rectangle([x + 2, 2, x + 2 + len(label) * 6 + 4, 14], fill=text_bg)
            draw.text((x + 4, 3), label, fill=text_fg, font=font)

        for y in range(0, height, grid_step):
            draw.line([(0, y), (width, y)], fill=line_color, width=1)
            if y > 0:
                label = str(y)
                draw.rectangle([2, y + 2, 2 + len(label) * 6 + 4, y + 14], fill=text_bg)
                draw.text((4, y + 3), label, fill=text_fg, font=font)

        canvas = Image.alpha_composite(canvas, overlay)

    BASE_DIR.mkdir(parents=True, exist_ok=True)
    out_path = BASE_DIR / Path(out_name).name
    canvas.convert("RGB").save(out_path, format="PNG")
    return {
        "path": str(out_path),
        "title": win.title,
        "left": left,
        "top": top,
        "width": width,
        "height": height,
        "with_grid": with_grid,
        "grid_step": grid_step,
    }


@mcp.tool()
def lw_click(x: int, y: int, button: str = "left", clicks: int = 1) -> dict[str, Any]:
    """Click at (x, y) relative to the LogicWorks window."""
    btn = button.lower().strip()
    if btn not in {"left", "right", "middle"}:
        raise ValueError("button must be 'left', 'right', or 'middle'")
    if clicks < 1:
        raise ValueError("clicks must be >= 1")

    win = _find_lw_window()
    _bring_to_front(win, maximize=False)
    sx, sy, info = _rel_to_screen(x, y)
    pyautogui.moveTo(sx, sy, duration=0.06)
    pyautogui.click(x=sx, y=sy, clicks=clicks, interval=0.08, button=btn)
    return {
        "clicked_relative": [x, y],
        "clicked_screen": [sx, sy],
        "button": btn,
        "clicks": clicks,
        "window": info,
    }


@mcp.tool()
def lw_drag(
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    button: str = "left",
    duration: float = 0.16,
) -> dict[str, Any]:
    """Press and drag from (x1, y1) to (x2, y2) relative to LogicWorks window (used for wiring and moving)."""
    btn = button.lower().strip()
    if btn not in {"left", "right", "middle"}:
        raise ValueError("button must be 'left', 'right', or 'middle'")

    win = _find_lw_window()
    _bring_to_front(win, maximize=False)
    sx1, sy1, info = _rel_to_screen(x1, y1)
    sx2, sy2, _ = _rel_to_screen(x2, y2)

    pyautogui.moveTo(sx1, sy1, duration=0.05)
    pyautogui.mouseDown(x=sx1, y=sy1, button=btn)
    time.sleep(0.05)
    pyautogui.moveTo(sx2, sy2, duration=max(0.05, duration))
    time.sleep(0.05)
    pyautogui.mouseUp(x=sx2, y=sy2, button=btn)
    return {
        "from_relative": [x1, y1],
        "to_relative": [x2, y2],
        "button": btn,
        "window": info,
    }


@mcp.tool()
def lw_wire_path(points: list[list[int]], step_duration: float = 0.12) -> dict[str, Any]:
    """Draw a multi-segment wire in LogicWorks by dragging sequentially between consecutive (x, y) points."""
    if len(points) < 2:
        raise ValueError("points must contain at least 2 [x, y] coordinates")

    win = _find_lw_window()
    _bring_to_front(win, maximize=False)
    for i in range(len(points) - 1):
        x1, y1 = int(points[i][0]), int(points[i][1])
        x2, y2 = int(points[i + 1][0]), int(points[i + 1][1])
        sx1, sy1, _ = _rel_to_screen(x1, y1)
        sx2, sy2, _ = _rel_to_screen(x2, y2)
        pyautogui.moveTo(sx1, sy1, duration=0.04)
        pyautogui.mouseDown(x=sx1, y=sy1, button="left")
        time.sleep(0.04)
        pyautogui.moveTo(sx2, sy2, duration=max(0.05, step_duration))
        time.sleep(0.04)
        pyautogui.mouseUp(x=sx2, y=sy2, button="left")
        time.sleep(0.04)

    return {"segments": len(points) - 1, "points": points, "window": win.title}


@mcp.tool()
def lw_keys(keys: str) -> dict[str, Any]:
    """Press a key or shortcut (e.g. 'space', 'escape', 'delete', 'ctrl+s', 'ctrl+z') in LogicWorks."""
    win = _find_lw_window()
    _bring_to_front(win, maximize=False)

    aliases = {
        "esc": "escape",
        "del": "delete",
        "ret": "enter",
        "return": "enter",
        "control": "ctrl",
    }
    parts = [aliases.get(p.strip().lower(), p.strip().lower()) for p in keys.split("+") if p.strip()]
    if not parts:
        raise ValueError("keys must not be empty")

    if len(parts) == 1:
        pyautogui.press(parts[0])
    else:
        pyautogui.hotkey(*parts)

    return {"keys": parts, "window": win.title}


@mcp.tool()
def lw_type(text: str, use_clipboard: bool = True) -> dict[str, Any]:
    """Type or paste text into the currently focused LogicWorks field or text label."""
    win = _find_lw_window()
    _bring_to_front(win, maximize=False)

    if use_clipboard:
        pyperclip.copy(text)
        time.sleep(0.05)
        pyautogui.hotkey("ctrl", "v")
    else:
        pyautogui.write(text, interval=0.02)

    return {"length": len(text), "use_clipboard": use_clipboard, "window": win.title}


@mcp.tool()
def lw_scroll(x: int, y: int, clicks: int) -> dict[str, Any]:
    """Scroll the mouse wheel at (x, y) relative to LogicWorks window."""
    win = _find_lw_window()
    _bring_to_front(win, maximize=False)
    sx, sy, info = _rel_to_screen(x, y)
    pyautogui.moveTo(sx, sy, duration=0.05)
    pyautogui.scroll(clicks, x=sx, y=sy)
    return {"at_relative": [x, y], "clicks": clicks, "window": info}


def _lw_controls(win: gw.Win32Window) -> dict[str, int]:
    """Locate LogicWorks MFC child HWNDs (canvas, parts listbox, parts dialog)."""
    main_hwnd = getattr(win, "_hWnd", 0)
    children: list[tuple[int, str, str, tuple[int, int, int, int]]] = []
    win32gui.EnumChildWindows(
        main_hwnd,
        lambda h, r: r.append(
            (h, win32gui.GetClassName(h), win32gui.GetWindowText(h), win32gui.GetWindowRect(h))
        ),
        children,
    )
    canvas_hwnd = 0
    listbox_hwnd = 0
    parts_dlg_hwnd = 0
    for h, cls, txt, rect in children:
        if cls == "ListBox" and rect[0] > 1000:
            listbox_hwnd = h
        elif cls == "#32770" and txt == "Parts List":
            parts_dlg_hwnd = h
        elif txt.endswith(".cct") and (rect[2] - rect[0]) > 600 and (rect[3] - rect[1]) < 900:
            canvas_hwnd = h
    return {
        "main": main_hwnd,
        "canvas": canvas_hwnd,
        "listbox": listbox_hwnd,
        "parts_dlg": parts_dlg_hwnd,
    }


@mcp.tool()
def lw_list_parts(keyword: str = "") -> dict[str, Any]:
    """Search part names currently loaded in the LogicWorks Parts Palette ListBox."""
    win = _find_lw_window()
    ctrls = _lw_controls(win)
    lb = ctrls["listbox"]
    if not lb:
        raise RuntimeError("Parts ListBox not found. Ensure Parts Palette is visible.")
    count = win32gui.SendMessage(lb, win32con.LB_GETCOUNT, 0, 0)
    kw = keyword.strip().lower()
    parts: list[str] = []
    for i in range(count):
        length = win32gui.SendMessage(lb, win32con.LB_GETTEXTLEN, i, 0)
        buf = ctypes.create_unicode_buffer(length + 2)
        user32.SendMessageW(lb, win32con.LB_GETTEXT, i, buf)
        name = buf.value
        if not kw or kw in name.lower():
            parts.append(name)
    return {"total_in_palette": count, "matched": len(parts), "parts": parts[:80]}


@mcp.tool()
def lw_place_part(part_name: str, canvas_x: int, canvas_y: int) -> dict[str, Any]:
    """Select a part by exact name from the Parts Palette and place it at (canvas_x, canvas_y) via Win32 messages."""
    win = _find_lw_window()
    ctrls = _lw_controls(win)
    lb, dlg, canvas, main_h = ctrls["listbox"], ctrls["parts_dlg"], ctrls["canvas"], ctrls["main"]
    if not (lb and dlg and canvas):
        raise RuntimeError(f"Missing LogicWorks controls: {ctrls}")

    count = win32gui.SendMessage(lb, win32con.LB_GETCOUNT, 0, 0)
    idx = -1
    for i in range(count):
        length = win32gui.SendMessage(lb, win32con.LB_GETTEXTLEN, i, 0)
        buf = ctypes.create_unicode_buffer(length + 2)
        user32.SendMessageW(lb, win32con.LB_GETTEXT, i, buf)
        if buf.value.lower() == part_name.strip().lower():
            idx = i
            break
    if idx < 0:
        raise ValueError(f"Part '{part_name}' not found in Parts Palette.")

    win32gui.SendMessage(lb, win32con.LB_SETCURSEL, idx, 0)
    ctrl_id = win32gui.GetDlgCtrlID(lb)
    win32gui.PostMessage(dlg, win32con.WM_COMMAND, (win32con.LBN_DBLCLK << 16) | (ctrl_id & 0xFFFF), lb)
    time.sleep(0.18)

    lp = win32api.MAKELONG(int(canvas_x), int(canvas_y))
    win32gui.PostMessage(canvas, win32con.WM_MOUSEMOVE, 0, lp)
    time.sleep(0.03)
    win32gui.PostMessage(canvas, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp)
    time.sleep(0.03)
    win32gui.PostMessage(canvas, win32con.WM_LBUTTONUP, 0, lp)
    time.sleep(0.10)
    win32gui.PostMessage(main_h, win32con.WM_COMMAND, 13384, 0)  # Return to Pointer mode
    return {"placed": part_name, "canvas_xy": [canvas_x, canvas_y]}


@mcp.tool()
def lw_draw_signal(x1: int, y1: int, x2: int, y2: int) -> dict[str, Any]:
    """Draw a signal wire between (x1, y1) and (x2, y2) in canvas coordinates using Pointer mode."""
    win = _find_lw_window()
    ctrls = _lw_controls(win)
    canvas, main_h = ctrls["canvas"], ctrls["main"]
    if not canvas:
        raise RuntimeError("LogicWorks schematic canvas not found.")

    win32gui.PostMessage(main_h, win32con.WM_COMMAND, 13384, 0)  # Pointer mode
    time.sleep(0.05)
    lp1 = win32api.MAKELONG(int(x1), int(y1))
    lp2 = win32api.MAKELONG(int(x2), int(y2))
    lpm = win32api.MAKELONG((int(x1) + int(x2)) // 2, (int(y1) + int(y2)) // 2)
    win32gui.PostMessage(canvas, win32con.WM_MOUSEMOVE, 0, lp1)
    time.sleep(0.015)
    win32gui.PostMessage(canvas, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp1)
    time.sleep(0.02)
    win32gui.PostMessage(canvas, win32con.WM_MOUSEMOVE, win32con.MK_LBUTTON, lpm)
    time.sleep(0.02)
    win32gui.PostMessage(canvas, win32con.WM_MOUSEMOVE, win32con.MK_LBUTTON, lp2)
    time.sleep(0.02)
    win32gui.PostMessage(canvas, win32con.WM_LBUTTONUP, 0, lp2)
    time.sleep(0.05)
    return {"from_canvas": [x1, y1], "to_canvas": [x2, y2]}


@mcp.tool()
def lw_build_batch(
    parts: list[dict[str, Any]] | None = None,
    wires: list[list[int]] | None = None,
    labels: list[dict[str, Any]] | None = None,
    save_path: str = "",
) -> dict[str, Any]:
    """Build an entire LogicWorks circuit in a single fast MCP call: place parts, draw wires, add signal labels, and optionally save .cct."""
    win = _find_lw_window()
    ctrls = _lw_controls(win)
    lb, dlg, canvas, main_h = ctrls["listbox"], ctrls["parts_dlg"], ctrls["canvas"], ctrls["main"]
    if not (lb and dlg and canvas):
        raise RuntimeError(f"Missing LogicWorks controls: {ctrls}")

    count = win32gui.SendMessage(lb, win32con.LB_GETCOUNT, 0, 0)
    part_map: dict[str, int] = {}
    for i in range(count):
        length = win32gui.SendMessage(lb, win32con.LB_GETTEXTLEN, i, 0)
        buf = ctypes.create_unicode_buffer(length + 2)
        user32.SendMessageW(lb, win32con.LB_GETTEXT, i, buf)
        key = buf.value.lower()
        if key not in part_map:
            part_map[key] = i

    placed = 0
    for item in parts or []:
        pname = str(item["part"]).strip().lower()
        if pname not in part_map:
            raise ValueError(f"Part not found: {item['part']}")
        win32gui.SendMessage(lb, win32con.LB_SETCURSEL, part_map[pname], 0)
        ctrl_id = win32gui.GetDlgCtrlID(lb)
        win32gui.PostMessage(dlg, win32con.WM_COMMAND, (win32con.LBN_DBLCLK << 16) | (ctrl_id & 0xFFFF), lb)
        time.sleep(0.14)
        coords = item.get("coords") or [[item["x"], item["y"]]]
        for cx, cy in coords:
            lp = win32api.MAKELONG(int(cx), int(cy))
            win32gui.PostMessage(canvas, win32con.WM_MOUSEMOVE, 0, lp)
            time.sleep(0.015)
            win32gui.PostMessage(canvas, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp)
            time.sleep(0.02)
            win32gui.PostMessage(canvas, win32con.WM_LBUTTONUP, 0, lp)
            time.sleep(0.07)
            placed += 1
        win32gui.PostMessage(main_h, win32con.WM_COMMAND, 13384, 0)
        time.sleep(0.05)

    wired = 0
    win32gui.PostMessage(main_h, win32con.WM_COMMAND, 13384, 0)
    time.sleep(0.05)
    for seg in wires or []:
        x1, y1, x2, y2 = int(seg[0]), int(seg[1]), int(seg[2]), int(seg[3])
        lp1 = win32api.MAKELONG(x1, y1)
        lp2 = win32api.MAKELONG(x2, y2)
        lpm = win32api.MAKELONG((x1 + x2) // 2, (y1 + y2) // 2)
        win32gui.PostMessage(canvas, win32con.WM_MOUSEMOVE, 0, lp1)
        time.sleep(0.015)
        win32gui.PostMessage(canvas, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp1)
        time.sleep(0.02)
        win32gui.PostMessage(canvas, win32con.WM_MOUSEMOVE, win32con.MK_LBUTTON, lpm)
        time.sleep(0.02)
        win32gui.PostMessage(canvas, win32con.WM_MOUSEMOVE, win32con.MK_LBUTTON, lp2)
        time.sleep(0.02)
        win32gui.PostMessage(canvas, win32con.WM_LBUTTONUP, 0, lp2)
        time.sleep(0.045)
        wired += 1

    labeled = 0
    for lbl in labels or []:
        res = lw_label_signal(int(lbl["x"]), int(lbl["y"]), str(lbl["text"]))
        if res.get("ok"):
            labeled += 1

    saved = ""
    if save_path.strip():
        out = Path(save_path.strip())
        if out.exists():
            out.unlink()
        win32gui.PostMessage(main_h, win32con.WM_COMMAND, 57604, 0)
        time.sleep(0.45)
        dlgs: list[int] = []
        win32gui.EnumWindows(
            lambda h, r: r.append(h)
            if win32gui.IsWindowVisible(h)
            and win32gui.GetClassName(h) == "#32770"
            and "Save" in win32gui.GetWindowText(h)
            else None,
            dlgs,
        )
        if dlgs:
            dh = dlgs[0]
            edit_h = win32gui.GetDlgItem(dh, 1152)
            btn_h = win32gui.GetDlgItem(dh, 1)
            win32gui.SendMessage(edit_h, win32con.WM_SETTEXT, 0, str(out))
            time.sleep(0.12)
            win32gui.PostMessage(dh, win32con.WM_COMMAND, 1, btn_h)
            time.sleep(0.55)
            saved = str(out)

    return {"placed": placed, "wired": wired, "labeled": labeled, "saved": saved}


@mcp.tool()
def lw_label_signal(canvas_x: int, canvas_y: int, text: str) -> dict[str, Any]:
    """Place a signal name (when clicking on a wire) or free text label at (canvas_x, canvas_y)."""
    win = _find_lw_window()
    ctrls = _lw_controls(win)
    canvas, main_h = ctrls["canvas"], ctrls["main"]
    if not canvas:
        raise RuntimeError("LogicWorks schematic canvas not found.")

    before: list[int] = []
    win32gui.EnumChildWindows(main_h, lambda h, r: r.append(h), before)
    before_set = set(before)

    win32gui.PostMessage(main_h, win32con.WM_COMMAND, 13002, 0)  # Text tool
    time.sleep(0.08)
    lp = win32api.MAKELONG(int(canvas_x), int(canvas_y))
    win32gui.PostMessage(canvas, win32con.WM_MOUSEMOVE, 0, lp)
    time.sleep(0.02)
    win32gui.PostMessage(canvas, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp)
    time.sleep(0.03)
    win32gui.PostMessage(canvas, win32con.WM_LBUTTONUP, 0, lp)
    time.sleep(0.14)

    after: list[tuple[int, str]] = []
    win32gui.EnumChildWindows(main_h, lambda h, r: r.append((h, win32gui.GetClassName(h))), after)
    edit_h = next((h for h, cls in after if h not in before_set and cls == "Edit"), 0)
    if not edit_h:
        win32gui.PostMessage(main_h, win32con.WM_COMMAND, 13384, 0)
        return {"ok": False, "error": "Text edit box did not open."}

    for ch in text:
        win32gui.PostMessage(edit_h, win32con.WM_CHAR, ord(ch), 0)
        time.sleep(0.015)
    win32gui.PostMessage(edit_h, win32con.WM_KEYDOWN, win32con.VK_RETURN, 0)
    win32gui.PostMessage(edit_h, win32con.WM_KEYUP, win32con.VK_RETURN, 0)
    time.sleep(0.10)
    win32gui.PostMessage(main_h, win32con.WM_COMMAND, 13384, 0)  # Pointer
    return {"ok": True, "canvas_xy": [canvas_x, canvas_y], "text": text}


@mcp.tool()
def lw_sim_control(action: str) -> dict[str, Any]:
    """Control LogicWorks simulation: 'run', 'step', 'reset', 'clear_unknowns'."""
    cmd_map = {
        "run": 13394,
        "step": 13955,
        "reset": 13956,
        "clear_unknowns": 13957,
    }
    key = action.strip().lower()
    if key not in cmd_map:
        raise ValueError(f"Unknown action '{action}'. Use one of: {list(cmd_map)}")
    win = _find_lw_window()
    win32gui.PostMessage(win._hWnd, win32con.WM_COMMAND, cmd_map[key], 0)
    time.sleep(0.15)
    return {"action": key, "command_id": cmd_map[key], "window": win.title}


@mcp.tool()
def backup_cct(path: str) -> dict[str, Any]:
    """Create a timestamped backup copy of a LogicWorks .cct file before editing."""
    src = Path(path)
    if not src.exists() or not src.is_file():
        raise FileNotFoundError(f"Circuit file not found: {path}")

    backup_dir = src.parent / "_backup"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = backup_dir / f"{src.stem}_{stamp}{src.suffix}"
    shutil.copy2(src, dst)
    return {
        "source": str(src),
        "backup": str(dst),
        "size_bytes": dst.stat().st_size,
    }


if __name__ == "__main__":
    mcp.run()
