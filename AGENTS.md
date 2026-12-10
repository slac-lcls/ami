# AMI Architecture Guide for AI Agents

This document provides a high-level overview of the AMI (Analysis Monitoring Interface) codebase to help AI agents navigate and understand the architecture.

---

## CRITICAL: Mandatory Plan Organization Policy

### ALL plans MUST be organized according to the directory structure standards documented below

**NEVER commit plans or documentation to the project root.** All plans, implementation summaries, design documents, and TODO files MUST be organized into `.opencode/plans/` following the feature directory structure.

### Before Committing ANY Documentation

1. **Check location**: Is this file in `.opencode/plans/` with proper structure?
   - ❌ WRONG: `/project-root/MY_IMPLEMENTATION_SUMMARY.md`
   - ✅ CORRECT: `.opencode/plans/feature-name/completed/implementation-summary.md`

2. **Check directory structure**: Does it follow the standards?
   - ✅ Feature directories for multi-plan features
   - ✅ `active/` with numbered priorities (01-, 02-, etc.)
   - ✅ `completed/` for finished work (no number prefix)
   - ✅ `research/` for analysis and failed approaches
   - ✅ README.md and 00-PRIORITY-ORDER.md for complex features

3. **Check naming**: Is it kebab-case without number prefixes (unless in active/)?
   - ❌ WRONG: `IMPLEMENTATION_COMPLETE_FEATURE.md`
   - ✅ CORRECT: `feature-implementation.md`

### When Creating New Plans

AI agents MUST:
- Ask user: "Should this be a new feature directory or added to existing one?"
- Create proper directory structure (README.md, 00-PRIORITY-ORDER.md, active/)
- Update main `.opencode/plans/README.md` to reference new feature
- Never leave orphaned .md files in project root

### Cleanup Responsibility

If you find unorganized plans in the project root:
1. **Ask the user** before reorganizing (don't assume!)
2. **Categorize by feature** - group related plans together
3. **Create feature directories** following the standards below
4. **Update documentation** - keep README.md files current
5. **Verify with user** before committing the reorganization

---

## CRITICAL: Code Formatting Policy

### ABSOLUTE RULE: Do Not Reformat Code

This project uses **black** (line-length=120) and **isort** (profile=black) as pre-commit hooks. All Python formatting is handled automatically at commit time. **AI agents MUST NOT make any formatting changes to code.**

### When Editing Python Files

**Only change the lines necessary to accomplish the task.** Diffs should be minimal and surgical.

**NEVER do any of the following:**
1. Change whitespace, indentation, or line breaks in existing code
2. Re-wrap lines to a different length
3. Change string quoting style (single vs double quotes)
4. Reorganize, reorder, or re-group import statements
5. Add or remove trailing commas or parentheses for style reasons
6. Reformat function signatures, argument lists, or dict/list literals you aren't otherwise modifying

**When using the Edit tool:**
- Keep `oldString` as small as possible -- only the lines that must change
- Keep `newString` matching the style of surrounding code
- If adding new code (functions, blocks), write it consistently with nearby code -- black will normalize it at commit time

### If You Notice Formatting Issues

**Leave them alone.** The pre-commit hooks will fix formatting automatically when the code is committed. Do not manually reformat code under any circumstances.

If the user asks you to run formatting, suggest:
```
pre-commit run --all-files
```

### Why This Policy Exists

Unnecessary formatting changes create noisy diffs that make pull requests difficult to review. Reviewers must distinguish functional changes from cosmetic ones, which wastes time and increases the risk of missing real bugs.

---

## Exception Handling

### Avoid Raising Generic `Exception`

When adding new code, raise the most specific exception type that fits, not a bare
`Exception`. This lets callers catch failure categories selectively and keeps
`Raises:` docstrings meaningful instead of just saying "Exception" (which tells
the caller nothing).

Prefer builtins where they fit:
- `KeyError` — a named thing (node, subgraph, terminal, feature, ...) wasn't found in a
  lookup/collection
- `FileNotFoundError` — a path on disk doesn't exist
- `ValueError` — malformed/invalid input, or a conflicting state (e.g. "already exists")
- `TypeError` — the wrong kind of object/node for the requested operation
- `RuntimeError` — called out of order / wrong state (e.g. before `apply_graph()`)

Only define a custom exception class when no builtin captures the semantics and
callers would meaningfully benefit from catching it specifically -- this should be
rare; don't reach for a custom class as the default pattern.

**❌ WRONG:**
```python
if node_name not in self.graph.nodes():
    raise Exception(f"Node '{node_name}' not found")
```

**✅ CORRECT:**
```python
if node_name not in self.graph.nodes():
    raise KeyError(f"Node '{node_name}' not found")
```

---

## CRITICAL: Testing and Commit Policy

### ABSOLUTE RULE: Never Commit Untested Code

**NO code changes may be committed to git without explicit user testing and approval.**

This is NON-NEGOTIABLE. No exceptions. No shortcuts.

### Before ANY Git Commit

1. **User MUST manually test** the changes
2. **User MUST explicitly approve** the commit
3. **User MUST verify** the implementation works as expected

### AI Agent Responsibilities

When implementation is complete:

**✅ DO THIS:**
1. Inform user that changes are ready for testing
2. Provide clear, specific testing instructions
3. List all files modified with line numbers
4. Suggest test commands or verification steps
5. Wait for explicit user confirmation before committing

**❌ NEVER DO THIS:**
1. Commit automatically after implementation
2. Assume tests passing means ready to commit
3. Skip manual user verification
4. Commit "on behalf of" the user
5. Use git commit without explicit user request

### Example Correct Workflow

```
Agent: ✅ Implementation complete! Here's what changed:

       Files Modified:
       - ami/graphkit_wrapper.py (lines 166-205)
       - tests/test_replace.py (added test_mismatch_inputs)

       Testing Instructions:
       1. Run existing tests: pytest tests/test_replace.py
       2. Run new test: pytest tests/test_replace.py::test_mismatch_inputs
       3. Manual verification:
          - Load graph with PickN node
          - Replace with different inputs
          - Verify no AssertionError crash

       Please test these changes and let me know if you'd like me to commit.

User: [performs testing]

User: Tests pass, looks good. Please commit with message "Fix global operation replace crash"

Agent: [NOW and ONLY NOW creates the git commit]
```

### Why This Policy Exists

1. **User knows their code best** - AI may miss critical edge cases
2. **Production systems** - AMI runs live LCLS experiments; broken commits have real consequences
3. **Git history quality** - Only verified, working code belongs in version control
4. **Accountability** - User must consciously approve what enters the codebase
5. **Trust** - Users must trust AI won't surprise them with unexpected commits

### Exception: Documentation-Only Changes

Documentation updates (README changes, plan organization, typo fixes) may be committed after user review without extensive testing, BUT:
- User must still review all changes
- User must explicitly approve the commit
- Never commit large documentation restructuring without careful review
- When in doubt, ask for approval

### Handling User Requests to "Just Commit It"

Even if user says "commit when done" at the start of a task:
1. **Still show them what changed** before committing
2. **Still ask for confirmation** that testing passed
3. **Better to over-communicate** than assume

This protects both the user and the codebase.

### Running Python Yourself: Ask Which Conda Environment First

Before running `pytest`, any test/verification command, **or any ad-hoc `python`/`python3`
invocation** (e.g. to inspect an installed library's source, check a package version, or try
an import) — **ask the user which environment-setup script to source**. Do not guess, and do
not assume the repo's own `setup_env.sh` or `setup_env_lcls1.sh` is correct for the current
task, and do not fall back to a bare `python3` on `PATH`.

**Why this matters:** `ami` depends on `psana`, and discovering a working `psana` environment
is not reliably possible by searching this repo alone. During one session, both
`setup_env.sh` and `setup_env_lcls1.sh` activated conda environments that raised
`ModuleNotFoundError: No module named 'psana'` on import — neither worked. The environment
that did work (`/sdf/home/s/seshu/dev/lcls2/setup_env_ana.sh`) lives in a **separate checkout
outside this repo entirely**, points at a different conda environments directory
(`conda2-v6`, not this repo's scripts' `conda2`), and sets `PYTHONPATH` to that other
checkout's own `install/lib/.../site-packages` — none of which is discoverable from inside
the `ami` repo. Different users/machines may have different working setups (different
`lcls2` checkout paths, different psana versions), so there is no single correct default to
assume.

The same applies to any one-off `python -c "..."` check, not just test runs — a bare `python3`
is just as likely to resolve to an unrelated personal environment with nothing relevant
installed.

**Run `source` and the Python command together in one invocation.** `conda activate`'s
effects (and especially its shell *functions*, like `conda deactivate` itself) only apply
within the shell process that sourced it. If your tool runs each command as a separate
invocation, `source env.sh` in one call followed by `python ...` in a later, separate call can
leave you in a stale, inconsistent state — e.g. leftover `CONDA_*` environment variables
without the matching `PATH`/shell functions. Chain them instead: `source <env-script> &&
python -c "..."` in a single command.

**What to do instead:** ask the user directly, e.g. "Which environment setup script should I
source to get a working `psana` for running tests?" or "Which environment has `<package>`
installed?" Once confirmed, also check whether `QT_QPA_PLATFORM=offscreen` is needed for
headless Qt test runs (several `ami` GUI/widget tests require it).

---

## What is AMI?

AMI is the LCLS-II online graphical analysis monitoring package. It's a distributed system that processes data from LCLS experiments in real-time using a computation graph model.

## Core Architecture

AMI follows a distributed tree architecture with three main components:

### 1. Workers (`ami/worker.py`)
- **Purpose**: Process events from data sources and execute graph computations
- **Key responsibilities**:
  - Read events from data sources (psana, random, etc.)
  - Execute graph operations on events
  - Send results to collectors
  - Handle graph updates and source configuration
- **Important classes**: `Worker` (extends `Node`)
- **Communication**: Connects to collectors, graph service, and export service

### 2. Collectors (`ami/collector.py`)
- **Purpose**: Intermediate collection nodes that aggregate results in a map-reduce architecture
- **Key responsibilities**:
  - Collect results from workers or other collectors
  - Build complete events from partial results
  - Forward aggregated data upstream
  - Forward transitions from workers upstream
- **Important classes**: `GraphCollector` (extends both `Node` and `Collector`)
- **Types**:
  - **Local collectors**: Do reductions across workers within a single compute node
  - **Global collectors**: Do reductions across local collectors in a cluster

### 3. Manager (`ami/manager.py`)
- **Purpose**: The control point and final collection node for the entire system
- **Key responsibilities**:
  - Final aggregation of all results
  - Broadcast heartbeats and handle data requests from clients (GUIs)
  - Handle configuration changes to the graph
  - Manage worker connections and heartbeats
  - Coordinate transitions across the system
- **Important classes**: `Manager` (extends `Collector`)
- **Communication**: Publishes to clients, receives from collectors

### 4. Client (`ami/client/`)
- **Purpose**: GUI interface for visualizing data and configuring graphs
- **Key files**:
  - `flowchart.py`: Contains the MessageBroker responsible for spawning GUI windows for Node instances
  - `flowchart_messages.py`: Defines message types that the Flowchart class in `ami/flowchart/Flowchart.py` sends to the MessageBroker over ZMQ
- **Technology**: Qt-based graphical interface implemented using qtpy and pyqtgraph

## Key Supporting Components

### Data Flow (`ami/data.py`)
- Defines message types (`MsgTypes`)
- Source abstractions (`Source`)
- Transition states (`Transitions`)
- `RequestedData`: Handles data request configuration

### Communication (`ami/comm.py`)
- **Port definitions** (`Ports`): Standard port assignments for different services
- **Node**: Base class for all network-connected components
- **Collector**: Base class for result collection
- **EventBuilder/GraphBuilder**: Core synchronization mechanism for distributed event assembly
  - Uses bitmask tracking to wait for contributions from N sources (workers/collectors)
  - Executes computation graphs on complete or pruned (depth-limited) heartbeats
  - Implements pruning to manage memory with configurable depth parameter
  - **See**: [Heartbeat Event Builder Architecture](docs/HEARTBEAT_EVENT_BUILDER.md) for detailed design
- **ResultStore**: Handles sending results to collectors
- **AutoName**: Manages automatic data export
- Uses ZeroMQ for all network communication

### Graph Representations

AMI uses three different graph representations:

1. **GUI Graph (`ami/flowchart/Flowchart.py`)**:
   - The top layer visualization in `self._graph`
   - Contains `Node` instances for the graphical representation
   - Each `Node` has a `to_operation()` method

2. **Operation Graph (`ami/graph_nodes.py`)**:
   - Middle layer returned by `to_operation()` methods
   - Defines the actual computation being performed
   - Contains operation node implementations

3. **Execution Graph (`ami/graphkit_wrapper.py`)**:
   - Bottom layer using NetworkX nodes
   - Operation nodes are compiled down to NetworkX representation
   - Wraps networkfox library for computation graph execution
   - Handles dependency resolution and execution

### Flowchart (`ami/flowchart/`)
- **Flowchart.py**: Core flowchart data structure and editor
- **Node.py**: Flowchart node abstractions
- **Terminal.py**: Input/output terminals for nodes
- **Editor.py**: Editor GUI components
- **library/**: Node library definitions

### Data Sources

#### Psana Integration (`ami/psana/`)
- **detector.py**: Detector interface wrapper
- **event.py**: Event data handling
- **scan.py**: Scan control integration
- **utils.py**: Psana utility functions
- Provides access to LCLS experimental data

### Export (`ami/export/`)
- Data export functionality
- Support for various export formats and destinations

### Multi-processing (`ami/multiproc.py`, `ami/sync.py`)
- Process management utilities
- Synchronization primitives for distributed execution

## Common Workflows

### Starting AMI

1. **Local mode**:
   - Random source: `ami-local -n 3 random://examples/worker.json`
   - Psana offline run (single worker): `ami-local -f interval=1 -b 1 psana://exp=rix101331225,run=156`
   - Note: cannot run psana with multiple workers using ami-local due to psana limitation. Need MPI to distribute events otherwise every worker sees all events
   - Runs all components on single node for testing

### Loading a Graph

- Use `-l` flag: `ami-local -l examples/basic.ami`
- Load through GUI interface

## File Organization

```
ami/
├── worker.py              # Worker process implementation
├── manager.py             # Manager process implementation
├── collector.py           # Collector implementation
├── comm.py                # Communication primitives
├── data.py                # Data structures and types
├── graph_nodes.py         # Available graph node types
├── graphkit_wrapper.py    # Graph execution engine
├── client/                # GUI client code
│   ├── flowchart.py
│   └── flowchart_messages.py
├── flowchart/             # Flowchart library
│   ├── Flowchart.py
│   ├── Node.py
│   ├── Terminal.py
│   ├── Editor.py
│   └── library/           # Node type definitions
├── psana/                 # Psana data source integration
│   ├── detector.py
│   ├── event.py
│   └── scan.py
├── export/                # Export functionality
├── pyalgos/               # Algorithm utilities
└── multiproc.py           # Multi-process utilities
```

## Key Concepts

### Computation Graph
- Directed acyclic graph (DAG) of operations
- Nodes perform computations
- Edges represent data flow
- Executed by networkfox

### Transitions
- State changes in the system (Allocate, Configure, Unconfigure, BeginStep, EndStep, Enable, Disable)
- Come from data sources in `ami/data.py`
- Handled by workers which forward them to collectors
- Coordinated across the distributed system

### Result Collection
- Results flow from workers → collectors → manager
- Manager stores aggregated results and broadcasts heartbeat notifications
- Clients request specific feature/plot data on-demand via REQ/REP
- Uses ZeroMQ push/pull patterns for result collection
- Event building reassembles distributed results

### High Water Mark (HWM)
- ZeroMQ parameter controlling queue sizes
- Prevents memory overflow in high-rate scenarios

## Development Tips

### Adding New Graph Nodes
1. **GUI Layer**: Subclass `Node` or `CtrlNode`, add `nodeName` and a docstring, implement `to_operation()`
   - To define a node with a GUI, add a class variable `uiTemplate` that is parsed by `generateUi` in `WidgetGroup.py`
   - For custom widgets (e.g., plots), override the `display` method
2. **Registration**: Load your `.py` file via the **"Manage Library"** button in the flowchart toolbar — no need to edit the AMI package
3. **Operation Layer**: Return the appropriate `ami/graph_nodes` type from `to_operation()` based on whether you need per-event transforms (`Map`) or distributed aggregation (`PickN`, `SumN`, `Accumulator`, `ReduceByKey`, `RollingBuffer`)
4. **Testing**: Test with simple graph configuration
- **See**: [Custom Node Implementation Guide](docs/CUSTOM_NODES.md) for full reference

### Debugging
- Use `ami/forkedpdb.py` for multiprocess debugging
- Check logs from worker, manager, and collector
- Monitor Prometheus metrics if enabled

### Testing
- Example configurations in `examples/`
- Test files in `tests/`
- `.fc` files are saved flowchart configurations

## Important Configuration Files

- `examples/worker.json`: Worker configuration
- `*.fc` files: Saved flowchart configurations
- `setup_env.sh`: Environment setup for LCLS-II
- `setup_env_lcls1.sh`: Environment setup for LCLS-I

## Communication Patterns

### ZeroMQ Sockets
- **XPUB/XSUB**:
  - Manager → Workers/Collectors: Graph updates and configuration changes
  - Manager → Clients: Heartbeats and event notifications
- **PUSH/PULL**: Workers → Collectors → Manager (result collection)
- **REQ/REP**: Clients → Manager (command/control requests, e.g., get_graph, add_graph, set_graph)
- **ROUTER/DEALER**:
  - Manager internal proxy for view requests (plot/feature data)
  - ROUTER socket (frontend) receives view requests from multiple clients
  - DEALER socket (backend) queues requests to REP socket for processing
  - Enables concurrent handling of multiple client view requests

### Message Types
- Results: Computed graph outputs (PUSH/PULL)
- Transitions: State changes (PUSH/PULL from workers)
- Heartbeats: Keep-alive and event notifications (PUB/SUB)
- Graph updates: Configuration changes (PUB/SUB)
- View requests: On-demand plot/feature data requests (REQ/REP)

## When You Need Help

- For psana integration questions: Check `ami/psana/`
- For GUI/flowchart issues: Check `ami/client/` and `ami/flowchart/`
- For node operations: Check `ami/graph_nodes.py`
- For communication issues: Check `ami/comm.py`
- For graph execution: Check `ami/graphkit_wrapper.py`

---

## Plan Organization Standards

### CRITICAL: Plan File Organization Convention

All OpenCode agents MUST follow this directory structure when creating or organizing plans in `.opencode/plans/`.

### Directory Structure

```
.opencode/plans/
├── README.md                          # Main index listing all feature areas
├── [general-plans].md                 # Single-file plans (e.g., gui-test-refactoring.md)
└── [feature-name]/                    # Feature-specific directory
    ├── README.md                      # Feature overview, current status, blockers
    ├── 00-PRIORITY-ORDER.md          # Execution order and dependencies
    ├── active/                        # Plans ready to execute NOW
    │   ├── 01-[plan-name].md         # Highest priority (execute first)
    │   ├── 02-[plan-name].md         # Second priority
    │   ├── 03-[plan-name].md         # Third priority
    │   └── ...
    ├── completed/                     # Successfully implemented plans
    │   └── [plan-name].md            # Keep for reference/learning
    └── research/                      # Analysis, investigation, failed approaches
        └── [analysis-name].md        # Architecture decisions, performance analysis
```

### When to Create a Feature Directory

Create a feature subdirectory when ANY of these conditions are met:

1. **Multiple related plans** - 3+ plans for the same feature area
2. **Complex feature** - Requires phased implementation with dependencies
3. **Active development** - Feature has both active and completed plans
4. **Long-term effort** - Feature will have ongoing work over multiple sessions

**Examples:**
- ✅ `gui-core-extraction/` - 15 plans, complex feature, multiple phases, research ledger
- ✅ `test-reliability/` - Small, but one active follow-up plan plus one completed plan
- ❌ `black-formatting-setup.md` - Single plan, no subdirectory needed

### Naming Conventions

#### Active Plans (Numbered Priority)
```
01-implement-core-api.md           # Execute first (critical blocker)
02-fix-display-issues.md           # Execute second (depends on 01)
03-update-documentation.md         # Execute third (polish)
04-add-advanced-features.md        # Execute fourth (nice-to-have)
```

**Rules:**
- Use `01-`, `02-`, `03-` prefixes to indicate execution order
- Use descriptive kebab-case names
- Name describes WHAT gets done, not implementation details
- Keep names under 40 characters

#### Special Files
```
00-PRIORITY-ORDER.md               # Always numbered 00, describes execution strategy
README.md                          # Feature overview and quick start guide
```

#### Completed/Research Plans (No Numbers)
```
completed/show-agent-text-plan.md     # Original name preserved
research/qtconsole-failure-analysis.md # Descriptive analysis name
```

### Required Documentation

Every feature directory MUST contain:

#### 1. `README.md` - Feature Overview
```markdown
# [Feature Name]

[1-2 sentence description of what this feature does]

## Current Status: [BLOCKED/IN PROGRESS/READY TO TEST/etc.]

[1-3 sentences describing current state and any blockers]

## Quick Start

**Start here**: `active/01-[plan-name].md`

[Brief explanation of why this is the starting point]

## Execution Order

1. ✅/❌ `01-plan-name.md` - [Brief description] (~X hours)
2. ❌ `02-plan-name.md` - [Brief description] (~X hours)
3. ❌ `03-plan-name.md` - [Brief description] (~X hours)

## Related Documentation

- `[project-root]/STATUS_FILE.md` - Comprehensive status
- `[project-root]/DESIGN_FILE.md` - Original design/proposal
- `skills/[skill-name]/SKILL.md` - AI agent skill (if applicable)
```

#### 2. `00-PRIORITY-ORDER.md` - Execution Strategy
```markdown
# Execution Priority Order

## Start Here: 01-[plan-name].md

**WHY THIS FIRST**: [1-2 sentences explaining why this is the critical blocker]

## Then Execute In Order:

1. ✅ **01-[plan-name].md** (CRITICAL - BLOCKING)
   - [What it does]
   - ~X hours
   - Unblocks: [what depends on this]

2. **02-[plan-name].md** (High priority - [category])
   - [What it does]
   - ~X hours
   - Depends on: 01

3. **03-[plan-name].md** (Medium priority - [category])
   - [What it does]
   - ~X hours

## Total Estimated Time: X-Y hours

## Dependencies Graph
[Optional: ASCII diagram showing dependencies if complex]
```

### Plan Lifecycle Management

#### Creating New Plans

1. **Assess scope**: Single file or feature directory?
2. **If feature directory needed**:
   - Create `[feature-name]/` directory
   - Create `README.md` and `00-PRIORITY-ORDER.md`
   - Create `active/`, `completed/`, `research/` subdirs
3. **Place plan in `active/`** with numbered prefix
4. **Update parent README.md** to reference the new feature

#### Moving Plans Through Lifecycle

```
active/01-implement-api.md
  ↓ (implementation complete)
completed/implement-api.md

active/02-try-async-approach.md
  ↓ (approach failed, documented why)
research/async-approach-failure-analysis.md
```

**Rules:**
- Remove number prefix when moving to `completed/` or `research/`
- Preserve original filename otherwise
- Add date/status to plan header before moving
- Update `README.md` and `00-PRIORITY-ORDER.md` to reflect completion

#### Archiving Entire Features

When a feature is 100% complete:
```
.opencode/plans/feature-name/
  ↓ (all work done, no future plans)
.opencode/archive/feature-name/
```

Update main plans `README.md` to reference the archive location.

### Examples

#### Example 1: GUI Core Extraction (Complex Feature)
```
.opencode/plans/gui-core-extraction/
├── README.md                                    # Status, architecture, execution order
├── 00-PRIORITY-ORDER.md                        # Execution strategy and dependencies
├── active/
│   ├── 01-small-confirmed-bug-fixes.md        # Small, independent fixes first
│   ├── 02-test-safety-net.md                  # Precondition for the refactor plans
│   ├── ...                                    # 03-14: refactors and consolidation
│   └── 15-core-builds-views-and-exports.md    # Added last, run after 11
├── completed/                                  # Empty until a plan is finished
└── research/
    ├── amicli-gui-duplication-audit.md        # Evidence behind the plans
    ├── amicli-test-suite-audit.md             # Per-test keep/merge/delete table
    └── known-bugs.md                          # Bug ledger (open and fixed)
```

#### Example 2: Test Reliability (Small Feature)
```
.opencode/plans/test-reliability/
├── README.md
├── 00-PRIORITY-ORDER.md
├── active/
│   └── 01-follow-ups.md                       # PR, empty-HOME run, pytest-timeout
└── completed/
    └── test-only-reliability-fixes.md         # Done, committed on a branch
```

#### Example 3: Single Plan (No Directory)
```
.opencode/plans/
└── black-formatting-setup.md                   # Standalone plan
```

### Plan Content Standards

Every plan file MUST have this header:
```markdown
# [Plan Title]

**Date:** [YYYY-MM-DD]
**Status:** [Planning/Ready to Implement/In Progress/Completed/Abandoned]
**Priority:** [CRITICAL/High/Medium/Low]
**Estimated Time:** [X-Y hours]

---

## Executive Summary

[2-3 sentences: What problem does this solve? What's the solution?]

## [Rest of plan content...]
```

### Integration with Main Plans README

The main `.opencode/plans/README.md` should list:
- All standalone plans (with status)
- All feature directories (with brief description + link to feature README)

Example:
```markdown
## Active Plans

### Standalone Plans
- `black-formatting-setup.md` - ✅ IMPLEMENTED - pre-commit black/isort

### Feature Development
- **GUI Core Extraction** (`gui-core-extraction/`) - ⏸️ PAUSED - One command layer for the GUI, AmiCli/MCP and PvCtrlServer
  - Status: Base undecided (master with async editor, or stacked on `editor-remove-asyncio`)
  - Start: `gui-core-extraction/README.md`

- **Test Reliability** (`test-reliability/`) - 🚧 FOLLOW-UPS OPEN - Test-only reliability fixes
  - Status: Fixes committed on a branch, follow-ups remain
  - Start: `test-reliability/active/01-follow-ups.md`
```

### Why This Structure?

1. **Discoverability**: New developers/agents know exactly where to start
2. **Priority clarity**: Numbered prefixes show execution order
3. **Context preservation**: Completed/research plans provide learning
4. **Scalability**: Works for simple single plans AND complex multi-phase features
5. **Maintenance**: Clear lifecycle prevents stale/abandoned plans
6. **Team alignment**: Everyone sees current status and next steps

### Agent Responsibilities

When working with plans, OpenCode agents MUST:

1. **Check for existing feature directory** before creating new plans
2. **Follow numbering convention** for active plans (01-, 02-, etc.)
3. **Update README.md files** when adding/completing plans
4. **Move completed plans** to `completed/` directory
5. **Document failed approaches** in `research/` with analysis
6. **Create 00-PRIORITY-ORDER.md** for multi-plan features
7. **Ask user** before reorganizing existing plans

### Questions to Ask Users

When organizing plans, agents should ask:

- "This feature has 4+ related plans. Should I create a feature directory?"
- "Which plan should be executed first? (This becomes 01-)"
- "Are there any hard dependencies between these plans?"
- "Should I move old completed plans to completed/ or archive them?"
