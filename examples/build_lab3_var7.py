"""Build Lab 3 Variant 7 (Part I: Encoder 4 3 2 1, Part II: 7-Seg Decoder 8 4 3 (-2), NAND-only) and save to Desktop."""
import ctypes
from pathlib import Path
import subprocess
import sys
import time

import win32api
import win32con
import win32gui

sys.path.insert(0, r"D:\SCC\logicworks-gui-mcp")
import server as lw

DESKTOP = Path(r"C:\Users\AdyZGR\Desktop")
OUT_PART1 = DESKTOP / "Lab3_Var7_Codificator_4321.cct"
OUT_PART2 = DESKTOP / "Lab3_Var7_Decodificator_7seg_843m2.cct"


class LWBot:
    def __init__(self, main_hwnd: int):
        self.main_hwnd = main_hwnd
        self.canvas_hwnd = 0
        self.listbox_hwnd = 0
        self.parts_dlg_hwnd = 0
        children = []
        win32gui.EnumChildWindows(
            main_hwnd,
            lambda h, r: r.append(
                (h, win32gui.GetClassName(h), win32gui.GetWindowText(h), win32gui.GetWindowRect(h))
            ),
            children,
        )
        for h, cls, txt, rect in children:
            if cls == "ListBox" and rect[0] > 1700:
                self.listbox_hwnd = h
            elif cls == "#32770" and txt == "Parts List":
                self.parts_dlg_hwnd = h
            elif txt.endswith(".cct") and (rect[2] - rect[0]) > 1000 and (rect[3] - rect[1]) < 800:
                self.canvas_hwnd = h
        if not (self.canvas_hwnd and self.listbox_hwnd and self.parts_dlg_hwnd):
            raise RuntimeError("Could not locate LogicWorks child controls.")
        self.part_index = self._index_parts()

    def _index_parts(self) -> dict[str, int]:
        count = win32gui.SendMessage(self.listbox_hwnd, win32con.LB_GETCOUNT, 0, 0)
        mapping: dict[str, int] = {}
        for i in range(count):
            length = win32gui.SendMessage(self.listbox_hwnd, win32con.LB_GETTEXTLEN, i, 0)
            buf = ctypes.create_unicode_buffer(length + 2)
            ctypes.windll.user32.SendMessageW(self.listbox_hwnd, win32con.LB_GETTEXT, i, buf)
            if buf.value not in mapping:
                mapping[buf.value] = i
        return mapping

    def cmd(self, cid: int, wait: float = 0.10) -> None:
        win32gui.PostMessage(self.main_hwnd, win32con.WM_COMMAND, cid, 0)
        time.sleep(wait)

    def pointer(self) -> None:
        self.cmd(13384, wait=0.05)

    def select_part(self, name: str) -> None:
        idx = self.part_index[name]
        win32gui.SendMessage(self.listbox_hwnd, win32con.LB_SETCURSEL, idx, 0)
        ctrl_id = win32gui.GetDlgCtrlID(self.listbox_hwnd)
        win32gui.PostMessage(
            self.parts_dlg_hwnd,
            win32con.WM_COMMAND,
            (win32con.LBN_DBLCLK << 16) | (ctrl_id & 0xFFFF),
            self.listbox_hwnd,
        )
        time.sleep(0.14)

    def click(self, cx: int, cy: int, wait: float = 0.06) -> None:
        lp = win32api.MAKELONG(int(cx), int(cy))
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_MOUSEMOVE, 0, lp)
        time.sleep(0.015)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp)
        time.sleep(0.02)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_LBUTTONUP, 0, lp)
        time.sleep(wait)

    def place_many(self, part_name: str, coords: list[tuple[int, int]]) -> None:
        self.select_part(part_name)
        for cx, cy in coords:
            self.click(cx, cy, wait=0.07)
        self.pointer()

    def wire(self, x1: int, y1: int, x2: int, y2: int) -> None:
        lp1 = win32api.MAKELONG(int(x1), int(y1))
        lp2 = win32api.MAKELONG(int(x2), int(y2))
        lpm = win32api.MAKELONG((int(x1) + int(x2)) // 2, (int(y1) + int(y2)) // 2)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_MOUSEMOVE, 0, lp1)
        time.sleep(0.015)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp1)
        time.sleep(0.02)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_MOUSEMOVE, win32con.MK_LBUTTON, lpm)
        time.sleep(0.02)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_MOUSEMOVE, win32con.MK_LBUTTON, lp2)
        time.sleep(0.02)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_LBUTTONUP, 0, lp2)
        time.sleep(0.045)

    def wire_path(self, pts: list[tuple[int, int]]) -> None:
        for i in range(len(pts) - 1):
            self.wire(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])

    def put_text(self, cx: int, cy: int, text: str) -> bool:
        for _attempt in range(3):
            before: list[int] = []
            win32gui.EnumChildWindows(self.main_hwnd, lambda h, r: r.append(h), before)
            before_set = set(before)

            self.cmd(13002, wait=0.07)  # Text mode
            self.click(cx, cy, wait=0.14)
            after: list[tuple[int, str]] = []
            win32gui.EnumChildWindows(
                self.main_hwnd, lambda h, r: r.append((h, win32gui.GetClassName(h))), after
            )
            eh = next((h for h, cls in after if h not in before_set and cls == "Edit"), 0)
            if not eh:
                self.pointer()
                time.sleep(0.12)
                continue
            for ch in text:
                if not win32gui.IsWindow(eh):
                    break
                win32gui.PostMessage(eh, win32con.WM_CHAR, ord(ch), 0)
                time.sleep(0.015)
            if win32gui.IsWindow(eh):
                win32gui.PostMessage(eh, win32con.WM_KEYDOWN, win32con.VK_RETURN, 0)
                win32gui.PostMessage(eh, win32con.WM_KEYUP, win32con.VK_RETURN, 0)
            time.sleep(0.09)
            self.pointer()
            return True
        return False

    def wire_staggered_inputs(
        self, pin_x: int, pin_ys: list[int], labels: list[str], long_len: int = 80, short_len: int = 40
    ) -> list[tuple[int, int, str]]:
        """Draw staggered horizontal stubs left of pin_x so adjacent 13px pins never collide when labeled."""
        to_label: list[tuple[int, int, str]] = []
        for idx, (py, lbl) in enumerate(zip(pin_ys, labels)):
            if idx % 2 == 0:
                end_x = pin_x - long_len
                lx = pin_x - long_len + 18
            else:
                end_x = pin_x - short_len
                lx = pin_x - short_len + 15
            self.wire(pin_x, py, end_x, py)
            to_label.append((lx, py, lbl))
        return to_label

    def save_as(self, path: Path) -> None:
        if path.exists():
            path.unlink()
        self.pointer()
        self.cmd(13955, wait=0.15)  # Single Step to pause Run loop cleanly
        dh = 0
        for attempt in range(3):
            self.cmd(57604, wait=0.4)
            for _ in range(15):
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
                    break
                time.sleep(0.15)
            if dh:
                break
        if not dh:
            raise RuntimeError("Save Design dialog did not open.")
        edit_h = win32gui.GetDlgItem(dh, 1152)
        btn_h = win32gui.GetDlgItem(dh, 1)
        win32gui.SendMessage(edit_h, win32con.WM_SETTEXT, 0, str(path))
        time.sleep(0.15)
        win32gui.PostMessage(dh, win32con.WM_COMMAND, 1, btn_h)
        time.sleep(0.7)


def build_part1() -> None:
    """Part I: BCD Encoder 4 3 2 1 (NAND-only)."""
    proc = subprocess.Popen([str(lw.LW_EXE)], cwd=str(lw.LW_EXE.parent))
    try:
        time.sleep(2.3)
        win = lw._find_lw_window()
        lw._bring_to_front(win, maximize=True)
        time.sleep(0.35)
        bot = LWBot(win._hWnd)

        ys = [100 + 60 * i for i in range(10)]  # x0..x9

        # Place components
        bot.place_many("Binary Switch", [(550, y) for y in ys])
        bot.place_many("NAND-2", [(670, y) for y in ys[1:]])  # inverters for x1..x9
        bot.place_many("NAND-8", [(980, 160)])  # F4
        bot.place_many("NAND-4", [(970, 320)])  # F3 (+220 from calib 750 -> L=931, R=1010)
        bot.place_many("NAND-3", [(980, 460), (980, 580)])  # F2, F1
        bot.place_many("Binary Probe", [(1110, 140), (1110, 300), (1110, 447), (1110, 567)])

        # Wire inputs & inverters
        bot.pointer()
        labels: list[tuple[int, int, str]] = []

        # x0 stub
        bot.wire(570, 103, 625, 103)
        labels.append((595, 103, "x0"))

        # x1..x9 switches -> tied NAND-2 inverters -> nx1..nx9 stubs
        for i in range(1, 10):
            y = ys[i]
            bot.wire(570, y + 3, 610, y + 3)
            bot.wire_path([(610, y + 3), (610, y - 4), (631, y - 4)])
            bot.wire_path([(610, y + 3), (610, y + 10), (631, y + 10)])
            bot.wire(710, y + 3, 765, y + 3)
            labels.append((590, y + 3, f"x{i}"))
            labels.append((738, y + 3, f"nx{i}"))

        # F4 (NAND-8 @ 980,160): pins at x=938, y=[116,130,143,156,170,183,196,210]
        # Connect nx4..nx9 to pins 0..5, plus nx9 on pins 6 & 7 (all cleanly staggered, zero overlap!)
        labels += bot.wire_staggered_inputs(
            938, [116, 130, 143, 156, 170, 183, 196, 210],
            ["nx4", "nx5", "nx6", "nx7", "nx8", "nx9", "nx9", "nx9"], 95, 48
        )
        bot.wire(1017, 163, 1111, 163)
        labels.append((1060, 163, "F4"))

        # F3 (NAND-4 @ 970,320): pins at x=931, y=[303,316,330,343], out=(1010, 323)
        labels += bot.wire_staggered_inputs(931, [303, 316, 330, 343], ["nx3", "nx7", "nx8", "nx9"], 95, 48)
        bot.wire(1010, 323, 1111, 323)
        labels.append((1060, 323, "F3"))

        # F2 (NAND-3 @ 980,460): pins at x=938, y=[456,470,483]
        labels += bot.wire_staggered_inputs(938, [456, 470, 483], ["nx2", "nx6", "nx9"], 95, 48)
        bot.wire(1017, 470, 1111, 470)
        labels.append((1060, 470, "F2"))

        # F1 (NAND-3 @ 980,580): pins at x=938, y=[576,590,603]
        labels += bot.wire_staggered_inputs(938, [576, 590, 603], ["nx1", "nx5", "nx8"], 95, 48)
        bot.wire(1017, 590, 1111, 590)
        labels.append((1060, 590, "F1"))

        # Apply all signal labels
        for lx, ly, txt in labels:
            bot.put_text(lx, ly, txt)

        # Title
        bot.put_text(535, 30, "Lucrarea de laborator Nr. 3 (Partea I) - Varianta 7: Codificator 4 3 2 1 (SI-NU)")
        bot.put_text(535, 48, "F4=(4,5,6,7,8,9) | F3=(3,7,8,9) | F2=(2,6,9) | F1=(1,5,8)")

        # Verify live with digit 7 (x7 = 1 -> F4 F3 F2 F1 = 1 1 0 0)
        bot.click(538, ys[7] + 3, wait=0.15)  # x7 -> 1
        bot.cmd(13957, wait=0.15)  # Clear Unknowns
        bot.cmd(13394, wait=0.35)  # Run
        lw.screenshot_logicworks(with_grid=False, out_name="lab3_var7_part1_verify.png")

        bot.save_as(OUT_PART1)
        print(f"Part I saved: {OUT_PART1} (exists={OUT_PART1.exists()}, size={OUT_PART1.stat().st_size if OUT_PART1.exists() else 0})")
    finally:
        proc.terminate()
        time.sleep(0.6)


def build_part2() -> None:
    """Part II: 7-Segment BCD Decoder 8 4 3 (-2) (NAND-only)."""
    proc = subprocess.Popen([str(lw.LW_EXE)], cwd=str(lw.LW_EXE.parent))
    try:
        time.sleep(2.3)
        win = lw._find_lw_window()
        lw._bring_to_front(win, maximize=True)
        time.sleep(0.35)
        bot = LWBot(win._hWnd)

        in_ys = [100, 180, 260, 340]  # x4(8), x3(4), x2(3), x1(-2)
        in_names = ["x4", "x3", "x2", "x1"]

        # Place inputs & 4 NAND-2 inverters
        bot.place_many("Binary Switch", [(550, y) for y in in_ys])
        bot.place_many("NAND-2", [(650, y) for y in in_ys])

        # Place 7-Seg Disp - Red on bottom-left at (620, 540) (-180, +260 from calib 800,280 -> L=578)
        bot.place_many("7-Seg Disp - Red", [(620, 540)])

        # Level-1 NAND gates (t1..t10) at y=80..620 step 60
        l1_ys = [80 + 60 * i for i in range(10)]
        bot.place_many("NAND-2", [(830, l1_ys[i]) for i in range(8)])   # t1..t8 (-20 from 850 -> L=791, R=870)
        bot.place_many("NAND-3", [(840, l1_ys[8]), (840, l1_ys[9])])    # t9, t10 (+240 from 600 -> L=798, R=877)

        # Level-2 output NAND gates (a..g) at y=100..580 step 80
        bot.place_many("NAND-4", [(1050, 100), (1050, 580)])                              # a, g (+300 from 750 -> L=1011, R=1090)
        bot.place_many("NAND-3", [(1060, 180), (1060, 260), (1060, 340), (1060, 500)])    # b, c, d, f (+460 from 600 -> L=1018, R=1097)
        bot.place_many("NAND-2", [(1050, 420)])                                           # e (+200 from 850 -> L=1011, R=1090)

        bot.pointer()
        labels: list[tuple[int, int, str]] = []

        # Wire 4 inputs & inverters
        for y, nm in zip(in_ys, in_names):
            bot.wire(570, y + 3, 595, y + 3)
            bot.wire_path([(595, y + 3), (595, y - 4), (611, y - 4)])
            bot.wire_path([(595, y + 3), (595, y + 10), (611, y + 10)])
            bot.wire(690, y + 3, 735, y + 3)
            labels.append((582, y + 3, nm))
            labels.append((712, y + 3, f"n{nm}"))

        # Wire Level-1 gates t1..t8 (NAND-2 @ 830, y: in=[y-4, y+10] at x=791, out=y+3 at x=870)
        l1_specs_2 = [
            (0, ["nx3", "nx1"]),
            (1, ["x3", "x1"]),
            (2, ["x3", "x2"]),
            (3, ["nx3", "x2"]),
            (4, ["x3", "nx2"]),
            (5, ["nx3", "nx2"]),
            (6, ["nx2", "x1"]),
            (7, ["nx2", "nx1"]),
        ]
        for idx, ins in l1_specs_2:
            y = l1_ys[idx]
            labels += bot.wire_staggered_inputs(791, [y - 4, y + 10], ins, 68, 34)
            bot.wire(870, y + 3, 912, y + 3)
            labels.append((892, y + 3, f"t{idx + 1}"))

        # Wire Level-1 gates t9, t10 (NAND-3 @ 840, y: in=[y-4, y+10, y+23] at x=798, out=y+10 at x=877)
        for idx, ins in [(8, ["x3", "x2", "x1"]), (9, ["nx3", "x2", "nx1"])]:
            y = l1_ys[idx]
            labels += bot.wire_staggered_inputs(798, [y - 4, y + 10, y + 23], ins, 68, 34)
            bot.wire(877, y + 10, 918, y + 10)
            labels.append((898, y + 10, f"t{idx + 1}"))

        # Wire Level-2 output gates a..g
        # a: NAND-4 @ (1050, 100) -> in x=1011, ys=[83, 96, 110, 123], out=(1090, 103)
        labels += bot.wire_staggered_inputs(1011, [83, 96, 110, 123], ["nx4", "t1", "t2", "t3"], 76, 38)
        bot.wire(1090, 103, 1145, 103)
        labels.append((1120, 103, "a"))

        # b: NAND-3 @ (1060, 180) -> in x=1018, ys=[176, 190, 203], out=(1097, 190)
        labels += bot.wire_staggered_inputs(1018, [176, 190, 203], ["x1", "t4", "t5"], 76, 38)
        bot.wire(1097, 190, 1145, 190)
        labels.append((1120, 190, "b"))

        # c: NAND-3 @ (1060, 260) -> in x=1018, ys=[256, 270, 283], out=(1097, 270)
        labels += bot.wire_staggered_inputs(1018, [256, 270, 283], ["nx4", "nx2", "x1"], 76, 38)
        bot.wire(1097, 270, 1145, 270)
        labels.append((1120, 270, "c"))

        # d: NAND-3 @ (1060, 340) -> in x=1018, ys=[336, 350, 363], out=(1097, 350)
        labels += bot.wire_staggered_inputs(1018, [336, 350, 363], ["nx4", "t1", "t2"], 76, 38)
        bot.wire(1097, 350, 1145, 350)
        labels.append((1120, 350, "d"))

        # e: NAND-2 @ (1050, 420) -> in x=1011, ys=[416, 430], out=(1090, 423)
        labels += bot.wire_staggered_inputs(1011, [416, 430], ["t6", "t7"], 76, 38)
        bot.wire(1090, 423, 1145, 423)
        labels.append((1120, 423, "e"))

        # f: NAND-3 @ (1060, 500) -> in x=1018, ys=[496, 510, 523], out=(1097, 510)
        labels += bot.wire_staggered_inputs(1018, [496, 510, 523], ["nx4", "t8", "t9"], 76, 38)
        bot.wire(1097, 510, 1145, 510)
        labels.append((1120, 510, "f"))

        # g: NAND-4 @ (1050, 580) -> in x=1011, ys=[563, 576, 590, 603], out=(1090, 583)
        labels += bot.wire_staggered_inputs(1011, [563, 576, 590, 603], ["nx4", "t2", "t5", "t10"], 76, 38)
        bot.wire(1090, 583, 1145, 583)
        labels.append((1120, 583, "g"))

        # Wire 7-Seg Disp - Red @ (620, 540): left pins at x=578, ys=[496(dot), 510(g), 523(f), 536(e), 550(d), 563(c), 576(b), 590(a)]
        labels += bot.wire_staggered_inputs(
            578, [510, 523, 536, 550, 563, 576, 590], ["g", "f", "e", "d", "c", "b", "a"], 62, 30
        )

        # Apply all pink signal labels
        for lx, ly, txt in labels:
            bot.put_text(lx, ly, txt)

        # Title
        bot.put_text(535, 25, "Lucrarea de laborator Nr. 3 (Partea II) - Varianta 7: Decodificator 7 segmente 8 4 3 (-2) (SI-NU)")
        bot.put_text(535, 43, "Intrari: x4(8), x3(4), x2(3), x1(-2) | Afisaj: 7-Seg Disp - Red (activ pe 1)")

        # Verify live with digit 5 = 0111 (x3=1, x2=1, x1=1) -> 7-Seg should display '5'!
        bot.click(538, 183, wait=0.10)  # x3 -> 1
        bot.click(538, 263, wait=0.10)  # x2 -> 1
        bot.click(538, 343, wait=0.10)  # x1 -> 1
        bot.cmd(13957, wait=0.15)
        bot.cmd(13394, wait=0.35)
        lw.screenshot_logicworks(with_grid=False, out_name="lab3_var7_part2_verify5.png")

        # Also test digit 9 = 1011 (toggle x4->1, x3->0) -> 7-Seg should display '9'!
        bot.click(538, 103, wait=0.10)  # x4 -> 1
        bot.click(538, 183, wait=0.10)  # x3 -> 0
        time.sleep(0.25)
        lw.screenshot_logicworks(with_grid=False, out_name="lab3_var7_part2_verify9.png")

        bot.save_as(OUT_PART2)
        print(f"Part II saved: {OUT_PART2} (exists={OUT_PART2.exists()}, size={OUT_PART2.stat().st_size if OUT_PART2.exists() else 0})")
    finally:
        proc.terminate()
        time.sleep(0.6)


if __name__ == "__main__":
    build_part1()
    build_part2()
    print("ALL DONE!")
