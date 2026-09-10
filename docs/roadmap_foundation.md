# Project Rose: Foundation & Infrastructure (Tasks 0-2)

## 🎯 Project Overview & Objectives

**Goal**: Develop an AI-controlled manager for Football Manager 2026 that can autonomously take over team management duties and compete against human players.

**Core Requirements:**
- [x] Windows 10/11 x64 environment with admin privileges
- [x] FM26 installed and accessible
- [x] Real-time game state reading via memory access
- [ ] Rule-based decision engine with optional LLM augmentation
- [ ] Automated UI interaction for executing decisions
- [ ] GUI for monitoring AI decision-making process

---

## 🚀 Phase 1: Foundation & Infrastructure

### ✅ Task 0: Development Environment Setup
- [x] **Project Structure**: Create professional directory layout
- [x] **Version Control**: Initialize Git repository with proper .gitignore
- [x] **Python Environment**: Set up virtual environment with core dependencies
- [x] **C# Project**: Configure .NET 8.0 project with NuGet packages
- [x] **Testing Framework**: Configure pytest and xUnit for automated testing
- [x] **Code Quality**: Set up Black, isort, and linting tools
- [x] **Documentation**: Create README and setup guides

### 🔄 Task 1: Process Hooking & Turn Detection

**Priority**: High | **Status**: In Progress | **Estimated Time**: 1-2 weeks

#### Subtasks:
- [ ] **1.1 Hotkey Implementation (Primary Method)**
  - [ ] Implement global hotkey listener using `keyboard` library
  - [ ] Configure Ctrl+Space as default trigger combination
  - [ ] Add hotkey configuration to `config/default.json`
  - [ ] Test hotkey detection with FM26 running
  - [ ] **Acceptance Criteria**: Reliably detect hotkey presses while FM26 is active

- [ ] **1.2 UI Automation Detection (Secondary Method)**
  - [ ] Use `FlaUI` to identify FM26 "Continue" button properties programmatically
  - [ ] Implement C# service using FlaUI to monitor button state
  - [ ] Create polling mechanism (100-250ms intervals)
  - [ ] **Acceptance Criteria**: Detect when "Continue" button becomes enabled

- [ ] **1.3 Memory Flag Detection (Advanced)**
  - [ ] Use custom memory scanner to identify game processing state patterns
  - [ ] Implement automated pattern recognition for turn state changes
  - [ ] Create memory-based turn detection as fallback
  - [ ] **Acceptance Criteria**: Detect turn state changes via memory reading

#### Technical Requirements:
- **Libraries**: `keyboard`, `FlaUI.Core`, `FlaUI.UIA3`
- **Files to Create**: `src/rose_ai/core/turn_detection.py`, `src/Rose.Core/TurnDetection/`
- **Configuration**: Add turn detection settings to config system

---

### 🔍 Task 2: Automated Memory Discovery System

**Priority**: Critical | **Status**: In Progress | **Estimated Time**: 3-4 weeks

#### Subtasks:
- [x] **2.1 Memory Scanner MVP** -- COMPLETE
  - [x] Built `rose_scanner` package with clean modular architecture
  - [x] WinAPI bindings for process/memory access (`winapi.py`, `types.py`)
  - [x] Process attachment and enumeration (`process.py`)
  - [x] Memory region discovery and filtering (`regions.py`)
  - [x] Value scanning with multiple data types (`scanner.py`)
  - [x] FM26 offset definitions and known-address reads (`offsets.py`)
  - [x] Genie Scout HTML export parser for validation (`html_parser.py`)
  - [x] CLI interface for interactive use (`cli.py`, `__main__.py`)
  - **Files**: `RoseAI/src/rose_scanner/` package

- [ ] **2.2 Pattern Recognition & Heuristics**
  - [ ] Detect integer ranges typical for game stats (0-200 for CA/PA)
  - [ ] Identify age patterns (15-50 for players)
  - [ ] Find currency patterns for financial data
  - [ ] Recognize percentage patterns (0-100 for fitness, morale)
  - [ ] Identify player object patterns in memory
  - [ ] Find array/list structures containing multiple players
  - [ ] Detect club data structures and UI state variables

- [ ] **2.3 Automated Pointer Chain Discovery**
  - [ ] Implement recursive pointer scanning algorithm
  - [ ] Use breadth-first search for optimal pointer paths
  - [ ] Validate pointer chains across game restarts automatically
  - [ ] Score pointer reliability using statistical methods
  - [ ] **Acceptance Criteria**: 90%+ automatic pointer discovery success rate

- [ ] **2.4 AOB Signature Generation & ML Pattern Recognition**
  - [ ] Create automated AOB signature extraction
  - [ ] Generate signatures around discovered memory locations
  - [ ] Test signature uniqueness and stability
  - [ ] Train classifier for memory region identification
  - [ ] Implement clustering for similar data patterns
  - [ ] **Libraries**: scikit-learn, TensorFlow Lite

- [ ] **2.5 Automated Validation & Testing**
  - [ ] Create automated offset validation system
  - [ ] Implement continuous monitoring of discovered offsets
  - [ ] Build regression testing for memory patterns
  - [ ] Add confidence scoring for all discoveries
  - [ ] **Target**: 95%+ accuracy vs. known game values

#### Technical Requirements:
- **Tools**: Custom-built Python/C# memory analysis suite
- **Libraries**: `numpy`, `scipy`, `scikit-learn` for analysis
- **Output Format**: JSON offset maps following established schema
- **Performance**: Sub-5 minute discovery time for core offsets

---

## 📊 Progress Summary

### Completed ✅
- [x] Development environment setup (Task 0)
- [x] Memory Scanner MVP (Task 2.1) -- full `rose_scanner` package
- [x] Project structure and configuration

### In Progress 🔄
- [ ] Turn detection implementation (Task 1)
- [ ] Memory discovery system -- remaining subtasks 2.2-2.5 (Task 2)

### Success Criteria
- [ ] Rose can reliably detect when it's her turn to act
- [ ] Custom memory discovery system can automatically find 90%+ of required offsets
- [ ] System is self-contained with no external tool dependencies
- [ ] Memory discovery adapts automatically to game updates

**Next**: See `roadmap_ai_engine.md` for AI & Decision Engine tasks. 