"""Build Lab 4 Variant 17 (4-bit Register, D Flip-Flops, NAND-only: Parallel Load & Cyclic Shift Left) in LogicWorks 4.0."""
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

OUTPUT_CCT = Path(r"D:\SCC\Lab4_Var17_Registru_D.cct")


class LWAutomator:
    def __init__(self, main_hwnd: int):
        self.main_hwnd = main_hwnd
        self.canvas_hwnd = 0
        self.listbox_hwnd = 0
        self.parts_dlg_hwnd = 0
        self._discover_children()
        self.part_index = self._index_parts()

    def _discover_children(self) -> None:
        children = []
        win32gui.EnumChildWindows(
            self.main_hwnd,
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
            raise RuntimeError(
                f"Failed to locate LogicWorks child controls: canvas={self.canvas_hwnd}, "
                f"listbox={self.listbox_hwnd}, parts_dlg={self.parts_dlg_hwnd}"
            )

    def _index_parts(self) -> dict[str, int]:
        count = win32gui.SendMessage(self.listbox_hwnd, win32con.LB_GETCOUNT, 0, 0)
        mapping: dict[str, int] = {}
        for i in range(count):
            length = win32gui.SendMessage(self.listbox_hwnd, win32con.LB_GETTEXTLEN, i, 0)
            buf = ctypes.create_unicode_buffer(length + 2)
            ctypes.windll.user32.SendMessageW(self.listbox_hwnd, win32con.LB_GETTEXT, i, buf)
            name = buf.value
            if name not in mapping:
                mapping[name] = i
        return mapping

    def cmd(self, cid: int, wait: float = 0.12) -> None:
        win32gui.PostMessage(self.main_hwnd, win32con.WM_COMMAND, cid, 0)
        time.sleep(wait)

    def pointer_mode(self) -> None:
        self.cmd(13384, wait=0.06)

    def text_mode(self) -> None:
        self.cmd(13002, wait=0.06)

    def select_part(self, part_name: str) -> None:
        if part_name not in self.part_index:
            raise KeyError(f"Part '{part_name}' not found in LogicWorks Parts List.")
        idx = self.part_index[part_name]
        win32gui.SendMessage(self.listbox_hwnd, win32con.LB_SETCURSEL, idx, 0)
        ctrl_id = win32gui.GetDlgCtrlID(self.listbox_hwnd)
        wparam = (win32con.LBN_DBLCLK << 16) | (ctrl_id & 0xFFFF)
        win32gui.PostMessage(self.parts_dlg_hwnd, win32con.WM_COMMAND, wparam, self.listbox_hwnd)
        time.sleep(0.16)

    def click(self, cx: int, cy: int, wait: float = 0.08) -> None:
        lp = win32api.MAKELONG(int(cx), int(cy))
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_MOUSEMOVE, 0, lp)
        time.sleep(0.02)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp)
        time.sleep(0.025)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_LBUTTONUP, 0, lp)
        time.sleep(wait)

    def place_parts(self, part_name: str, coords: list[tuple[int, int]]) -> None:
        self.select_part(part_name)
        for cx, cy in coords:
            self.click(cx, cy, wait=0.09)
        self.pointer_mode()

    def wire(self, x1: int, y1: int, x2: int, y2: int) -> None:
        """Drag a single wire segment in Pointer mode starting at a pin tip or existing wire node."""
        lp1 = win32api.MAKELONG(int(x1), int(y1))
        lp2 = win32api.MAKELONG(int(x2), int(y2))
        xm, ym = (int(x1) + int(x2)) // 2, (int(y1) + int(y2)) // 2
        lpm = win32api.MAKELONG(xm, ym)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_MOUSEMOVE, 0, lp1)
        time.sleep(0.02)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lp1)
        time.sleep(0.025)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_MOUSEMOVE, win32con.MK_LBUTTON, lpm)
        time.sleep(0.025)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_MOUSEMOVE, win32con.MK_LBUTTON, lp2)
        time.sleep(0.025)
        win32gui.PostMessage(self.canvas_hwnd, win32con.WM_LBUTTONUP, 0, lp2)
        time.sleep(0.06)

    def wire_path(self, pts: list[tuple[int, int]]) -> None:
        for i in range(len(pts) - 1):
            self.wire(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])

    def _find_canvas_edit(self, before_hwnds: set[int]) -> int:
        after = []
        win32gui.EnumChildWindows(
            self.main_hwnd,
            lambda h, r: r.append((h, win32gui.GetClassName(h))),
            after,
        )
        for h, cls in after:
            if h not in before_hwnds and cls == "Edit":
                return h
        return 0

    def put_text(self, cx: int, cy: int, text: str) -> bool:
        before = []
        win32gui.EnumChildWindows(self.main_hwnd, lambda h, r: r.append(h), before)
        before_set = set(before)

        self.text_mode()
        self.click(cx, cy, wait=0.12)
        eh = self._find_canvas_edit(before_set)
        if not eh:
            self.pointer_mode()
            return False
        for ch in text:
            win32gui.PostMessage(eh, win32con.WM_CHAR, ord(ch), 0)
            time.sleep(0.012)
        win32gui.PostMessage(eh, win32con.WM_KEYDOWN, win32con.VK_RETURN, 0)
        win32gui.PostMessage(eh, win32con.WM_KEYUP, win32con.VK_RETURN, 0)
        time.sleep(0.08)
        self.pointer_mode()
        return True

    def save_as(self, path: Path) -> None:
        if path.exists():
            path.unlink()
        self.cmd(57604, wait=0.5)
        dlgs = []
        win32gui.EnumWindows(
            lambda h, r: r.append(h)
            if win32gui.IsWindowVisible(h) and win32gui.GetClassName(h) == "#32770"
            else None,
            dlgs,
        )
        if not dlgs:
            raise RuntimeError("Save Design dialog did not appear.")
        dh = dlgs[0]
        edit_h = win32gui.GetDlgItem(dh, 1152)
        btn_h = win32gui.GetDlgItem(dh, 1)
        win32gui.SendMessage(edit_h, win32con.WM_SETTEXT, 0, str(path))
        time.sleep(0.15)
        win32gui.PostMessage(dh, win32con.WM_COMMAND, 1, btn_h)
        time.sleep(0.6)


def main() -> None:
    proc = subprocess.Popen([str(lw.LW_EXE)], cwd=str(lw.LW_EXE.parent))
    try:
        time.sleep(2.5)
        win = lw._find_lw_window()
        lw._bring_to_front(win, maximize=True)
        time.sleep(0.4)

        bot = LWAutomator(win._hWnd)

        # 4 bit-rows spaced by 140px (exact multiple of 20px = 3 LogicWorks grid units!)
        # Row i: Q3 (MSB), Q2, Q1, Q0 (LSB)
        rows = [
            ("3", "Q2", 120),
            ("2", "Q1", 260),
            ("1", "Q0", 400),
            ("0", "Q3", 540),  # Cyclic shift left: Q0 <- Q3
        ]

        # 1. Place 13 NAND-2 gates (3 per bit + 1 inverter for notS)
        nand_coords = []
        for _, _, y0 in rows:
            nand_coords.append((710, y0 - 20))  # Gate A: out=(750, y0-17), in1=(671, y0-24), in2=(671, y0-10)
            nand_coords.append((710, y0 + 20))  # Gate B: out=(750, y0+23), in1=(671, y0+16), in2=(671, y0+30)
            nand_coords.append((850, y0))       # Gate C: out=(890, y0+3),  in1=(811, y0-4),  in2=(811, y0+10)
        nand_coords.append((710, 680))          # Inverter: in1=(671, 676), in2=(671, 690), out=(750, 683)
        bot.place_parts("NAND-2", nand_coords)

        # 2. Place 4 D Flip-Flops: D=(971, y0+3), C=(971, y0+30), Q=(1037, y0+3), S=(1005, y0-30), R=(1005, y0+62)
        bot.place_parts("D Flip Flop", [(1010, y0 + 14) for _, _, y0 in rows])

        # 3. Place 4 Binary Probes: bottom pin at (1131, y0+3)
        bot.place_parts("Binary Probe", [(1130, y0 - 14) for _, _, y0 in rows])

        # 4. Place 7 Binary Switches: D3..D0 aligned with Gate A in1 (y0-24), plus S, NotCLR, SET1 at bottom
        sw_coords = [(550, y0 - 24) for _, _, y0 in rows] + [
            (550, 677),   # S: out=(570, 676)
            (1010, 677),  # NotCLR: out=(1030, 676)
            (1130, 677),  # SET1: out=(1150, 676)
        ]
        bot.place_parts("Binary Switch", sw_coords)

        # 5. Place Clock: out=(877, 676)
        bot.place_parts("Clock", [(850, 684)])

        # 6. Wire EVERY connection in Pointer mode (each drag starts on a pin tip and stops cleanly!)
        bot.pointer_mode()

        # First draw the vertical CLK rail in exact per-row segments so every T-junction snaps & joins!
        bot.wire_path([
            (877, 676),
            (930, 676),
            (930, 570),
            (930, 430),
            (930, 290),
            (930, 150),
        ])

        for bit, q_prev, y0 in rows:
            # D_i switch out (570, y0-24) -> Gate A in1 (671, y0-24)
            bot.wire(570, y0 - 24, 671, y0 - 24)
            # Gate A in2 (671, y0-10) -> left stub to (620, y0-10) [notS]
            bot.wire(671, y0 - 10, 620, y0 - 10)
            # Gate B in1 (671, y0+16) -> left stub to (600, y0+16) [S]
            bot.wire(671, y0 + 16, 600, y0 + 16)
            # Gate B in2 (671, y0+30) -> left stub to (625, y0+30) [q_prev]
            bot.wire(671, y0 + 30, 625, y0 + 30)

            # Gate A out (750, y0-17) -> Gate C in1 (811, y0-4)
            bot.wire_path([(750, y0 - 17), (780, y0 - 17), (780, y0 - 4), (811, y0 - 4)])
            # Gate B out (750, y0+23) -> Gate C in2 (811, y0+10)
            bot.wire_path([(750, y0 + 23), (780, y0 + 23), (780, y0 + 10), (811, y0 + 10)])

            # Gate C out (890, y0+3) -> DFF D pin (971, y0+3)
            bot.wire(890, y0 + 3, 971, y0 + 3)

            # DFF C pin (971, y0+30) -> left to CLK vertical rail (930, y0+30) (creates junction dot!)
            bot.wire(971, y0 + 30, 930, y0 + 30)

            # DFF S pin (1005, y0-30) -> short stub up to (1005, y0-43) [SET1]
            bot.wire(1005, y0 - 30, 1005, y0 - 43)
            # DFF R pin (1005, y0+62) -> short stub down to (1005, y0+75) [NotCLR]
            bot.wire(1005, y0 + 62, 1005, y0 + 75)

            # DFF Q pin (1037, y0+3) -> Binary Probe in pin (1131, y0+3)
            bot.wire(1037, y0 + 3, 1131, y0 + 3)

        # Control wires at bottom
        # S switch out (570, 676) -> Inv NAND in1 (671, 676)
        bot.wire(570, 676, 671, 676)
        # Tie Inv NAND in2 (671, 690) to S line at (650, 676)
        bot.wire_path([(671, 690), (650, 690), (650, 676)])
        # Inv NAND out (750, 683) -> (800, 683) [notS]
        bot.wire(750, 683, 800, 683)

        # NotCLR switch out (1030, 676) -> (1085, 676)
        bot.wire(1030, 676, 1085, 676)
        # SET1 switch out (1150, 676) -> (1205, 676)
        bot.wire(1150, 676, 1205, 676)

        # 7. Label all signal wires (clicking directly on each wire turns label PINK & connects matching nets!)
        for bit, q_prev, y0 in rows:
            bot.put_text(615, y0 - 24, f"D{bit}")
            bot.put_text(640, y0 - 10, "notS")
            bot.put_text(612, y0 + 16, "S")
            bot.put_text(648, y0 + 30, q_prev)
            bot.put_text(1005, y0 - 38, "SET1")
            bot.put_text(1005, y0 + 70, "NotCLR")
            bot.put_text(1080, y0 + 3, f"Q{bit}")

        bot.put_text(610, 676, "S")
        bot.put_text(775, 683, "notS")
        bot.put_text(905, 676, "CLK")
        bot.put_text(1055, 676, "NotCLR")
        bot.put_text(1175, 676, "SET1")

        # Title at top of sheet
        bot.put_text(535, 30, "Lucrarea de laborator Nr. 4 - Varianta 17: Registru 4 biti (D, SI-NU)")
        bot.put_text(535, 48, "S=0: Incarcare paralela (D3..D0) | S=1: Deplasare ciclica stanga (Q3<-Q2<-Q1<-Q0<-Q3)")

        # 8. Set switches to verify BOTH modes:
        # SET1 = 1, NotCLR = 1, D0 = 1 (so D3 D2 D1 D0 = 0001), S = 0 (Parallel Load)
        bot.click(1118, 676)  # SET1 -> 1
        bot.click(998, 676)   # NotCLR -> 1
        bot.click(538, 519)   # D0 -> 1

        # Reset & Run simulation briefly in Parallel Load mode (S=0) -> Q3 Q2 Q1 Q0 should become 0 0 0 1!
        bot.cmd(13956, wait=0.15)  # Reset Simulation
        bot.cmd(13957, wait=0.15)  # Clear Unknowns
        bot.cmd(13394, wait=0.5)   # Run
        lw.screenshot_logicworks(with_grid=False, out_name="lab4_var17_load.png")

        # Switch S = 1 (Cyclic Shift Left) -> Q3 Q2 Q1 Q0 rotates 0001 -> 0010 -> 0100 -> 1000 -> 0001!
        bot.click(538, 676)   # S -> 1
        time.sleep(0.35)
        # Step a few times so we catch a non-0001 shifted state cleanly!
        lw.screenshot_logicworks(with_grid=False, out_name="lab4_var17_shift.png")

        # Save .cct file
        bot.save_as(OUTPUT_CCT)
        print(f"Saved circuit to {OUTPUT_CCT} (exists={OUTPUT_CCT.exists()}, size={OUTPUT_CCT.stat().st_size if OUTPUT_CCT.exists() else 0})")
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
