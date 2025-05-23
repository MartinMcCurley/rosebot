# 8. Task 7: Orchestration & State Machine

This module is Rose's central coordinator, managing the operational flow using a Finite State Machine (FSM).

Architectural Approach:
*   Asynchronous programming (Python's `asyncio`, C#'s `async/await`) is recommended for I/O-bound tasks to keep the application responsive.

FSM States:
*   Idle/Waiting: Rose is dormant, awaiting trigger. Low-frequency data polling if any.
*   Activation/Preparation: Trigger detected; gather initial data, ensure game is ready.
*   Data Analysis/Decide/Plan: Update data, run decision engine (rules + optional LLM) to create a list of actions.
*   Execution: Perform planned actions sequentially using the Action Executor. Handle action failures. Log steps.
*   Handoff/Finish: Complete actions, optionally trigger game continuation, return to Idle state.

Concurrency & Shared Data:
*   Use locks or thread-safe structures for data shared between threads (e.g., data polling and decision logic). Pause polling during critical computations if necessary.

Logging & Visualization:
*   The orchestrator logs state transitions and actions to the console/file and the GUI.

Conceptual Code:
*   Pseudo-code for an orchestration loop with FSM states.

Next Actions:
*   Design the detailed FSM states and transitions for Rose's operational cycle.
*   Implement the core orchestration logic using asynchronous programming patterns.
*   Integrate calls to Turn Detection, Data Extraction, Decision Engine, LLM Augmentation, and Action Executor modules.
*   Implement robust state management and control flow between modules.
*   Develop mechanisms for inter-thread/inter-process communication if modules are in separate processes/threads.

# 9. Robustness: Crash Handling and Recovery

Ensure Rose can handle errors, game crashes, or desynchronization gracefully.

*   Game Crash/Exit: Detect if FM24 closes or crashes (e.g., `ReadProcessMemory` fails, process handle invalid). Rose should stop automation and notify the user.
*   Rose Crash: Implement auto-save functionality in FM24 before major actions (e.g., simulate save hotkey or menu interaction). Consider backing up save files programmatically.
*   Memory Desynchronization (Game Patches): Detect impossible data values. Alert user if offsets fail. Store offsets configurably for easy updates. Consider AOB-based re-scan routines.
*   Error Handling: Use `try/except` (Python) or `try/catch` (C#) for critical operations. Log errors and attempt safe recovery or abortion of current action/turn.
*   Resynchronization Logic: If UI context is lost, attempt to navigate to a known "home" screen in FM24 before retrying or aborting. Use checkpoints to verify action outcomes.
*   Input Speed: Keep input simulation at human-like speeds to avoid overwhelming the game.
*   Testing & Safe Mode: Test thoroughly on a non-critical save. Include a "safe mode" where Rose only suggests actions without executing them.

# 10. Performance Considerations

Ensure Rose doesn't degrade FM24 performance or user experience.

*   Memory Reading Overhead: Limit scope of data (e.g., current squad + shortlist). Read data in chunks if possible. Perform reads during game idle times. A few hundred targeted reads should be negligible.
*   CPU Usage: Rose's heuristics are trivial. LLM (if local) is the main potential CPU/RAM consumer. Allow disabling or configuring LLM model size. Pre-load local models.
*   Multithreading & GUI Performance: Offload heavy operations (memory reads, LLM calls) from the GUI thread to keep it responsive.
*   Input Lag: Insert small delays between simulated inputs (e.g., `pydirectinput.PAUSE` or manual `time.sleep()`). Rose's turn taking a few seconds to ~30s is acceptable.
*   Logging Overhead: Log strategic information, not every single data point read.
*   Measurement: Instrument code to measure time taken by different stages to identify bottlenecks.

# 11. GUI Application & Visualization

Create a GUI for Rose for configuration, real-time monitoring, and control.

Framework Choice:
*   Python: `PyQt5`/`PySide6` for a rich interface.
*   C#: WPF for a rich interface, potentially with XAML.

Key GUI Components:
*   Main Dashboard: Show current state (Idle, Deciding, etc.), text log of actions and decisions.
*   Data View Panels: Display squad players with key stats (CA, PA, age, value, Rose's computed score/decision) in a table.
*   LLM Interaction Panel: (Optional) Show LLM prompts and responses/advice.
*   Controls: Settings for LLM usage, heuristic weights, pause/stop Rose, manual step-through mode.
*   Visualizations: (Nice-to-have) Graphs like "Value vs Ability" scatter plots.
*   Notifications: For important events like errors or auto-saves.
*   User Experience: Keep GUI minimal; consider "Always on top" option. A separate window is preferred over complex in-game overlays.

# 12. Tools, Libraries, and Project Structure

Summarize tools, dependencies, and a potential project layout.

Core Tools & Libraries:
*   Memory Analysis: Advanced custom memory scanner with ML-based pattern recognition.
*   Memory Reading: `Reloaded.Memory` (C#), `pymem` / `ctypes` (Python).
*   Input Simulation: `pydirectinput` (Python), `SendInput` (C#).
*   UI Automation (Element ID & Fallback Control): `FlaUI` (C#), `pywinauto` (Python).
*   GUI Framework: `PyQt`/`PySide` (Python), WPF (C#).
*   LLM Interaction: `openai` Python library, `ollama` (CLI or HTTP API).
*   Hotkey Management: `pynput`/`keyboard` (Python), `RegisterHotKey` (C#).
*   Logging: Python's `logging` module.

Conceptual Project Structure (Python Example):
```
RoseCoManager/
├─ README.md
├─ requirements.txt
├─ src/
│  ├─ main.py                # GUI App Entry Point [cite: 951]
│  ├─ memory_reader.py       # Memory scanning/reading [cite: 952]
│  ├─ data_structures.py     # Player/Team data classes [cite: 952]
│  ├─ decision_engine.py     # Heuristics, valuation [cite: 952]
│  ├─ llm_interface.py       # LLM API calls [cite: 952]
│  ├─ input_controller.py    # Mouse/keyboard simulation [cite: 952]
│  ├─ orchestrator.py        # State machine, coordination [cite: 953]
│  └─ gui/                   # GUI code [cite: 953]
│       ├─ gui_main.py       # Main window, layouts [cite: 953]
│       ├─ gui_views.py      # Custom widgets/dialogs [cite: 953]
│       └─ resources/        # UI assets [cite: 954]
├─ offsets/
│  └─ fm24_offsets.json    # Discovered memory offsets [cite: 954]
├─ scripts/                  # Utility scripts [cite: 954]
├─ docs/                     # Documentation [cite: 955]
└─ tests/                    # Unit tests [cite: 955]
``` 