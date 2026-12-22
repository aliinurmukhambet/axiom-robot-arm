# AXIOM · Gesture-controlled robot arm

![AXIOM transfer cell in Blender EEVEE](preview.png)

Move a two-link arm with one hand, tune its joint controllers, or watch it transfer a case between illuminated docks. The simulation runs in Blender. Camera control is optional and runs locally on macOS.

## First run

1. Download the repository as a ZIP and extract it. Keep the files together.
2. Open **AXIOM.blend** in Blender 5.3.1. In the **Scripting** workspace, select **AXIOM_Live.py** in the Text Editor. Review the code, then click **Run Script**. Repeat after reopening the file.
3. Return to **Layout**. Hover over the viewport, press **N**, and select **AXIOM**.
4. Click **Pick + Place**. The gripper should lift the case from B, carry it to A, release it and retract. Click again to reverse the transfer.

The embedded script and the standalone Python source match at release. If you edit the external source, reload it in the Text Editor before running it. The simulator works without an MCP client or webcam.

## Experiments

| Control | What to watch |
| --- | --- |
| Oscillate / Damped | Compare a 30° shoulder step at two damping settings. The graph keeps the low-damping trace for comparison. |
| Circle / Figure 8 | Orange marks the desired path. Cyan traces the wrist. Adjust the loop period, then stop to restore the pose. |
| Auto Tune | Compares the current gains with 40 alternatives at the selected period. It scores mean path RMS error plus 18% of the worst peak error. Undo Tune restores the previous gains. |
| Reset cell | Returns the cargo to A. Use before starting another transfer if a sequence is interrupted. |

The 0.9 m and 0.7 m links move in the X–Z plane. A Blender timer advances the model in 1/120 s simulation steps. Each joint uses a torque-limited PID controller with derivative on angular velocity. Gravity, coupled inertias and contact forces are omitted. The gripper attaches the case programmatically. These gains are for the simulation only.

## Optional one-hand control

Tested on Apple Silicon with Python 3.14. In Terminal, change to this folder and run:

```bash
bash setup.sh
```

The script creates a local Python environment, installs dependencies, downloads Google's MediaPipe hand model, verifies its SHA-256 digest and runs a blank-frame check. Expect **MODEL_OK**. The check does not open the webcam.

Stop any path or cargo sequence, then click **Start Camera** and allow camera access. Keep the full palm visible inside the preview. Move left/right or up/down to steer. Lower the wrist near a dock, pinch thumb and index finger to grab, raise the case, move to the opposite dock, lower it and open your hand. A fist or lost tracking pauses movement. Press **Esc** in the preview or **Stop Camera** in Blender to exit.

The helper sends gesture labels, normalized coordinates and timestamps to Blender through a local pipe. It does not record or upload frames. If the preview says **SHOW PALM**, move closer and improve lighting. If you move the project, recreate the virtual environment in its new location.

## Camera-free verification

From the project directory on macOS:

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --disable-autoexec AXIOM.blend --python-exit-code 1 -P verify.py
```

This checks scene dependencies, compares embedded and external code, runs the eight transfer stages and verifies release. It leaves the saved scene untouched.

## Optional MCP inspection

With [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) connected locally, use the scene inspection and viewport tools for visual checks. Once the script is running, this read-only Python expression reports joint angles, gains and wrist error:

```python
import bpy
print(bpy.app.driver_namespace['AXIOM_live']['telemetry']())
```

Keep the add-on bound to localhost. Its Python execution tool can modify the open scene.

