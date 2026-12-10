"""Build Lab 3 Variant 17 with textbook-clean continuous bus wiring (Part I: Encoder 8 6 (-1)(-4), Part II: 7-Seg Decoder 4 2 2 1)."""
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, r"D:\SCC\logicworks-gui-mcp")
import server as lw
from build_lab3_var7 import LWBot

REAL_DESKTOP = Path(r"C:\Users\AdyZGR\OneDrive\Desktop")
OUT_PART1 = REAL_DESKTOP / "Lab3_Var17_Codificator_86m1m4.cct"
OUT_PART2 = REAL_DESKTOP / "Lab3_Var17_Decodificator_7seg_4221.cct"


def rail_x(base: int, k: int) -> int:
    """Exact 2-grid-unit (13.333px) spacing on LogicWorks grid."""
    return round(base + k * 40.0 / 3.0)


def draw_vertical_rail_from_source(bot: LWBot, bx: int, y_src: int, all_ys: set[int]) -> None:
    """Draw vertical bus rail outward (up & down) starting from an existing wire endpoint (bx, y_src)."""
    up_ys = sorted([y for y in all_ys if y < y_src], reverse=True)
    down_ys = sorted([y for y in all_ys if y > y_src])
    if up_ys:
        bot.wire_path([(bx, y_src)] + [(bx, y) for y in up_ys])
    if down_ys:
        bot.wire_path([(bx, y_src)] + [(bx, y) for y in down_ys])


def build_part1_clean() -> None:
    """Part I (Var 17): Continuously wired Encoder 8 6 (-1)(-4) with 9-rail vertical bus."""
    proc = subprocess.Popen([str(lw.LW_EXE)], cwd=str(lw.LW_EXE.parent))
    try:
        time.sleep(2.3)
        win = lw._find_lw_window()
        lw._bring_to_front(win, maximize=True)
        time.sleep(0.35)
        bot = LWBot(win._hWnd)

        ys = [80 + 60 * i for i in range(10)]  # x0..x9: 80..620
        out_ys = [160, 300, 440, 580]          # F4(8), F3(6), F2(-1), F1(-4)

        bot.place_many("Binary Switch", [(550, y) for y in ys])          # R=570
        bot.place_many("NAND-2", [(650, y) for y in ys[1:]])             # L=611, R=690
        bot.place_many("NAND-5", [(970, y) for y in out_ys])             # L=931, R=1010
        bot.place_many("Binary Probe", [(1110, y - 20) for y in out_ys]) # B=(1111, y+3)

        bot.pointer()
        labels: list[tuple[int, int, str]] = []

        bus_x = {i: rail_x(730, i - 1) for i in range(1, 10)}
        out_specs = [
            ("F4", 160, [3, 4, 7, 8, 9]),  # weight 8
            ("F3", 300, [1, 2, 5, 6, 9]),  # weight 6
            ("F2", 440, [1, 3, 5, 7, 9]),  # weight -1
            ("F1", 580, [1, 2, 3, 4, 9]),  # weight -4
        ]
        rail_ys: dict[int, set[int]] = {i: {ys[i] + 3} for i in range(1, 10)}
        for _, y, ins in out_specs:
            for py, sig in zip([y - 24, y - 10, y + 3, y + 16, y + 30], ins):
                rail_ys[sig].add(py)

        # 1. Wire x0 stub & x1..x9 switches -> tied NAND-2 inverters -> horizontal tap to bus_x[i] FIRST!
        bot.wire(570, ys[0] + 3, 620, ys[0] + 3)
        labels.append((595, ys[0] + 3, "x0"))

        for i in range(1, 10):
            y = ys[i]
            bot.wire(570, y + 3, 595, y + 3)
            bot.wire_path([(595, y + 3), (595, y - 4), (611, y - 4)])
            bot.wire_path([(595, y + 3), (595, y + 10), (611, y + 10)])
            bot.wire(690, y + 3, bus_x[i], y + 3)
            # Draw vertical bus rail outward (up & down) starting from existing wire endpoint (bus_x[i], y+3)!
            draw_vertical_rail_from_source(bot, bus_x[i], y + 3, rail_ys[i])
            labels.append((580, y + 3, f"x{i}"))

        # 2. Wire all 20 NAND-5 inputs straight horizontally left into their exact bus rail (auto-creates junction dots!)
        for fname, y, ins in out_specs:
            for py, sig in zip([y - 24, y - 10, y + 3, y + 16, y + 30], ins):
                bot.wire(931, py, bus_x[sig], py)
            bot.wire(1010, y + 3, 1111, y + 3)
            labels.append((1060, y + 3, fname))

        time.sleep(0.5)
        for lx, ly, txt in labels:
            bot.put_text(lx, ly, txt)

        bot.put_text(535, 22, "Lucrarea de laborator Nr. 3 (Partea I) - Varianta 17: Codificator 8 6 (-1)(-4) (SI-NU)")
        bot.put_text(535, 40, "F4(8)=(3,4,7,8,9) | F3(6)=(1,2,5,6,9) | F2(-1)=(1,3,5,7,9) | F1(-4)=(1,2,3,4,9)")

        # Live verification: x3 = 1 -> F4 F3 F2 F1 = 1 0 1 1 (8 - 1 - 4 = 3)
        bot.click(538, ys[3] + 3, wait=0.15)
        bot.cmd(13957, wait=0.15)
        bot.cmd(13394, wait=0.35)
        lw.screenshot_logicworks(with_grid=False, out_name="lab3_var17_part1_clean.png")

        bot.save_as(OUT_PART1)
        print(f"Part I saved: {OUT_PART1} (size={OUT_PART1.stat().st_size if OUT_PART1.exists() else 0})")
    finally:
        proc.terminate()
        time.sleep(0.6)


def build_part2_clean() -> None:
    """Part II (Var 17): Left-to-right continuously wired 7-Seg Decoder 4 2 2 1 -> 7-Seg Disp - Red on the right!"""
    proc = subprocess.Popen([str(lw.LW_EXE)], cwd=str(lw.LW_EXE.parent))
    try:
        time.sleep(2.3)
        win = lw._find_lw_window()
        lw._bring_to_front(win, maximize=True)
        time.sleep(0.35)
        bot = LWBot(win._hWnd)

        in_ys = [120, 220, 320, 420]
        in_names = ["x4", "x3", "x2", "x1"]

        bot.place_many("Binary Switch", [(530, y) for y in in_ys])  # R=550
        bot.place_many("NAND-2", [(630, y) for y in in_ys])         # L=591, R=670

        # Level-1: 7 x NAND-2 at cx=830 (L=791, R=870)
        l1_order = [
            ("t4", 100, ("x4", "nx3")),
            ("t6", 180, ("x3", "x2")),
            ("t7", 260, ("nx2", "nx1")),
            ("t5", 340, ("x4", "nx1")),
            ("t1", 420, ("nx3", "nx1")),
            ("t2", 500, ("x2", "x1")),
            ("t3", 580, ("x3", "x1")),
        ]
        bot.place_many("NAND-2", [(830, y) for _, y, _ in l1_order])

        # Level-2: Ordered g, f, e, d, c, b, a from TOP to BOTTOM (zero crossings into 7-Seg Disp!)
        bot.place_many("NAND-3", [(1040, 100), (1040, 180), (1040, 420), (1040, 500), (1040, 580)])  # g, f, c, b, a
        bot.place_many("NAND-2", [(1030, 260)])  # e
        bot.place_many("NAND-4", [(1030, 340)])  # d

        # 7-Seg Disp - Red on FAR RIGHT at (1180, 340) -> L=1138, R=1218
        bot.place_many("7-Seg Disp - Red", [(1180, 340)])

        bot.pointer()
        labels: list[tuple[int, int, str]] = []

        # --- BUS 1: 8 vertical input rails at 683..777 ---
        in_bus_order = ["x4", "nx4", "x3", "nx3", "x2", "nx2", "x1", "nx1"]
        in_bus_x = {nm: rail_x(683, idx) for idx, nm in enumerate(in_bus_order)}
        in_rail_ys: dict[str, set[int]] = {nm: set() for nm in in_bus_order}
        for y, nm in zip(in_ys, in_names):
            in_rail_ys[nm].add(y + 30)
            in_rail_ys[f"n{nm}"].add(y + 3)
        for _, y, (s1, s2) in l1_order:
            in_rail_ys[s1].add(y - 4)
            in_rail_ys[s2].add(y + 10)

        # Wire 4 switches & inverters into Bus 1 FIRST, then draw each vertical rail outward from its wire endpoint!
        for y, nm in zip(in_ys, in_names):
            bot.wire(550, y + 3, 575, y + 3)
            bot.wire_path([(575, y + 3), (575, y - 4), (591, y - 4)])
            bot.wire_path([(575, y + 3), (575, y + 10), (591, y + 10)])
            # x_i drops cleanly to empty channel y+30 below inverter and reaches in_bus_x[nm]
            bot.wire_path([(575, y + 10), (575, y + 30), (in_bus_x[nm], y + 30)])
            draw_vertical_rail_from_source(bot, in_bus_x[nm], y + 30, in_rail_ys[nm])
            # nx_i goes straight from inverter out to in_bus_x[f"n{nm}"]
            bot.wire(670, y + 3, in_bus_x[f"n{nm}"], y + 3)
            draw_vertical_rail_from_source(bot, in_bus_x[f"n{nm}"], y + 3, in_rail_ys[f"n{nm}"])
            labels.append((560, y + 3, nm))
            # Label nx_i on a clean spot (just right of inverter out, at y+3)
            labels.append((676, y + 3, f"n{nm}"))

        # Wire Level-1 inputs horizontally left into Bus 1!
        for _, y, (s1, s2) in l1_order:
            bot.wire(791, y - 4, in_bus_x[s1], y - 4)
            bot.wire(791, y + 10, in_bus_x[s2], y + 10)

        # --- BUS 2: 7 vertical rails for t1..t7 at 883..963 ---
        # Put bottom-going signals (t1, t2, t3) on LEFT (883, 897, 910) and top signals (t4, t6, t7, t5) on RIGHT (923..963)
        # so y=420 (gate c) has 80px of open space on the right for clean staggered nx3, x2, nx1!
        t_bus_order = ["t1", "t2", "t3", "t4", "t6", "t7", "t5"]
        t_bus_x = {nm: rail_x(883, idx) for idx, nm in enumerate(t_bus_order)}
        t_src_y = {nm: y + 3 for nm, y, _ in l1_order}
        t_rail_ys: dict[str, set[int]] = {nm: {y + 3} for nm, y, _ in l1_order}

        # Level-2 specs (note b has t3 in middle pin so x4 & nx2 are 27px apart -> zero label collision!)
        l2_specs = [
            ("g", "NAND-3", 100, [(96, "t4"), (110, "t5"), (123, "nx2")]),
            ("f", "NAND-3", 180, [(176, "t4"), (190, "t6"), (203, "t7")]),
            ("e", "NAND-2", 260, [(256, "t1"), (270, "t5")]),
            ("d", "NAND-4", 340, [(323, "t4"), (336, "t5"), (350, "t1"), (363, "t2")]),
            ("c", "NAND-3", 420, [(416, "nx3"), (430, "x2"), (443, "nx1")]),
            ("b", "NAND-3", 500, [(496, "x4"), (510, "t3"), (523, "nx2")]),
            ("a", "NAND-3", 580, [(576, "nx4"), (590, "t1"), (603, "t2")]),
        ]
        for _, _, _, pins in l2_specs:
            for py, sig in pins:
                if sig in t_rail_ys:
                    t_rail_ys[sig].add(py)

        # Wire Level-1 outputs to Bus 2 FIRST, then draw each vertical rail outward from its wire endpoint!
        for nm, y, _ in l1_order:
            bot.wire(870, y + 3, t_bus_x[nm], y + 3)
            draw_vertical_rail_from_source(bot, t_bus_x[nm], y + 3, t_rail_ys[nm])

        # Wire Level-2 inputs: t-signals wire continuously to Bus 2; direct single-literal taps get spacious clean stubs!
        for seg, gtype, y, pins in l2_specs:
            lx_pin = 998 if gtype == "NAND-3" else 991
            for idx, (py, sig) in enumerate(pins):
                if sig in t_bus_x:
                    bot.wire(lx_pin, py, t_bus_x[sig], py)
                else:
                    if seg == "c":
                        # 80px clear space from 918..998!
                        stub_end = 925 if (idx % 2 == 0) else 965
                        bot.wire(lx_pin, py, stub_end, py)
                        labels.append((stub_end + 14, py, sig))
                    else:
                        # Single isolated stub (g: nx2, b: x4 & nx2 separated by 27px, a: nx4) -> 970..998
                        bot.wire(lx_pin, py, 972, py)
                        labels.append((982, py, sig))

        # --- SYMMETRICAL ZERO-CROSSING FAN-IN FROM LEVEL-2 (g..a) INTO 7-SEG DISP - RED (L=1138)! ---
        seg_routes = [
            ("g", 1077, 110, 1097, 310),
            ("f", 1077, 190, 1110, 323),
            ("e", 1070, 263, 1123, 336),
            ("d", 1070, 343, 1110, 350),
            ("c", 1077, 430, 1123, 363),
            ("b", 1077, 510, 1110, 376),
            ("a", 1077, 590, 1097, 390),
        ]
        for seg, rx, sy, fx, ty in seg_routes:
            bot.wire_path([(rx, sy), (fx, sy), (fx, ty), (1138, ty)])
            labels.append((rx + 10, sy, seg))

        time.sleep(0.5)
        for lx, ly, txt in labels:
            bot.put_text(lx, ly, txt)

        bot.put_text(530, 22, "Lucrarea de laborator Nr. 3 (Partea II) - Varianta 17: Decodificator 7 segmente 4 2 2 1 (SI-NU)")
        bot.put_text(530, 40, "Intrari: x4(4), x3(2), x2(2), x1(1) -> Afisaj: 7-Seg Disp - Red (activ pe 1)")

        # Live verification: digit 5 = 1001 (x4=1, x1=1 -> 4+1=5) -> displays bright red '5'!
        bot.click(518, in_ys[0] + 3, wait=0.10)  # x4 -> 1
        bot.click(518, in_ys[3] + 3, wait=0.10)  # x1 -> 1
        bot.cmd(13957, wait=0.15)
        bot.cmd(13394, wait=0.35)
        lw.screenshot_logicworks(with_grid=False, out_name="lab3_var17_part2_clean.png")

        bot.save_as(OUT_PART2)
        print(f"Part II saved: {OUT_PART2} (size={OUT_PART2.stat().st_size if OUT_PART2.exists() else 0})")
    finally:
        proc.terminate()
        time.sleep(0.6)


if __name__ == "__main__":
    build_part1_clean()
    build_part2_clean()
    print("POLISHED VARIANT 17 CIRCUITS SAVED!")
