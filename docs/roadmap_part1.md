# Project Gary: AI Football Manager Opponent - Development Tasks

## 🎯 Project Overview & Objectives

**Goal**: Develop an AI-controlled manager for Football Manager 2024 that can autonomously take over team management duties and compete against human players.

**Core Requirements:**
- [x] Windows 10/11 x64 environment with admin privileges
- [x] FM24 installed and accessible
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
  - [ ] Test hotkey detection with FM24 running
  - [ ] **Acceptance Criteria**: Reliably detect hotkey presses while FM24 is active

- [ ] **1.2 UI Automation Detection (Secondary Method)**
  - [ ] Use `FlaUI` to identify FM24 "Continue" button properties programmatically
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
- **Files to Create**: `src/gary_ai/core/turn_detection.py`, `src/Gary.Core/TurnDetection/`
- **Configuration**: Add turn detection settings to config system

---

### 🔍 Task 2: Automated Memory Discovery System

**Priority**: Critical | **Status**: Not Started | **Estimated Time**: 3-4 weeks

#### Subtasks:
- [ ] **2.1 Enhanced Memory Scanner Development**
  - [ ] Extend existing `memory_scanner.py` with advanced algorithms
  - [ ] Implement multi-threaded scanning for performance
  - [ ] Add statistical analysis for pattern identification
  - [ ] Create memory region classification system
  - [ ] **Files**: `scripts/advanced_memory_scanner.py`, `src/gary_ai/memory/`

- [ ] **2.2 Pattern Recognition & Heuristics**
  - [ ] **Value Pattern Analysis**:
    - [ ] Detect integer ranges typical for game stats (0-200 for CA/PA)
    - [ ] Identify age patterns (15-50 for players)
    - [ ] Find currency patterns for financial data
    - [ ] Recognize percentage patterns (0-100 for fitness, morale)
  
  - [ ] **Data Structure Detection**:
    - [ ] Identify player object patterns in memory
    - [ ] Find array/list structures containing multiple players
    - [ ] Detect club data structures
    - [ ] Map UI state variables

  - [ ] **Contextual Analysis**:
    - [ ] Correlate memory changes with known UI interactions
    - [ ] Track value changes during gameplay
    - [ ] Identify stable vs. volatile memory regions

- [ ] **2.3 Automated Pointer Chain Discovery**
  - [ ] Implement recursive pointer scanning algorithm
  - [ ] Use breadth-first search for optimal pointer paths
  - [ ] Validate pointer chains across game restarts automatically
  - [ ] Score pointer reliability using statistical methods
  - [ ] **Acceptance Criteria**: 90%+ automatic pointer discovery success rate

- [ ] **2.4 AOB (Array of Bytes) Signature Generation**
  - [ ] Create automated AOB signature extraction
  - [ ] Generate signatures around discovered memory locations
  - [ ] Test signature uniqueness and stability
  - [ ] Build signature-based fallback scanning
  - [ ] **Deliverable**: `data/offsets/fm24_signatures.json`

- [ ] **2.5 Machine Learning Pattern Recognition**
  - [ ] **Training Data Collection**:
    - [ ] Record memory snapshots during known game states
    - [ ] Label memory regions with their data types
    - [ ] Create training dataset for ML models
  
  - [ ] **Model Development**:
    - [ ] Train classifier for memory region identification
    - [ ] Implement clustering for similar data patterns
    - [ ] Use neural networks for complex pattern recognition
    - [ ] **Libraries**: scikit-learn, TensorFlow Lite

- [ ] **2.6 Automated Validation & Testing**
  - [ ] Create automated offset validation system
  - [ ] Implement continuous monitoring of discovered offsets
  - [ ] Build regression testing for memory patterns
  - [ ] Add confidence scoring for all discoveries
  - [ ] **Target**: 95%+ accuracy vs. known game values

- [ ] **2.7 Community Knowledge Integration**
  - [ ] Research existing FM24 memory research (without tools)
  - [ ] Document community findings and patterns
  - [ ] Create knowledge base of known memory structures
  - [ ] **Deliverable**: `docs/memory_patterns.md`

#### Technical Requirements:
- **Tools**: Custom-built Python/C# memory analysis suite
- **Libraries**: `numpy`, `scipy`, `scikit-learn` for analysis
- **Output Format**: JSON offset maps following established schema
- **Performance**: Sub-5 minute discovery time for core offsets

#### Custom Memory Discovery Algorithms:

**Algorithm 1: Smart Value Scanning**
```python
def smart_value_scan(target_value, data_type, context_hints):
    """
    Enhanced scanning using contextual information
    - Use game state context to narrow search regions
    - Apply statistical filtering to reduce false positives
    - Cross-reference with known data patterns
    """
```

**Algorithm 2: Differential Analysis**
```python
def differential_memory_analysis():
    """
    Compare memory snapshots across different game states
    - Take snapshots before/after known actions
    - Identify changed regions automatically
    - Correlate changes with expected data modifications
    """
```

**Algorithm 3: Structure Recognition**
```python
def detect_data_structures():
    """
    Identify object-oriented memory layouts
    - Find repeating patterns indicating arrays/objects
    - Detect vtable pointers and class structures
    - Map object relationships and hierarchies
    """
```

---

### 🔧 Task 3: Data Extraction Layer

**Priority**: High | **Status**: Not Started | **Estimated Time**: 2-3 weeks

#### Subtasks:
- [ ] **3.1 Memory Reading Infrastructure**
  - [ ] Implement C# memory reader using `Reloaded.Memory`
  - [ ] Create intelligent offset manager with auto-discovery integration
  - [ ] Implement adaptive pointer chain resolution
  - [ ] Add memory access error handling and recovery
  - [ ] **Files**: `src/Gary.Core/Memory/MemoryReader.cs`, `SmartOffsetManager.cs`

- [ ] **3.2 Data Models & Serialization**
  - [ ] Define C# data structures for game entities
  - [ ] Create Protocol Buffer definitions for gRPC communication
  - [ ] Implement JSON serialization for complex objects
  - [ ] **Files**: `src/Gary.Core/Models/`, `src/Gary.Core/Protos/`

- [ ] **3.3 Intelligent Data Extraction**
  - [ ] Implement auto-discovery of player array structures
  - [ ] Create smart caching with change detection
  - [ ] Add data validation using expected ranges
  - [ ] Implement fallback mechanisms for offset failures
  - [ ] **Acceptance Criteria**: Read full squad (25+ players) in <100ms

- [ ] **3.4 gRPC Communication Setup**
  - [ ] Define gRPC service contracts (.proto files)
  - [ ] Implement C# gRPC server for data streaming
  - [ ] Create Python gRPC client for AI consumption
  - [ ] **Files**: `src/Gary.Core/Communication/GrpcServer.cs`

- [ ] **3.5 Self-Healing Memory System**
  - [ ] Implement automatic offset re-discovery on failures
  - [ ] Create memory pattern drift detection
  - [ ] Add automatic system recovery mechanisms
  - [ ] Build offset confidence monitoring
  - [ ] **Performance Target**: <5% CPU usage with auto-recovery

- [ ] **3.6 Integration Testing**
  - [ ] Test memory reading with live FM24 instance
  - [ ] Validate data accuracy against in-game displays
  - [ ] Performance testing under various game scenarios
  - [ ] Test auto-recovery under simulated offset failures
  - [ ] **Acceptance Criteria**: 99%+ data accuracy vs. game UI

#### Technical Requirements:
- **Languages**: C# for memory reading, Python for AI logic
- **Libraries**: `Reloaded.Memory`, `gRPC`, `Google.Protobuf`
- **Performance**: Sub-100ms response times with auto-discovery capability

---

## 🧠 Phase 2: AI Intelligence & Decision Making

### 🎲 Task 4: Rule-Based Valuation & Decision Engine

**Priority**: High | **Status**: Not Started | **Estimated Time**: 3-4 weeks

#### Subtasks:
- [ ] **4.1 Player Valuation Algorithm**
  - [ ] Implement core valuation formula: `EstimatedValue = BaseFactor * f(CA, PA, AgeCurve) * Modifiers`
  - [ ] Create age curve functions (youth prospects vs. peak vs. declining)
  - [ ] Add position-specific value modifiers
  - [ ] Include contract status in valuations
  - [ ] **File**: `src/gary_ai/ai/valuation_engine.py`

- [ ] **4.2 Decision Domains Implementation**
  - [ ] **Squad Selection**:
    - [ ] Lineup optimizer based on CA, fitness, morale
    - [ ] Formation selection logic
    - [ ] Captaincy and set-piece assignment
  
  - [ ] **Transfer Market**:
    - [ ] "Moneyball" undervalued player identification
    - [ ] Sell-high opportunity detection
    - [ ] Contract renewal prioritization
    
  - [ ] **Training & Development**:
    - [ ] Youth player development focus
    - [ ] Training intensity optimization
    - [ ] Loan decision making

- [ ] **4.3 Configurable Weights System**
  - [ ] Implement adjustable decision weights in configuration
  - [ ] Create preset strategy profiles (attacking, defensive, youth-focused)
  - [ ] Add real-time weight adjustment capabilities
  - [ ] **Config**: Extend `config/default.json` with decision parameters

- [ ] **4.4 Unit Testing & Validation**
  - [ ] Create comprehensive test suite for valuation logic
  - [ ] Test edge cases (free agents, retiring players, etc.)
  - [ ] Benchmark against known FM community valuations
  - [ ] **Target**: 80%+ test coverage for decision engine

#### Technical Requirements:
- **Language**: Python with NumPy for calculations
- **Testing**: pytest with property-based testing
- **Configuration**: JSON-based weight and parameter system

---

### 🤖 Task 5: LLM Augmentation

**Priority**: Medium | **Status**: Not Started | **Estimated Time**: 2-3 weeks

#### Subtasks:
- [ ] **5.1 LLM Integration Framework**
  - [ ] Implement OpenAI API client with error handling
  - [ ] Add local LLM support (Ollama integration)
  - [ ] Create fallback mechanisms when LLM unavailable
  - [ ] **File**: `src/gary_ai/ai/llm_interface.py`

- [ ] **5.2 Prompt Engineering**
  - [ ] Design game state JSON schema for LLM context
  - [ ] Create prompt templates for different scenarios
  - [ ] Implement Chain-of-Thought prompting patterns
  - [ ] **Deliverable**: `data/prompts/` directory with template library

- [ ] **5.3 Context Management**
  - [ ] Implement token counting and context window management
  - [ ] Create game state summarization for large contexts
  - [ ] Add selective context inclusion based on relevance
  - [ ] **Performance**: Stay within token limits (4k-128k depending on model)

- [ ] **5.4 LLM Usage Modes**
  - [ ] **Advisory Mode**: LLM reviews and explains rule-based decisions
  - [ ] **Override Mode**: LLM can override low-confidence decisions
  - [ ] **Explanation Mode**: Generate human-readable decision logs
  - [ ] **Qualitative Decisions**: Handle subjective choices (captaincy, team talks)

- [ ] **5.5 Performance & Cost Optimization**
  - [ ] Benchmark response times for different models
  - [ ] Implement caching for similar game states
  - [ ] Add cost tracking for API usage
  - [ ] **Target**: <30 seconds per decision with <$1/hour operating cost

#### Technical Requirements:
- **APIs**: OpenAI, Anthropic, local Ollama
- **Caching**: Redis or simple file-based caching
- **Monitoring**: Token usage and cost tracking

---

## 🎮 Phase 3: Action Execution & UI Automation

### 🖱️ Task 6: Action Executor

**Priority**: High | **Status**: Not Started | **Estimated Time**: 3-4 weeks

#### Subtasks:
- [ ] **6.1 Automated UI Element Discovery**
  - [ ] Use FlaUI to programmatically identify FM24 UI elements
  - [ ] Create smart element locator with multiple fallback strategies
  - [ ] Build automated UI mapping system
  - [ ] **Deliverable**: `docs/ui_element_map.md`

- [ ] **6.2 Action Primitives**
  - [ ] Implement basic actions: click, type, key press, mouse movement
  - [ ] Add intelligent waiting mechanisms for element availability
  - [ ] Create retry logic with exponential backoff
  - [ ] **Files**: `src/gary_ai/automation/action_primitives.py`

- [ ] **6.3 Page Object Model (POM)**
  - [ ] Create page objects for major FM24 screens:
    - [ ] Squad screen
    - [ ] Transfer market
    - [ ] Contract negotiations
    - [ ] Tactics screen
    - [ ] Continue/processing screen
  - [ ] **Directory**: `src/gary_ai/automation/pages/`

- [ ] **6.4 YAML Action Recipes**
  - [ ] Design YAML schema for action sequences
  - [ ] Implement recipe parser and executor
  - [ ] Create library of common action patterns
  - [ ] **Files**: `data/actions/*.yaml`, recipe engine

- [ ] **6.5 Error Handling & Recovery**
  - [ ] Implement screenshot capture on failures
  - [ ] Add navigation recovery to known "safe" screens
  - [ ] Create action validation and rollback mechanisms
  - [ ] **Robustness**: 95%+ success rate for standard actions

- [ ] **6.6 Safety & Speed Controls**
  - [ ] Implement human-like input timing (200-800ms delays)
  - [ ] Add "safe mode" for observation-only operation
  - [ ] Create emergency stop mechanisms
  - [ ] **Safety**: Never break game state or cause crashes

#### Technical Requirements:
- **Libraries**: `FlaUI` (C#), `pydirectinput` (Python)
- **Architecture**: Cross-language integration via gRPC
- **Testing**: Automated UI testing with mock game screens

---

## 📊 Task Progress Tracking

### Completed ✅
- [x] Development environment setup
- [x] Project structure and build system
- [x] Core dependency installation
- [x] Automated memory scanner foundation
- [x] Configuration system framework

### In Progress 🔄
- [ ] Turn detection implementation
- [ ] Custom memory discovery system development
- [ ] Advanced pattern recognition algorithms

### Upcoming 📅
- [ ] Data extraction layer with auto-discovery
- [ ] Rule-based decision engine
- [ ] LLM integration
- [ ] UI automation framework

### Future Phases 🔮
- [ ] Orchestration & state machine (Phase 4)
- [ ] GUI application development (Phase 4)
- [ ] Performance optimization (Phase 5)
- [ ] Testing & validation (Phase 5)

---

## 🎯 Success Criteria

**Phase 1 Complete When:**
- [ ] Gary can reliably detect when it's his turn to act
- [ ] Custom memory discovery system can automatically find 90%+ of required offsets
- [ ] Data extraction layer can read player/club information in real-time with auto-recovery
- [ ] gRPC communication between C# and Python components works flawlessly

**Phase 2 Complete When:**
- [ ] Gary can evaluate players and make transfer decisions
- [ ] Rule-based logic covers squad selection and basic tactics
- [ ] LLM integration provides intelligent explanations and overrides
- [ ] Decision confidence scoring system is functional

**Phase 3 Complete When:**
- [ ] Gary can execute decisions through automated UI interactions
- [ ] Action sequences are reliable and human-like
- [ ] Error recovery mechanisms prevent game state corruption
- [ ] End-to-end workflow from turn detection to action completion works

**Project Success:**
- [ ] Gary can play a full season autonomously
- [ ] Performance is competitive with human players
- [ ] System is stable and doesn't crash FM24
- [ ] Memory discovery system adapts to game updates automatically
- [ ] GUI provides clear insight into Gary's decision-making process

---

## 🛠️ Custom Memory Discovery Advantages

**Self-Contained**: No external tool dependencies, making deployment simpler

**Adaptive**: Automatically adjusts to game updates and patches

**Intelligent**: Uses ML and statistical analysis for better pattern recognition

**Performance**: Optimized for speed with multi-threaded scanning

**Robust**: Self-healing system with automatic recovery mechanisms

**Maintainable**: Pure code-based approach that's easier to debug and extend 