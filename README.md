# LogicWorks 4.0 GUI MCP Server (`logicworks-gui`)

An MCP (Model Context Protocol) server for automating **LogicWorks 4.0** on Windows using Win32 window/control messaging (`PrintWindow`, `SendMessage`/`PostMessage`) and PyAutoGUI.

## Features / Tools
- `launch_logicworks(circuit_path="")` — Launch LogicWorks 4.0 (optionally opening a `.cct` file).
- `focus_logicworks(maximize=True)` — Bring LogicWorks to the foreground and return its window bounds.
- `screenshot_logicworks(with_grid=True, grid_step=50, out_name="screen.png")` — Capture the LogicWorks window via Win32 `PrintWindow` (with optional coordinate grid).
- `list_logicworks_libraries()` — List installed `.clf` part libraries.
- `lw_list_parts(keyword="")` — Search part names in the active Parts Palette.
- `lw_place_part(part_name, canvas_x, canvas_y)` — Select a part from the Parts Palette and place it on the schematic canvas.
- `lw_draw_signal(x1, y1, x2, y2)` — Draw a signal wire between two canvas coordinates.
- `lw_label_signal(canvas_x, canvas_y, text)` — Label a wire or place free text on the schematic.
- `lw_build_batch(parts, wires, labels, save_path="")` — Place parts, draw wires, add labels, and save a `.cct` file in a single batch call.
- `lw_sim_control(action)` — Control simulation (`run`, `step`, `reset`, `clear_unknowns`).
- `lw_click`, `lw_drag`, `lw_wire_path`, `lw_keys`, `lw_type`, `lw_scroll` — Low-level GUI interaction helpers.
- `backup_cct(path)` — Create a timestamped backup of a `.cct` file.

## Requirements
- Windows 10/11 with **LogicWorks 4.0**
- Python 3.10+

```bash
pip install -r requirements.txt
```

## MCP Configuration (`mcp_config.json`)
```json
{
  "mcpServers": {
    "logicworks-gui": {
      "command": "path\\to\\.venv\\Scripts\\python.exe",
      "args": [
        "path\\to\\logicworks-gui-mcp\\server.py"
      ]
    }
  }
}
```
