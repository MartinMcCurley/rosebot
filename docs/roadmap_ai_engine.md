# Project Rose: AI Engine & Decision Making (Tasks 3-5)

## 🧠 Phase 2: AI Intelligence & Decision Making

### 🔧 Task 3: Data Extraction Layer

**Priority**: High | **Status**: Not Started | **Estimated Time**: 2-3 weeks

#### Subtasks:
- [ ] **3.1 Memory Reading Infrastructure**
  - [ ] Implement C# memory reader using `Reloaded.Memory`
  - [ ] Create intelligent offset manager with auto-discovery integration
  - [ ] Implement adaptive pointer chain resolution
  - [ ] Add memory access error handling and recovery
  - [ ] **Files**: `src/Rose.Core/Memory/MemoryReader.cs`, `SmartOffsetManager.cs`

- [ ] **3.2 Data Models & Serialization**
  - [ ] Define C# data structures for game entities
  - [ ] Create Protocol Buffer definitions for gRPC communication
  - [ ] Implement JSON serialization for complex objects
  - [ ] **Files**: `src/Rose.Core/Models/`, `src/Rose.Core/Protos/`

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
  - [ ] **Files**: `src/Rose.Core/Communication/GrpcServer.cs`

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

### 🎲 Task 4: Rule-Based Valuation & Decision Engine

**Priority**: High | **Status**: Not Started | **Estimated Time**: 3-4 weeks

#### Subtasks:
- [ ] **4.1 Player Valuation Algorithm**
  - [ ] Implement core valuation formula: `EstimatedValue = BaseFactor * f(CA, PA, AgeCurve) * Modifiers`
  - [ ] Create age curve functions (youth prospects vs. peak vs. declining)
  - [ ] Add position-specific value modifiers
  - [ ] Include contract status in valuations
  - [ ] **File**: `src/rose_ai/ai/valuation_engine.py`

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
  - [ ] **File**: `src/rose_ai/ai/llm_interface.py`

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

## 📊 Progress Summary

### Phase 2 Goals
- [ ] Data extraction layer can read player/club information in real-time with auto-recovery
- [ ] gRPC communication between C# and Python components works flawlessly
- [ ] Rose can evaluate players and make transfer decisions
- [ ] Rule-based logic covers squad selection and basic tactics
- [ ] LLM integration provides intelligent explanations and overrides
- [ ] Decision confidence scoring system is functional

### Success Criteria
- [ ] Rose can make intelligent management decisions using both rules and LLM
- [ ] Data extraction is reliable and self-healing
- [ ] Decision engine covers all major management domains
- [ ] LLM augmentation enhances decision quality without breaking the flow

**Previous**: See `roadmap_foundation.md` for Foundation tasks  
**Next**: See `roadmap_execution.md` for Action Execution tasks 