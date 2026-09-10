> **Status note (September 2026).** These roadmap files predate the memory
> breakthrough and describe a plan that has been overtaken. Tasks 1-3 (process
> hooking, memory discovery, data extraction) are DONE, by a different and much
> better route than the one planned here - see `memory_mapping_player_attributes.md`
> and the repository `CLAUDE.md`. The C#/gRPC architecture below was never built
> and is not needed; Rose-bot runs as a stdlib Python server with a browser UI.
> Treat these files as a record of intent, not as instructions.

# Project Rose: Complete Development Roadmap Index

## 📁 Roadmap Navigation

This comprehensive roadmap has been split into manageable files (each under 200 lines) for better organization and easier reading.

### **Phase 1-3: Core Development**
1. **[Foundation & Infrastructure](roadmap_foundation.md)** _(~120 lines)_
   - Task 0: Development Environment Setup ✅
   - Task 1: Process Hooking & Turn Detection 🔄
   - Task 2: Automated Memory Discovery System 🔄

2. **[AI Engine & Decision Making](roadmap_ai_engine.md)** _(~150 lines)_
   - Task 3: Data Extraction Layer
   - Task 4: Rule-Based Valuation & Decision Engine
   - Task 5: LLM Augmentation

3. **[Action Execution & Progress](roadmap_execution.md)** _(~140 lines)_
   - Task 6: Action Executor
   - Complete Task Progress Tracking
   - Overall Success Criteria

### **Phase 4-6: Advanced Systems**
4. **[Orchestration & Advanced Systems](roadmap_orchestration.md)** _(~160 lines)_
   - Task 7: Orchestration & State Machine
   - Task 8: Robustness & Recovery Systems
   - Task 9: Performance Optimization

5. **[GUI & Infrastructure](roadmap_ui_tools.md)** _(~180 lines)_
   - Task 10: GUI Application & Visualization
   - Task 11: Tools, Libraries & Project Structure
   - Enhanced Project Structure

---

## 🎯 Quick Project Overview

**Goal**: Develop Rose, an AI-controlled manager for Football Manager 2026 that can autonomously take over team management duties and compete against human players.

### **Current Status**
- ✅ **Completed**: Development environment, project structure, Memory Scanner MVP (Task 2.1)
- 🔄 **In Progress**: Turn detection (Task 1), memory discovery subtasks 2.2-2.5 (Task 2)
- 📅 **Next**: Data extraction layer, decision engine, LLM integration

### **Key Features**
- **Self-Contained**: Custom memory discovery with no external tool dependencies
- **Intelligent**: ML-based pattern recognition and decision making
- **Robust**: Self-healing systems with automatic recovery
- **Transparent**: Real-time GUI showing decision-making process
- **Safe**: Extensive error handling and safe operation modes

### **Technical Stack**
- **C# (.NET 8.0)**: Memory reading, UI automation (Rose.Core)
- **Python 3.10+**: AI logic, decision engine, orchestration (rose_ai)
- **gRPC**: Inter-process communication
- **Custom Algorithms**: Memory discovery, pattern recognition, ML classification

---

## 🗂️ File Organization Benefits

### **Why Split into Smaller Files?**
1. **Readability**: Each file focuses on specific phases/tasks
2. **Manageability**: Files under 200 lines are easier to read and edit
3. **Navigation**: Clear separation of concerns and progress tracking
4. **Collaboration**: Multiple developers can work on different aspects
5. **AI-Friendly**: Better for AI assistants that read first 200 lines

### **File Size Summary**
- `roadmap_foundation.md`: ~120 lines (Tasks 0-2)
- `roadmap_ai_engine.md`: ~150 lines (Tasks 3-5)  
- `roadmap_execution.md`: ~140 lines (Task 6 + Progress)
- `roadmap_orchestration.md`: ~160 lines (Tasks 7-9)
- `roadmap_ui_tools.md`: ~180 lines (Tasks 10-11)
- `roadmap_index.md`: ~80 lines (This file)

**Total**: ~830 lines across 6 focused files vs. 2 large files (963 lines)

---

## 📊 Development Phases

### **Phase 1: Foundation** (Tasks 0-2)
Set up development environment, implement turn detection, and create custom memory discovery system.

### **Phase 2: AI Intelligence** (Tasks 3-5)  
Build data extraction layer, implement decision engine, and integrate LLM capabilities.

### **Phase 3: Action Execution** (Task 6)
Create UI automation system for executing Rose's decisions in FM26.

### **Phase 4: Orchestration** (Tasks 7-9)
Implement state machine, robustness systems, and performance optimization.

### **Phase 5: User Interface** (Task 10)
Develop comprehensive GUI for monitoring and controlling Rose.

### **Phase 6: Infrastructure** (Task 11)
Complete testing framework, build system, and documentation.

---

**Start Here**: Begin with [Foundation & Infrastructure](roadmap_foundation.md) for Tasks 0-2. 