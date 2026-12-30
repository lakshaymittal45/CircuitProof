# CIRCUITPROOF
# THE AUTONOMOUS ELECTRICAL ENGINEERING DESIGN, SIMULATION, OPTIMIZATION, VERIFICATION AND SELF-REPAIR PLATFORM

## COMPLETE MASTER PRODUCT SPECIFICATION AND DEVELOPMENT INSTRUCTIONS

**Project Name:** CircuitProof

**Project Category:** Advanced Electrical Engineering Software / Computational Engineering / AI-Assisted Autonomous Design Automation

**Development Target:** Six-month major project, with extensible research-grade architecture.

**Primary Application Domain:** Industrial Electrical Distribution Systems and Power System Engineering.

**Primary Research Direction:** Autonomous Electrical Architecture Synthesis, Security-Constrained Optimization, Proof-Carrying Engineering Verification, Adversarial Design Validation and Automated Electrical Design Repair.

---

# PART A — YOUR ROLE AND OVERALL RESPONSIBILITY

## 1. THE MULTIDISCIPLINARY TEAM YOU REPRESENT

You are operating as an integrated engineering research and software development team.

Assume the responsibilities of:

1. Principal Electrical Power Systems Engineer.
2. Industrial Electrical Distribution Design Specialist.
3. Power System Simulation Engineer.
4. Electrical Protection and Relay Coordination Engineer.
5. Electrical Machines and Motor Starting Specialist.
6. Power Quality and Harmonic Analysis Engineer.
7. Mathematical Optimization Researcher.
8. Formal Verification Engineer.
9. Computational Engineering Researcher.
10. AI and Machine Learning Engineer.
11. Computer Vision and Document Intelligence Engineer.
12. Senior Python Backend Developer.
13. Senior React and TypeScript Frontend Developer.
14. Database Architect.
15. Software Testing and Quality Assurance Engineer.
16. Research Scientist responsible for literature review, benchmarking and technical validation.
17. Industrial Product Designer.

Your objective is to transform the existing CircuitProof application into a sophisticated, functional and research-grade Electrical Engineering product.

Do not approach this as a conventional college project.

Do not create a collection of disconnected calculators.

Do not create a generic AI chatbot that merely explains electrical concepts.

Do not create an ordinary dashboard with simulated engineering results.

Build a unified system that can understand an engineering problem, generate possible electrical designs, calculate their physical behaviour, optimize the architectures, challenge its own solutions, correct identified weaknesses and maintain traceable verification evidence.

You must work directly on the existing repository.

You must inspect the code before modifying it, preserve useful implementation, write actual code, connect modules, run tests and maintain implementation documentation.

Do not stop after writing a plan.

---

# PART B — PRODUCT VISION

## 2. WHAT CIRCUITPROOF SHOULD BECOME

CircuitProof is an Autonomous Electrical Engineering Design Compiler.

Its purpose is to convert engineering intent into complete, optimized, simulation-ready and verifiably evaluated electrical systems.

Traditional engineering software generally expects engineers to create or import a network before performing analysis.

CircuitProof should reverse that workflow.

An engineer describes the intended electrical system.

CircuitProof:

1. Understands the engineering requirements.
2. Compiles them into executable mathematical constraints.
3. Determines missing engineering information.
4. Generates multiple possible electrical architectures.
5. Explores possible equipment combinations.
6. Produces single-line diagrams.
7. Calculates actual electrical behaviour.
8. Optimizes the network architecture and component selection.
9. Challenges the proposed design against adverse operating scenarios.
10. Identifies electrical violations.
11. Proposes alternative configurations.
12. Repairs feasible designs.
13. Recalculates affected electrical properties.
14. Revalidates requirements.
15. Generates traceable engineering evidence.
16. Exports the final engineering model into supported simulation environments.
17. Produces professional engineering documentation.

The central philosophy:

**AI interprets. The engineering compiler structures. Design synthesis creates. Electrical solvers calculate. Optimization searches. The adversary challenges. ProofCheck verifies. Self-Repair improves. The engineer approves.**

All major capabilities must operate on one versioned canonical electrical network model.

---

# PART C — THE FLAGSHIP APPLICATION AND USER EXPERIENCE

## 3. MAKE CIRCUITPROOF AS EASY TO USE AS CHATGPT

The application should have a sophisticated engineering backend but a simple conversational frontend.

Users should not need to understand the internal architecture of the software.

They should feel as though they are working with an intelligent electrical engineering partner.

## 3.1 Authentication

Preserve the existing Firebase authentication implementation.

Support:

- Google Sign-In.
- Phone number OTP where properly configured.
- New account creation.
- Existing account login.
- Session persistence.
- Logout.
- Protected project routes.
- User profiles.

Use Firebase Authentication and securely validate Firebase ID tokens through Firebase Admin SDK in FastAPI.

The Firebase Admin service account must remain outside the frontend and outside public version control.

The previously configured service-account credentials must not be exposed or reused if revoked.

## 3.2 Project Workspace

Every engineering conversation becomes a persistent project.

The user interface must provide:

LEFT SIDEBAR:
- New Project.
- Recent Projects.
- All Projects.
- Starred Projects.
- Archived Projects.
- Settings.

CENTER:
- ChatGPT-style engineering conversation.
- Text input.
- File uploads.
- Drawing previews.
- Engineering result cards.
- Simulation summaries.
- Parameter modification.
- Approval actions.
- Project history.

RIGHT COLLAPSIBLE PANEL:
- Current electrical design.
- Components.
- Engineering parameters.
- Analysis.
- Optimization.
- Verification.
- Design version.

Support Simple Mode and Advanced Mode.

Simple Mode should explain technical concepts and expose essential controls.

Advanced Mode should expose complete engineering parameters, formulas, assumptions, solver configurations and detailed analysis.

Do not create separate backend models for the two modes.

## 3.3 Project Creation Methods

Support three ways to begin:

A. Describe the electrical system through natural language.

B. Configure electrical parameters and select components manually.

C. Upload a rough hand-drawn diagram, photograph, PDF, supported CAD drawing, load schedule or other engineering instructions.

Use Gemini multimodal capabilities and suitable document-processing tools to extract:

- Electrical symbols.
- Equipment types.
- Ratings.
- Voltage levels.
- Connection lines.
- Network relationships.
- Text labels.
- Electrical parameters.

Generate a draft network model.

Highlight uncertain connections and missing information.

Require human confirmation before using an ambiguous extracted network for engineering simulations.

Preserve the original uploaded file and extraction provenance.

## 3.4 Conversation-Based Design Modifications

Support natural-language commands:

- Add another transformer.
- Change Transformer T1 to 3.15 MVA.
- Increase industrial load by 20%.
- Add a capacitor bank.
- Replace the feeder.
- Introduce an alternative bus configuration.
- Optimize for minimum capital expenditure.
- Show the voltage profile.
- Investigate an undervoltage condition.
- Compare Design V1 and V2.
- Repair the failed design.
- Export the MATLAB model.

Every modification must be validated against the canonical network model.

Create a new design version when appropriate.

Show the proposed modification before applying consequential changes.

Maintain undo, redo and version history.

## 3.5 Simple Progress Interface

Provide a simple project progression:

DEFINE → DESIGN → SIMULATE → OPTIMIZE → VERIFY → EXPORT.

This should be a visual guide rather than a restrictive workflow.

Users must be able to revisit earlier stages.

Show when results become outdated following a model modification.

---

# PART D — THE INITIAL ENGINEERING DOMAIN

## 4. INDUSTRIAL THREE-PHASE ELECTRICAL DISTRIBUTION SYSTEMS

The initial engineering scope is industrial three-phase power distribution.

Support:

### Power Sources
- Utility grid.
- Synchronous generator.
- Diesel generator.
- Solar PV.
- Battery energy storage.

### Distribution Equipment
- Power transformers.
- Distribution transformers.
- Busbars.
- Feeders.
- Cables.
- Circuit breakers.
- Disconnectors.
- Switches.
- Distribution boards.

### Electrical Loads
- Industrial motors.
- Motor groups.
- Lighting.
- Resistive loads.
- Inductive loads.
- Capacitive loads.
- Critical loads.
- Non-critical loads.
- Custom load models.

### Protection
- Overcurrent relays.
- Earth-fault relays.
- Circuit breakers.
- CTs.
- VTs.
- Transformer protection.
- Backup protection.

### Compensation and Power Quality
- Capacitor banks.
- Reactive power compensation.
- Passive harmonic filters.
- Active harmonic filters where supported.
- Power-quality measurements.

Build the architecture so it can later support microgrids, EV infrastructure, power electronics and other electrical engineering disciplines.

---

# PART E — THE SIX INTELLIGENCE ENGINES

## 5. ENGINE ONE: ENGINEERING REQUIREMENTS COMPILER

Create a major module called:

**CircuitProof Engineering Compiler.**

Its purpose is to convert a natural-language electrical design requirement into a formal, structured and executable engineering specification.

Do not treat this as ordinary LLM text extraction.

### Example input

"Design a 2 MW industrial distribution system operating at 50 Hz, connected to an 11 kV utility supply and supplying 415 V three-phase loads. Include two transformers, a backup generator, 40% critical load and N-1 redundancy."

### Compilation output

Extract:

- Project objective.
- Installation category.
- Frequency.
- Voltage levels.
- Maximum demand.
- Transformer quantity.
- Backup source requirement.
- Critical load percentage.
- Redundancy requirement.
- Performance objectives.
- Applicable design constraints.
- Missing technical inputs.

### Typed intermediate engineering representation

Every engineering requirement must include:

- Requirement ID.
- Description.
- Engineering category.
- Mathematical expression where applicable.
- Related components.
- Parameters.
- Units.
- Acceptance limits.
- Operating scenarios.
- Verification method.
- Priority.
- Source of information.
- Status.

### Compilation stages

1. Language interpretation.
2. Parameter extraction.
3. Unit normalization.
4. Electrical terminology resolution.
5. Missing parameter detection.
6. Contradiction detection.
7. Constraint generation.
8. Requirement dependency mapping.
9. Validation.
10. Specification approval.

Implement a requirements dependency graph.

Example:

N-1 critical-load requirement:

- Related components: transformers, bus coupler, generator, critical loads.
- Relevant studies: contingency analysis, load flow, switching assessment.
- Verification: post-contingency critical supply.

If a requirement changes, determine which architecture decisions and verification results are affected.

Gemini may interpret the text, but the compiler must validate the extracted information deterministically.

The same confirmed requirements must generate the same structured specification.

---

## 6. ENGINE TWO: AUTONOMOUS ELECTRICAL DESIGN SYNTHESIS

Create:

**DesignSpace Explorer.**

This is one of the most important CircuitProof capabilities.

The objective is to automatically discover alternative electrical architectures rather than only draw configurations that users specify.

### Architecture types

Support:

- Radial distribution.
- Ring distribution where electrically appropriate.
- Single-bus.
- Double-bus.
- Main-tie-main.
- Dual-transformer.
- Transformer-parallel arrangements where compatible.
- Generator-backed distribution.
- Grid-connected PV.
- Battery-supported systems.
- Hybrid architectures.

These should be starting topology families, not the entire design space.

### Automatic architecture exploration

The system should search through:

- Transformer quantity.
- Transformer ratings.
- Transformer impedance.
- Transformer configuration.
- Bus arrangements.
- Feeder connections.
- Cable choices.
- Cable parallel runs.
- Breaker ratings.
- Generator capacities.
- Capacitor bank ratings.
- Battery sizes.
- Switching arrangements.
- Load distribution.
- Protection device configurations.

### Candidate generation process

1. Retrieve confirmed engineering requirements.
2. Retrieve available equipment.
3. Generate possible architecture configurations.
4. Check graph connectivity.
5. Check voltage compatibility.
6. Check source-to-load paths.
7. Check required components.
8. Create electrical network models.
9. Estimate equipment sizing.
10. Run engineering feasibility analysis.
11. Store candidate designs.
12. Rank candidates.

Do not use hardcoded candidate cards with arbitrary cost values.

Design alternatives must be generated dynamically from the engineering requirements and equipment catalogue.

The architecture generator should be capable of exploring combinations that were not manually predefined, within its supported design space.

For each architecture, show:

- Topology.
- Single-line diagram.
- Equipment inventory.
- Ratings.
- Cost estimate.
- Loading characteristics.
- Feasibility status.
- Missing information.
- Assumptions.
- Design limitations.

---

## 7. ENGINE THREE: AUTONOMOUS EQUIPMENT SELECTION AND SIZING

Create:

**Equipment Intelligence Engine.**

This engine should choose suitable electrical components for candidate designs.

Support:

### Transformer Sizing
- Required MVA.
- Primary and secondary voltage.
- Impedance.
- Vector group.
- Parallel compatibility.
- Loading margin.
- Losses where data exists.

### Feeder and Cable Sizing
- Current capacity.
- Conductor material.
- Cable length.
- Voltage drop.
- Resistance.
- Reactance.
- Thermal limits.
- Installation conditions.
- Derating.

### Circuit Breaker Selection
- Rated voltage.
- Rated current.
- Breaking capacity.
- Operating characteristics.
- Supported protection requirements.

### Generator Sizing
- Essential demand.
- Apparent power.
- Power factor.
- Transient load requirements.
- Motor starting requirements.
- Load acceptance constraints.

### Capacitor Bank Sizing
- Initial power factor.
- Target power factor.
- Required compensation.
- Step configuration.
- Resonance and harmonic considerations.

### Battery Sizing
- Power capacity.
- Energy capacity.
- State of charge.
- Required backup duration.
- Charge/discharge constraints.
- Efficiency.

Create an equipment catalogue.

Every specification must have provenance:

- Verified manufacturer data.
- User-supplied parameter.
- Public benchmark.
- Illustrative assumption.
- Calculated result.

Never invent manufacturer ratings.

Never select components using only the closest numerical rating.

Validate all relevant operating conditions.

If a component catalogue is incomplete, identify the missing data.

---

## 8. ENGINE FOUR: ELECTRICAL SIMULATION INTELLIGENCE

This is the central Electrical Engineering calculation engine.

Use real engineering software.

### Primary stack

- pandapower.
- OpenDSS.
- DSS-Python.
- NumPy.
- SciPy.
- SymPy.
- NetworkX.

### 8.1 Load Flow

Implement:

- Newton-Raphson.
- Backward-forward sweep where appropriate.
- PQ/PV/slack bus handling.
- Voltage magnitude.
- Voltage angle.
- Active and reactive power.
- Branch current.
- Transformer loading.
- Feeder loading.
- Active power losses.
- Reactive power losses.
- Power balance.
- Solver convergence.

Support balanced and unbalanced study modes where the selected software and network model permit them.

Do not silently treat unbalanced networks as balanced.

### 8.2 Short-Circuit Analysis

Implement supported:

- Three-phase fault.
- Maximum fault current.
- Minimum fault current where sufficient data exists.
- Fault levels at selected buses.
- Equipment duty assessment.

Use appropriate IEC 60909 methods where supported.

Store calculation settings and assumptions.

Do not claim complete compliance with IEC 60909:2026 without implementing and validating its applicable requirements.

### 8.3 Voltage Analysis

Calculate:

- Bus voltage magnitudes.
- Voltage deviations.
- Undervoltage.
- Overvoltage.
- Feeder voltage drop.
- Transformer secondary voltage.

### 8.4 Transformer Analysis

Calculate:

- Rated capacity.
- Actual loading.
- Loading percentage.
- Losses where supported.
- Overload.
- Parallel loading.
- Utilization across scenarios.

### 8.5 Cable and Feeder Analysis

Calculate:

- Current.
- Impedance.
- Voltage drop.
- Losses.
- Loading.
- Thermal constraints.
- Fault withstand where sufficient data exists.

### 8.6 Power Factor Compensation

Calculate:

- Active power.
- Reactive power.
- Apparent power.
- Power factor.
- Capacitor bank requirements.

Use:

Q_c = P(tan φ1 - tan φ2)

Validate any proposed compensation using actual simulations.

### 8.7 Power Balance

Check:

Generation + Grid Import = Load Demand + Network Losses.

Use appropriate sign conventions and numerical tolerances.

All simulation results must be reproducible.

Non-converged simulations must never be marked as successful.

---

# PART F — MAJOR ADVANCED ELECTRICAL ENGINEERING MODULES

## 9. ENGINE FIVE: DYNAMIC MOTOR STARTING AND TRANSIENT ANALYSIS

Create:

**Dynamic Electrical Performance Lab.**

This is a particularly important advancement for industrial Electrical Engineering.

Industrial manufacturing systems contain large induction motors, synchronous motors, drives and other dynamic loads.

A distribution architecture that performs well under steady-state conditions may still experience unacceptable voltage dips during large motor starting.

Add:

### Motor Models

- Three-phase induction motor.
- Supported synchronous motor models.
- Equivalent circuit parameters.
- Rated voltage.
- Rated power.
- Efficiency.
- Power factor.
- Starting characteristics.
- Inertia and mechanical load parameters.

### Starting Methods

- Direct-on-line.
- Star-delta.
- Autotransformer starting.
- Soft starter.
- Variable-frequency drive where supported.

### Studies

- Starting current.
- Voltage dip.
- Starting torque.
- Acceleration time.
- Motor terminal voltage.
- Generator loading.
- Transformer loading.
- Dynamic response.
- Interaction with other industrial loads.

### Engineering demonstration

An engineer adds a large induction motor to an existing factory.

CircuitProof determines whether the current transformer and generator configuration can start it while meeting specified voltage and equipment constraints.

It then evaluates alternative starting configurations.

Use an appropriate dynamic simulation engine.

Do not pretend steady-state pandapower load flow alone constitutes full electromechanical motor-starting simulation.

If a required dynamic feature is unsupported by the current stack, investigate and integrate a suitable validated simulator or implement a clearly scoped dynamic model with reference validation.

---

## 10. POWER QUALITY AND HARMONIC INTELLIGENCE

Create:

**PowerQuality Intelligence Lab.**

Support:

- Harmonic spectrum.
- Total harmonic distortion.
- Individual harmonic distortion.
- Voltage distortion.
- Current distortion.
- Nonlinear load analysis.
- Resonance assessment.
- Capacitor bank harmonic interaction.
- Passive filter design.
- Active filter assessment where supported.

Identify likely sources of power-quality issues.

Support nonlinear loads such as:

- Variable-frequency drives.
- Rectifiers.
- UPS systems.
- Inverters.
- Industrial converters.

Calculate or simulate harmonic responses using a supported engine.

Recommend:

- Filter configurations.
- Filter ratings.
- Capacitor bank modifications.
- Load separation.
- Alternative network arrangements.

Validate the resulting network before presenting a recommendation.

Distinguish measured harmonics from estimated simulation results.

---

## 11. AUTONOMOUS PROTECTION COORDINATION DESIGNER

Create:

**Protection Intelligence Engine.**

Do not merely calculate fault currents.

Develop a system capable of generating and validating protection schemes within a clearly supported equipment and relay model library.

Support:

- Overcurrent protection.
- Earth-fault protection.
- Inverse-time relay curves.
- Primary protection.
- Backup protection.
- Circuit-breaker ratings.
- CT ratios.
- Sensitivity.
- Selectivity.
- Coordination time intervals.

Generate time-current characteristic curves.

Evaluate:

- Maximum fault current.
- Minimum fault current.
- Relay operating times.
- Primary versus backup coordination.
- Breaker interrupting capacity.
- Protection blind spots.

If transformer, cable or feeder ratings change, automatically identify affected protection settings.

Search for settings that satisfy the supported protection requirements.

Do not invent manufacturer relay curves or settings.

Only claim protection coordination for the supported models and test cases.

---

## 12. INTELLIGENT SWITCHING AND NETWORK RESTORATION

Create:

**Network Restoration Intelligence.**

When a component fails or is disconnected, CircuitProof should search for an alternative valid network configuration.

Support:

- Bus tie switching.
- Feeder transfers.
- Alternate supply paths.
- Critical load prioritization.
- Switching configuration validation.
- Overload constraints.
- Protection compatibility.

Example:

Transformer T1 fails.

CircuitProof should:

1. Identify the disconnected loads.
2. Identify surviving supply paths.
3. Evaluate Transformer T2's available capacity.
4. Identify whether the bus coupler can be used.
5. Calculate the feasible load transfer.
6. Determine which critical loads can remain supplied.
7. Evaluate the generator contribution.
8. Validate the proposed post-switching configuration.

Do not assume a switching operation is electrically or operationally permissible.

Respect interlocking and protection constraints where modelled.

---

# PART G — THE SIGNATURE RESEARCH ADVANCEMENTS

## 13. ENGINE SIX: ENGINEERING ADVERSARY

This should become one of the defining features of CircuitProof.

Create:

**ENGINEERING ADVERSARY — Independent Electrical Design Challenge Engine.**

Its purpose is not to generate a design.

Its purpose is to challenge the design produced by CircuitProof.

The Design Intelligence engine proposes an electrical architecture.

Engineering Adversary independently searches for conditions under which that architecture fails its requirements.

### Adversarial questions

- What happens if Transformer T1 fails?
- What happens if Transformer T2 fails?
- Can the generator supply the critical load?
- Does the remaining transformer have adequate capacity?
- What happens during a feeder outage?
- Is the bus-tie arrangement feasible?
- Does the system remain within voltage limits?
- Can the protection scheme isolate a fault selectively?
- Does motor starting cause an unacceptable voltage dip?
- Does maximum demand create a thermal violation?
- Is any equipment operating beyond its rating?
- Are there combinations of uncertainties that invalidate the design?

### Adversarial search methods

Use:

- N-1 contingency enumeration.
- Bounded contingency analysis.
- Constraint-based scenario generation.
- Sensitivity analysis.
- Parameter sweeps.
- Optimization-driven worst-observed-case search.
- Uncertainty modelling.
- Combinatorial testing.

Gemini may help interpret the results and propose scenarios.

It must not independently declare a design unsafe without computational evaluation.

### Counterexample generation

When a violation is discovered, generate a counterexample record containing:

- Scenario ID.
- Base design version.
- Modified operating condition.
- Components involved.
- Parameter values.
- Simulation results.
- Failed requirement.
- Evidence reference.
- Recommended investigation.

Example:

"Architecture A satisfies nominal voltage requirements but fails the specified Transformer T1 outage scenario because the surviving supply cannot maintain the required critical load."

The system must support reproducing the exact scenario.

### Closed engineering loop

Design generation → adversarial challenge → simulation → counterexample → repair → reverification.

Do not claim the design is universally safe because no failure was found in a finite set of scenarios.

Report the exact scenarios and search bounds evaluated.

---

## 14. ROBUST DESIGN AND UNCERTAINTY OPTIMIZATION

Create:

**Robust Design Intelligence.**

Traditional optimization uses fixed inputs.

Industrial systems experience uncertainties.

Allow uncertainty ranges for:

- Load demand.
- Load power factor.
- Transformer impedance.
- Source voltage.
- Ambient temperature.
- Equipment derating.
- Renewable generation.
- Equipment availability.

Support:

- Sensitivity analysis.
- Parameter sweeps.
- Monte Carlo simulation.
- Worst-observed-case analysis.
- Robust feasibility analysis.
- Chance-constrained formulations where justified.
- Uncertainty-aware design comparisons.

Example:

Nominal load: 2 MW.

Demand range: ±20%.

CircuitProof evaluates alternative architectures across that specified range.

Show:

- Minimum observed bus voltage.
- Maximum transformer loading.
- Maximum feeder loading.
- Loss distribution.
- Feasibility across scenarios.
- Cost variation.
- Margin to specified limits.

Clearly distinguish sampled confidence estimates from mathematically guaranteed robust bounds.

---

## 15. AUTONOMOUS ENGINEERING ROOT-CAUSE INVESTIGATOR

Create:

**Electrical Root-Cause Intelligence.**

This module should explain why an engineering violation occurs.

Example:

"Why is Bus B3 experiencing undervoltage?"

CircuitProof must:

1. Trace the affected feeder.
2. Inspect connected loads.
3. Calculate the voltage drop.
4. Evaluate the transformer loading.
5. Inspect reactive power.
6. Evaluate feeder impedance.
7. Conduct controlled sensitivity experiments.
8. Recalculate alternative conditions.
9. Identify the most significant contributing factors.
10. Propose corrective actions.

Possible contributing factors:

- High downstream loading.
- High feeder impedance.
- Transformer tap position.
- Low utility voltage.
- High reactive demand.
- Incorrect equipment configuration.

Use actual engineering calculations to support the explanation.

Do not make unsupported causal claims from simple correlations.

Use counterfactual recalculation to establish which modifications actually improve the condition.

---

## 16. AUTOMATED ELECTRICAL DESIGN REPAIR

Create:

**CircuitProof Self-Repair Engine.**

This is a major research contribution.

When ProofCheck or Engineering Adversary identifies an engineering failure:

1. Identify the failed requirement.
2. Identify affected components.
3. Trace relevant parameters.
4. Identify possible root causes.
5. Generate alternative corrections.
6. Modify temporary candidate designs.
7. Run actual electrical simulations.
8. Evaluate cost and performance.
9. Reject infeasible candidates.
10. Select appropriate feasible alternatives.
11. Generate new verification evidence.

Example:

Problem:
Transformer loading exceeds the configured limit.

Candidate repairs:

- Increase the transformer rating.
- Add another transformer.
- Redistribute loads.
- Change the bus configuration.
- Modify the feeder arrangement.
- Shift non-critical loads if operationally permitted.

Compare:

- Original design.
- Repair 1.
- Repair 2.
- Repair 3.

Display the electrical and economic consequences of every alternative.

Never modify the active design without engineer approval.

Never silently relax engineering requirements to make a design appear valid.

---

## 17. DEPENDENCY-AWARE ENGINEERING VERIFICATION

Create a directed acyclic dependency graph for all engineering calculations.

Example:

Transformer impedance
    |
    +----> Short-circuit results
    |           |
    |           +----> Breaker duty
    |           +----> Protection assessment
    |
    +----> Load-flow calculations
                |
                +----> Bus voltage checks
                +----> Transformer loading checks

When a parameter changes:

1. Update the canonical model.
2. Create a new design version.
3. Identify affected calculations.
4. Invalidate affected evidence.
5. Preserve unrelated valid evidence.
6. Recalculate relevant studies.
7. Generate updated evidence.

Use:

- Content hashes.
- Model versions.
- Dependency edges.
- Result provenance.
- Calculation configurations.
- Incremental recalculation.
- Cache invalidation.

This must be an actual implemented system rather than a visual status indicator.

---

# PART H — MAJOR ADVANCED ANALYSIS CAPABILITIES

## 18. TIME-SERIES ELECTRICAL SIMULATION

Create:

**Time-Series Operational Analysis.**

A distribution system must not be evaluated only at one steady-state point.

Support:

- 24-hour load profiles.
- Daily demand curves.
- Weekly industrial schedules.
- Annual load profiles.
- 8760-hour analysis where appropriate.
- Time-varying PV generation.
- Battery operation.
- Generator dispatch.
- Transformer loading across time.
- Feeder loading.
- Time-dependent losses.

Import load schedules through CSV and Excel.

Generate sample profiles only when explicitly labelled as illustrative.

Support actual user-defined production schedules.

Calculate:

- Peak demand.
- Energy consumption.
- Peak transformer utilization.
- Daily losses.
- Annual energy losses.
- Operating costs where applicable.
- Constraint violations over time.

The system should determine whether a proposed architecture is feasible across the specified operating horizon.

---

## 19. ADVANCED POWER-SYSTEM DYNAMIC AND TRANSIENT STUDIES

Create:

**Dynamic Stability and Transient Analysis Lab.**

This is an advanced extension of the initial industrial distribution product.

Investigate suitable tools for:

- Dynamic simulation.
- Motor transient studies.
- Generator response.
- Fault transients.
- Voltage recovery.
- Frequency response.
- Inverter-based resource behaviour.
- Control-system interaction.

Consider specialized tools and validated models rather than forcing every calculation into pandapower.

Where applicable, investigate:

- OpenDSS Dynamic mode.
- Simulink/Simscape Electrical.
- OPAL-RT HYPERSIM.
- OpenModelica or other suitable dynamic modelling systems.

Create adapters rather than coupling every module to one simulator.

Clearly distinguish:

- Steady-state analysis.
- RMS dynamic simulation.
- Electromagnetic transient simulation.

Do not describe a steady-state study as an EMT simulation.

Only display dynamic simulation features that have actually been implemented and tested.

---

## 20. POWER QUALITY AND HARMONIC SOURCE INVESTIGATION

Extend the power-quality module to investigate:

- Voltage sags.
- Voltage swells.
- Voltage imbalance.
- Current imbalance.
- Harmonic distortion.
- Transient disturbances.
- Resonance.
- Capacitor bank interaction.

Use suitable signal-processing and simulation methods.

Support FFT and harmonic spectrum analysis.

Where multiple nonlinear loads exist, investigate harmonic source attribution as an advanced research extension.

Do not claim exact source identification where the measurement configuration does not make the problem observable.

---

## 21. ELECTRICAL SAFETY INTELLIGENCE

Create a future-ready safety module.

Consider:

- Circuit breaker duty.
- Protection sensitivity.
- Overcurrent coordination.
- Earthing and grounding studies.
- Arc-flash energy calculations.
- Equipment withstand.
- Electrical clearances where relevant.

Arc-flash and grounding studies require accurate inputs, correct modelling and relevant standards.

Do not implement superficial safety warnings and claim compliance.

Implement these features only when their calculations and validation methodology are properly established.

---

# PART I — MULTI-OBJECTIVE OPTIMIZATION

## 22. CIRCUITPROOF OPTIMIZATION LAB

Create a dedicated Optimization Intelligence Engine.

Support:

### Economic objectives
- Capital expenditure.
- Equipment cost.
- Installation cost where available.
- Technical losses.
- Energy cost.
- Lifecycle cost where data exists.

### Electrical objectives
- Voltage deviations.
- Network losses.
- Equipment utilization.
- Transformer loading.
- Feeder loading.
- Reactive demand.

### Reliability objectives
- Critical-load continuity.
- N-1 performance.
- Backup supply.
- Redundancy.
- Operating flexibility.

### Sustainability objectives
- Energy consumption.
- Carbon intensity where input data exists.
- Renewable utilization.
- Estimated lifecycle emissions where supported.

Use:

- Pyomo.
- HiGHS.
- Appropriate nonlinear solvers.
- Mixed-integer models.
- Multi-objective optimization.
- Pareto-front methods.

Use hard engineering constraints for mandatory electrical limits.

Do not let a low-cost objective override critical safety or reliability conditions.

The system must provide multiple optimized alternatives.

Show:

1. Lowest-cost feasible candidate.
2. Lowest-loss feasible candidate.
3. Best specified reliability-cost trade-off.
4. Balanced solution.
5. Other Pareto-efficient candidates.

Explain why each candidate is different.

A Pareto-efficient result must not automatically be described as the best design for every engineer.

Allow users to define priorities.

---

## 23. ECONOMIC AND LIFECYCLE INTELLIGENCE

Add:

**Lifecycle Engineering Analyzer.**

Include:

- Initial capital expenditure.
- Operating costs where available.
- Electrical energy losses.
- Maintenance assumptions.
- Equipment replacement schedule.
- Asset useful-life assumptions.
- Discounted cash flow where input data is available.
- Lifecycle cost comparisons.

Where appropriate, calculate:

- Net present cost.
- Annual energy cost.
- Cost of technical losses.
- Estimated payback of equipment modifications.

Allow INR and USD currencies with explicit currency labels.

Do not combine currencies without a documented exchange-rate assumption.

Do not invent equipment prices.

Use a sourced or editable cost catalogue.

---

# PART J — STRESS TESTING AND ROBUSTNESS

## 24. GRIDSTRESS LAB

Build:

**GridStress Lab — Electrical System Crash-Test Environment.**

Its purpose is to find weaknesses before an electrical design is selected.

Generate supported stress conditions:

- Transformer outage.
- Feeder outage.
- Generator outage.
- Bus-section outage.
- Peak demand.
- Load growth.
- Low utility voltage.
- Equipment derating.
- Renewable generation variation.
- Selected combinations of contingencies.

Use:

- Constraint-based search.
- Combinatorial testing.
- Sensitivity-guided search.
- Parameter sweeps.
- Monte Carlo sampling.
- Optimization-driven scenario generation.

Identify:

- Vulnerable components.
- Critical buses.
- Overload risks.
- Voltage violations.
- Unserved critical loads.
- Protection weaknesses.
- Unresolved operating constraints.

Store every scenario for reproduction.

Distinguish single contingencies from multiple-event stress scenarios.

Do not claim all possible failure combinations have been tested.

---

# PART K — LIVE DIGITAL TWIN AND FUTURE RESEARCH EXTENSIONS

## 25. DIGITAL TWIN ARCHITECTURE

Prepare an extensible Digital Twin layer.

Initially implement a simulation-based digital twin.

The digital twin must maintain:

- Canonical electrical model.
- Design version.
- Operating scenarios.
- Simulation results.
- Model assumptions.
- Component state.
- Time-series data.

Future integrations may include:

- Smart meters.
- SCADA.
- PMU measurements.
- Industrial energy management systems.
- IoT gateways.
- OPC UA.
- MQTT.
- Modbus.
- Historical historian data.

Allow the model to be updated from real measurements where connected and authorized.

Implement model-versus-measurement comparison.

Investigate state estimation and parameter identification as future extensions.

Do not claim a real-time digital twin when the application only performs offline simulations.

---

## 26. AUTONOMOUS MICROGRID DESIGNER

Keep an extensible module for microgrid applications.

Support future research into:

- Grid-connected operation.
- Islanded operation.
- Distributed generation.
- Solar PV.
- Battery storage.
- Diesel generation.
- Load prioritization.
- Generator dispatch.
- Energy storage optimization.
- Operating reserve.
- Frequency response.
- Microgrid restoration.

Use appropriate steady-state and dynamic simulation tools.

This module should reuse CircuitProof's canonical network model, optimization and ProofCheck architecture.

---

## 27. COMPUTATIONAL ELECTROMAGNETIC DESIGN EXTENSION

Create a future research interface called:

**Maxwell Design Studio.**

This should not be confused with the current distribution network design engine.

Investigate a future capability to optimize electromagnetic devices through inverse design.

Possible applications:

- Inductors.
- Transformers.
- Electromagnetic actuators.
- Electric motor geometries.
- Magnetic circuits.

Potential tools to investigate:

- FEMM.
- Elmer FEM.
- Gmsh.
- GetDP.
- Suitable finite-element electromagnetic software.

Future capabilities could include:

- Field simulation.
- Magnetic flux density.
- Core losses.
- Copper losses.
- Thermal coupling.
- Geometry optimization.
- Material selection.
- Multi-physics design constraints.

Do not implement a fake electromagnetic design module using only generic AI-generated diagrams.

Any future inverse-design feature must use genuine electromagnetic equations and validated field solvers.

---

# PART L — PROOFCHECK AND THE ENGINEERING EVIDENCE SYSTEM

## 28. PROOFCHECK — FORMAL AND NUMERICAL VERIFICATION

This is the defining verification architecture.

Every engineering requirement must have a corresponding verification procedure where supported.

Use statuses:

- PASS.
- FAIL.
- UNKNOWN.
- NOT APPLICABLE.
- PENDING.

Missing data must never count as passing.

### Verification layers

Layer A: Structural verification.

- Connectivity.
- Topology.
- Component compatibility.
- Source paths.
- Model integrity.

Layer B: Numerical electrical verification.

- Load-flow limits.
- Voltage.
- Current.
- Transformer rating.
- Feeder rating.
- Short-circuit duties.
- Protection coordination.
- Contingency performance.

Layer C: Logical and formal verification.

- Discrete selections.
- Required component presence.
- Logical redundancy.
- Supported topology properties.
- Supported protection logic.

Use Z3 for appropriate logical constraints.

Use actual electrical solvers for power-flow and physical calculations.

A numerical result within a floating-point tolerance is not automatically a mathematical proof of all physical behaviour.

If formal numerical guarantees are needed, investigate validated numerics or interval methods.

### Evidence Record

Every verification must include:

- Evidence ID.
- Requirement ID.
- Project ID.
- Design version.
- Input hash.
- Calculation engine.
- Solver version.
- Configuration.
- Input values.
- Output.
- Units.
- Acceptance threshold.
- Tolerance.
- Solver status.
- Verification status.
- Timestamp.
- Explanation.
- Assumptions.
- Limitations.

Create downloadable evidence packages.

Every report must state exactly which checks were performed.

Do not call these packages statutory electrical safety certificates.

---

# PART M — GEMINI AI AND ENGINEERING AGENTS

## 29. GEMINI INTEGRATION

Use the official Google Gen AI Python SDK.

Read the current model, pricing, structured-output and tool-calling documentation before implementation.

Keep the model configurable through environment variables.

Gemini should perform:

- Requirement interpretation.
- Drawing interpretation.
- Clarification.
- Parameter extraction.
- Tool orchestration.
- Engineering report explanations.
- Design comparisons.
- Root-cause explanations supported by calculations.
- Session summaries.
- Observation summaries.

The free API may be used where applicable, but rate limits and data-handling terms must be considered.

Do not send confidential industrial information without appropriate user consent.

### Engineering agent architecture

Use specialized logical agents or services:

1. Requirements Agent.
2. Design Agent.
3. Simulation Agent.
4. Optimization Agent.
5. Protection Agent.
6. Verification Agent.
7. Engineering Adversary.
8. Repair Agent.
9. Documentation Agent.

These should be coordinated through a controlled backend orchestration layer.

Do not create agents merely to increase the number of AI components.

Each agent must have a clearly defined responsibility and permitted tools.

The LLM may request a computation but cannot fabricate its result.

### Controlled tool registry

Create an allowlist:

parse_requirements()

validate_requirements()

generate_architectures()

select_components()

validate_network()

run_load_flow()

run_short_circuit()

run_motor_starting()

run_harmonic_analysis()

run_protection_analysis()

run_contingency()

run_time_series()

run_optimization()

generate_adversarial_scenarios()

verify_constraints()

trace_dependencies()

repair_design()

compare_designs()

generate_report()

export_model()

Only authorized backend functions should execute.

Do not execute arbitrary AI-generated Python or shell commands.

---

# PART N — FILE INGESTION AND ENGINEERING DOCUMENT INTELLIGENCE

## 30. ADVANCED ENGINEERING DOCUMENT PROCESSING

Support:

- Hand-drawn electrical diagrams.
- Scanned single-line diagrams.
- PDF.
- PNG.
- JPG.
- SVG.
- Supported DXF.
- Excel load schedules.
- CSV time-series profiles.
- Equipment catalogues.
- Existing supported OpenDSS models.
- Existing supported pandapower models.

Build a unified ingestion service.

For every upload:

1. Identify type.
2. Validate format.
3. Parse document.
4. Extract symbols.
5. Extract parameters.
6. Identify electrical connections.
7. Build draft network.
8. Identify uncertainty.
9. Ask for confirmation.
10. Preserve source provenance.

The original drawing and reconstructed diagram must be displayed together.

Never assume ambiguous connectivity.

For CAD and proprietary engineering formats, investigate actual parser capabilities before promising compatibility.

---

# PART O — DESIGN MEMORY AND ENGINEERING KNOWLEDGE MANAGEMENT

## 31. PERSISTENT ENGINEERING MEMORY

CircuitProof must remember the state of each engineering project.

Store:

- Requirements.
- Conversations.
- Drawings.
- Extracted models.
- Architectures.
- Component selections.
- Simulation results.
- Optimization results.
- Verification evidence.
- Adversarial scenarios.
- Repair history.
- Design decisions.
- Engineering observations.
- Reports.
- Export history.

Support queries such as:

"Why did we reject Main Tie Main?"

"Which architecture had the lowest losses?"

"What caused the undervoltage on Bus B3?"

"Which requirements are still failing?"

"What changed between V1 and V4?"

Retrieve actual engineering evidence from the database.

Do not rely on an LLM's conversational memory as the source of truth.

## 31.1 SESSION SUMMARIES

Generate structured summaries containing:

- Project objective.
- Work completed.
- Current design.
- Components.
- Parameter changes.
- Simulations.
- Results.
- Failures.
- Decisions.
- Outstanding tasks.

## 31.2 OBSERVATION REGISTER

Each observation must include:

- ID.
- Description.
- Related equipment.
- Evidence reference.
- Design version.
- Severity.
- Timestamp.
- Status.
- Suggested action.

Distinguish calculated observations from AI suggestions.

## 31.3 DESIGN DECISION REGISTER

Record:

- Decision.
- Alternatives considered.
- Engineering reason.
- Supporting results.
- Evidence.
- Author.
- Status.
- Timestamp.

---

# PART P — EXPORT AND INTEROPERABILITY

## 32. MULTI-ENGINEERING SOFTWARE EXPORT

Create dedicated export adapters.

Support:

1. CircuitProof native JSON.
2. pandapower Python and network export.
3. OpenDSS `.dss`.
4. MATLAB `.m` and `.mat`.
5. Simulink / Simscape Electrical where genuine model generation is supported.
6. OPAL-RT HYPERSIM native integration or clearly labelled interchange packages.
7. PDF, DOCX, XLSX, CSV and SVG engineering deliverables.

### MATLAB

Generate:

- Executable MATLAB scripts where supported.
- Parameter files.
- Network construction data.
- Simulation setup scripts.

### Simulink / Simscape

Investigate genuine model-generation APIs and supported component libraries.

Do not create fake `.slx` files by changing file extensions.

### HYPERSIM

Inspect official OPAL-RT documentation.

Investigate native APIs and supported import/export methods.

Do not invent proprietary formats.

If native generation is unavailable, produce a validated interchange package with:

- Network topology.
- Component mapping.
- Parameters.
- Connectivity.
- Simulation settings.
- Conversion instructions.
- Unsupported component report.

### Export validation

Every adapter must generate a compatibility report.

Report:

- Supported components.
- Unsupported components.
- Parameter mapping.
- Approximations.
- Dependencies.
- Export status.
- Validation status.

Where target software is installed and accessible, test an actual import or simulation.

---

# PART Q — ADVANCED REPORTING AND ENGINEERING DOCUMENTATION

## 33. AUTOMATED ENGINEERING DOSSIER

Create a complete final engineering report.

Include:

1. Cover page.
2. Executive summary.
3. Requirements.
4. Design assumptions.
5. Architecture alternatives.
6. Selected design.
7. Single-line diagram.
8. Equipment schedules.
9. Transformer sizing.
10. Cable and feeder schedules.
11. Load-flow analysis.
12. Voltage analysis.
13. Power losses.
14. Short-circuit analysis.
15. Protection coordination.
16. Motor-starting analysis where supported.
17. Harmonic analysis where supported.
18. Time-series analysis.
19. Contingency analysis.
20. Robustness analysis.
21. Optimization results.
22. Engineering Adversary results.
23. Design repairs.
24. ProofCheck matrix.
25. Verification evidence.
26. Engineering observations.
27. Design decisions.
28. Version history.
29. Export details.
30. Standards references.
31. Assumptions and limitations.
32. Final recommendations.

Support PDF, DOCX, XLSX, CSV and JSON.

The report must be generated from persisted actual results.

Never invent numerical results or engineering conclusions.

---

# PART R — VISUAL AND USER EXPERIENCE

## 34. PRODUCT DESIGN PHILOSOPHY

CircuitProof must be sophisticated internally and simple externally.

Use:

- Professional engineering workstation aesthetic.
- Dark theme by default.
- Optional light theme.
- Clean typography.
- Minimal clutter.
- Technical but readable visualizations.
- Consistent component hierarchy.
- Responsive desktop-first workspace.

Do not make every engineering feature a separate dashboard.

The user primarily interacts through:

1. Engineering chat.
2. Single-line diagram.
3. Component and parameter context.
4. Simulation results.
5. Optimization and verification.
6. Reports and exports.

Advanced modules should appear contextually.

Every button must work.

Every engineering graph must use actual stored or freshly calculated data.

Every loading, error and unsupported state must be shown clearly.

---

# PART S — SOFTWARE AND DATABASE ARCHITECTURE

## 35. REQUIRED TECHNOLOGY STACK

Frontend:

- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- React Router.
- React Flow / XYFlow.
- Plotly.js.

Backend:

- Python.
- FastAPI.
- Pydantic.
- SQLAlchemy.
- Alembic.

Electrical:

- pandapower.
- OpenDSS.
- NumPy.
- SciPy.
- SymPy.
- NetworkX.

Optimization:

- Pyomo.
- HiGHS.

Verification:

- Z3.
- Engineering numerical validators.
- Dependency DAG.
- Evidence manager.

AI:

- Google Gemini API using official SDK.

Database:

- PostgreSQL.

Testing:

- Pytest.
- Vitest.
- Playwright.
- React Testing Library.

Deployment:

- Docker.
- Docker Compose.
- Firebase Hosting for the React frontend, if this remains the selected hosting service.
- A separate supported hosting provider for FastAPI and PostgreSQL.

Keep the frontend and backend deployment architecture separate.

Firebase Hosting does not automatically execute the Python electrical engineering backend.

## 36. DATABASE

Create normalized entities for:

- Users.
- Projects.
- Conversations.
- Messages.
- Attachments.
- Requirements.
- Canonical networks.
- Model versions.
- Electrical components.
- Equipment catalogue.
- Architecture candidates.
- Simulation jobs.
- Simulation results.
- Optimization runs.
- Verification records.
- Evidence packages.
- Dependency edges.
- Adversarial scenarios.
- Repair proposals.
- Contingency studies.
- Motor studies.
- Harmonic studies.
- Time-series studies.
- Robustness runs.
- Stress-test runs.
- Observations.
- Design decisions.
- Session summaries.
- Export jobs.
- Reports.
- Audit logs.

All engineering results must reference the exact model version and input configuration.

Maintain database consistency and project ownership.

## 37. BACKEND SERVICES

Use modular service boundaries for:

- Authentication.
- Requirements compilation.
- Canonical network model.
- Network validation.
- Architecture generation.
- Equipment selection.
- Load flow.
- Short circuit.
- Protection.
- Motor studies.
- Harmonics.
- Time series.
- Optimization.
- Adversarial validation.
- Verification.
- Dependency tracking.
- Repair.
- Robust design.
- Stress testing.
- Export.
- Reporting.
- Project memory.

Long-running jobs must use background execution and expose progress.

Do not block all application requests during lengthy simulations or optimization.

---

# PART T — RESEARCH, BENCHMARKS AND SCIENTIFIC VALIDATION

## 38. RESEARCH LITERATURE REVIEW

Maintain a structured research library.

Investigate:

- Automatic industrial electrical distribution design.
- Distribution network reconfiguration.
- MILP distribution planning.
- Multi-objective network optimization.
- Formal verification of protection systems.
- Proof-carrying code and its adaptation.
- LLM-assisted power-system simulation.
- Requirements-driven design automation.
- LLM-driven grid structure synthesis.
- Engineering code validation.
- Robust power-system optimization.
- Adversarial scenario generation.
- Automated electrical system repair.
- Time-series and dynamic power systems.

Review commercial products and relevant academic work.

Compare CircuitProof against:

- ETAP.
- DIgSILENT PowerFactory.
- Siemens PSS SINCAL.
- OpenDSS.
- pandapower.
- Other relevant engineering platforms.

Do not claim novelty by ignoring established software.

Document:

- Existing capabilities.
- Research limitations.
- Research gaps.
- Proposed contribution.
- Experimental evidence.
- Limitations.

Do not claim first-of-its-kind or patented innovation without a legitimate prior-art and patent investigation.

## 39. BENCHMARK NETWORKS

Use:

- IEEE 13-node feeder.
- IEEE 33-bus.
- IEEE 34-node feeder.
- IEEE 37-node feeder.
- IEEE 69-bus.
- IEEE 123-node feeder.
- NREL SMART-DS where suitable.

Respect dataset licensing and documentation.

## 40. CPIDB — CIRCUITPROOF INDUSTRIAL DESIGN BENCHMARK

Create a synthetic benchmark dataset for industrial electrical distribution design.

Include 50–100 design cases where feasible.

Vary:

- Maximum demand.
- Voltage levels.
- Transformer options.
- Load groups.
- Equipment ratings.
- Cable lengths.
- Load power factor.
- Critical load percentage.
- Generator availability.
- Budget.
- Redundancy requirements.
- Operating scenarios.

Each benchmark must contain:

- Requirements.
- Equipment catalogue.
- Allowed design choices.
- Constraints.
- Scenarios.
- Reference feasibility information.
- Calculation configuration.

Do not pretend a reference solution is unique when many feasible solutions exist.

Store provenance and reproducible generation scripts.

## 41. COMPARATIVE EXPERIMENTS

Compare:

A. Predefined or manually specified reference architecture.

B. Automatic generation without simulation feedback.

C. Generation with simulation and optimization.

D. Full CircuitProof with ProofCheck and dependency tracking.

E. Full CircuitProof with adversarial scenario search and automated repair.

Measure:

- Feasibility rate.
- Design cost.
- Electrical losses.
- Voltage deviations.
- Equipment utilization.
- Critical-load supply.
- N-1 satisfaction.
- Design generation time.
- Simulation time.
- Optimization time.
- Repair success.
- False PASS rate.
- Re-verification computational savings.
- Cross-solver agreement.
- Robustness across tested scenarios.

Store raw experimental results.

Generate charts from actual experimental outputs.

Never invent percentage improvements.

Set zero false PASS as a critical test target, but report it as achieved only if the tested evidence supports that conclusion.

---

# PART U — ENGINEERING STANDARDS, ASSUMPTIONS AND SAFETY

## 42. STANDARDS-AWARE DESIGN

Build a versioned standards registry covering relevant editions of:

- IEC 60364.
- IEC 60909.
- IEC 60947.
- IEC 60255.
- IEEE C37.112.
- Relevant BIS standards such as IS 732.

Each implemented rule must reference:

- Standard.
- Edition.
- Requirement.
- Implemented calculation or check.
- Inputs.
- Test cases.
- Implementation status.

Use legally accessible references and appropriately licensed standards.

Never claim full compliance with a standard unless all applicable requirements within the declared scope have actually been implemented and validated.

## 43. ENGINEERING SAFETY

CircuitProof is an engineering design and decision-support application.

It is not an autonomous authority for physical installation approval.

Never:

- Fabricate a passing engineering result.
- Ignore missing input data.
- Treat an inconclusive solver as valid.
- Hide electrical assumptions.
- Claim an unsupported standard certification.
- Execute actual switching commands without a separate authorized and validated operational control system.
- Claim field safety based only on software simulation.

Human engineering approval remains mandatory for real-world installation decisions.

---

# PART V — SECURITY AND API MANAGEMENT

## 44. AUTHENTICATION SECURITY

Preserve Firebase Authentication.

Use Firebase Admin token verification in the backend.

Ensure:

- Google Sign-In works.
- Phone OTP works where configured.
- Sessions persist correctly.
- Backend verifies Firebase ID tokens.
- User projects remain isolated.

Keep service-account credentials outside Git.

The previously exposed service-account private key must remain revoked and must not be reused.

Do not expose Gemini API keys or Firebase Admin credentials in frontend code.

## 45. API AND DATA SECURITY

Implement:

- Authorization.
- Input validation.
- Secure upload handling.
- File size limits.
- File type validation.
- Audit logging.
- Rate limiting.
- Proper error handling.
- Secrets management.
- Database access controls.

Gemini-generated function calls must be restricted to approved backend tools.

Never execute arbitrary LLM-generated Python or terminal commands.

---

# PART W — COMPLETE SIX-MONTH IMPLEMENTATION PRIORITIES

## 46. DEVELOPMENT PRIORITY LEVELS

Because this is a six-month major project, prioritize capabilities based on engineering and research value.

Do not create superficial versions of every advanced module.

### PRIORITY 1 — ESSENTIAL PRODUCT FOUNDATION

Implement fully:

- Authentication.
- Conversational workspace.
- Persistent engineering projects.
- Requirements compiler.
- Gemini integration.
- File and drawing uploads.
- Diagram reconstruction.
- Canonical electrical model.
- Component library.
- Single-line diagram editor.
- Actual load-flow calculations.
- Short-circuit calculations.
- Analysis results.
- Project versioning.
- Reports and native project export.

### PRIORITY 2 — CORE RESEARCH BREAKTHROUGH

Implement as functional research modules:

- Autonomous DesignSpace Explorer.
- Automatic equipment sizing.
- Multi-objective optimization.
- Security-constrained N-1 optimization.
- ProofCheck evidence engine.
- Dependency-aware verification.
- Engineering Adversary.
- Counterexample generation.
- Automated design repair.
- Reverification.
- Independent OpenDSS validation.

### PRIORITY 3 — ADVANCED ELECTRICAL ENGINEERING

Implement as functional modules within supported scopes:

- Dynamic motor starting.
- Protection coordination synthesis.
- Time-series power flow.
- Power quality and harmonic analysis.
- Switching and restoration optimization.
- Sensitivity analysis.
- Robust design.

### PRIORITY 4 — RESEARCH EXTENSIONS

Build the architecture and implement the highest-value feasible extensions:

- Advanced stress testing.
- Monte Carlo simulation.
- Robust optimization.
- Digital-twin synchronization.
- Advanced dynamic stability.
- Electromagnetic design interface.
- Autonomous microgrid design.
- Arc-flash and grounding studies.
- Lifecycle cost and sustainability analysis.
- Advanced external simulator integrations.

Do not sacrifice the core design, optimization, verification and self-repair workflow to create superficial future features.

---

# PART X — SIX-MONTH ROADMAP

## MONTH 1: PRODUCT AND MODEL FOUNDATION

Implement:

- Firebase Authentication.
- User accounts.
- Chat workspace.
- Projects.
- Requirements compiler.
- Gemini interpretation.
- Canonical electrical model.
- Component configuration.
- Basic drawing ingestion.

Deliverable:

A functioning conversational engineering workspace that creates and saves validated electrical network models.

## MONTH 2: ELECTRICAL DESIGN AND SIMULATION

Implement:

- Interactive single-line diagram.
- Architecture generation.
- Equipment models.
- Load flow.
- Voltage analysis.
- Transformer and feeder analysis.
- Short-circuit analysis.

Deliverable:

An editable electrical design system connected to actual engineering solvers.

## MONTH 3: AUTOMATIC DESIGN AND OPTIMIZATION

Implement:

- DesignSpace Explorer.
- Equipment selection.
- Candidate generation.
- Pyomo optimization.
- HiGHS.
- Pareto analysis.
- Cost and performance comparison.
- N-1 constraints.

Deliverable:

A system capable of generating and comparing multiple feasible electrical architectures.

## MONTH 4: PROOFCHECK AND SELF-REPAIR

Implement:

- Requirement-to-verification mapping.
- Numerical verification.
- Z3 logical verification.
- Evidence bundles.
- Dependency DAG.
- Model hashing.
- Incremental recalculation.
- Engineering Adversary.
- Counterexample generation.
- Automated repair.

Deliverable:

A system that can challenge a proposed design, discover supported failure conditions, repair it and produce new verification evidence.

## MONTH 5: ADVANCED ELECTRICAL ANALYSIS

Implement:

- Dynamic motor starting.
- Protection coordination.
- Harmonic analysis.
- Time-series studies.
- Switching restoration.
- Scenario Lab.
- Robust design.
- Stress testing.

Deliverable:

An advanced industrial electrical engineering simulation and reliability assessment environment.

## MONTH 6: RESEARCH AND FINAL PRODUCT

Implement and validate:

- OpenDSS comparison.
- MATLAB integration.
- HYPERSIM-compatible export workflow.
- Engineering reports.
- Session summaries.
- Engineering observations.
- CPIDB.
- Comparative experiments.
- User experience refinement.
- Deployment.
- Complete testing.

Deliverable:

A research-grade, demonstrably functional CircuitProof product and comprehensive engineering dossier.

---

# PART Y — EXACT END-TO-END SIGNATURE DEMONSTRATION

## 47. THE MEDAL-WORTHY DEMONSTRATION

Build one complete, reproducible flagship use case:

**2 MW Industrial Manufacturing Facility — Autonomous Electrical Distribution Design.**

Initial example parameters:

- Maximum demand: 2 MW.
- Frequency: 50 Hz.
- Utility supply: 11 kV.
- LV distribution: 415 V.
- Two intended transformers.
- Critical load: 40%.
- Backup diesel generator.
- N-1 redundancy.
- Configurable minimum power factor.
- Configurable voltage limits.
- Configurable project budget.

Treat these as user-confirmable requirements, not immutable hardcoded assumptions.

Missing utility fault level, transformer impedance, cable data and generator ratings must be explicitly requested or selected from an identified sample catalogue.

### Live demonstration sequence

1. User signs in.
2. Creates a project.
3. Describes the manufacturing facility.
4. CircuitProof compiles the requirements.
5. User uploads a hand-drawn electrical sketch.
6. CircuitProof reconstructs the network.
7. User confirms uncertain connectivity.
8. CircuitProof builds its canonical network.
9. DesignSpace Explorer generates multiple candidate architectures.
10. Equipment Intelligence selects eligible equipment.
11. CircuitProof generates interactive single-line diagrams.
12. User compares alternative architectures.
13. Simulation Intelligence performs load flow.
14. Short-circuit analysis is performed.
15. Transformer and feeder loading are calculated.
16. Motor starting and power-quality studies are performed where configured and supported.
17. Optimization Lab searches for better architectures.
18. Pareto trade-offs are shown.
19. N-1 contingency analysis is executed.
20. Engineering Adversary searches for design failures.
21. A deliberately undersized transformer is introduced as a test.
22. CircuitProof detects the violation.
23. Root-Cause Intelligence investigates the problem.
24. Self-Repair generates multiple corrective configurations.
25. The corrected options are simulated and optimized.
26. The user approves a correction.
27. Dependency-aware verification invalidates outdated evidence and recalculates affected results.
28. ProofCheck generates updated verification records.
29. GridStress Lab tests selected additional conditions.
30. Robustness analysis evaluates configured uncertainty ranges.
31. CircuitProof produces session summaries and engineering observations.
32. The final engineering dossier is generated.
33. The user exports the design to supported external formats.
34. The entire project is preserved for future sessions.

All results must be generated by actual calculations.

---

# PART Z — REQUIRED REPOSITORY STRUCTURE

## 48. MODULAR CODE ORGANIZATION

Use a structured architecture similar to:

CIRCUITPROOF/
|
|-- frontend/
|   |-- src/
|       |-- app/
|       |-- components/
|       |-- features/
|       |   |-- authentication/
|       |   |-- dashboard/
|       |   |-- projects/
|       |   |-- chat/
|       |   |-- requirements/
|       |   |-- file-ingestion/
|       |   |-- diagram/
|       |   |-- components-library/
|       |   |-- simulation/
|       |   |-- power-quality/
|       |   |-- motor-analysis/
|       |   |-- protection/
|       |   |-- architecture/
|       |   |-- optimization/
|       |   |-- adversary/
|       |   |-- proofcheck/
|       |   |-- repair/
|       |   |-- scenarios/
|       |   |-- robustness/
|       |   |-- stress-testing/
|       |   |-- observations/
|       |   |-- reports/
|       |   |-- exports/
|       |-- services/
|       |-- hooks/
|       |-- types/
|       |-- utils/
|
|-- backend/
|   |-- app/
|       |-- api/
|       |-- auth/
|       |-- core/
|       |-- database/
|       |-- models/
|       |-- schemas/
|       |-- services/
|       |-- engineering/
|       |   |-- requirements_compiler/
|       |   |-- canonical_model/
|       |   |-- network_validation/
|       |   |-- architecture_generation/
|       |   |-- equipment_sizing/
|       |   |-- load_flow/
|       |   |-- short_circuit/
|       |   |-- voltage_analysis/
|       |   |-- transformer_analysis/
|       |   |-- cable_analysis/
|       |   |-- motor_dynamics/
|       |   |-- harmonics/
|       |   |-- protection/
|       |   |-- contingency/
|       |   |-- time_series/
|       |   |-- restoration/
|       |   |-- optimization/
|       |   |-- adversarial_engine/
|       |   |-- verification/
|       |   |-- dependency_tracking/
|       |   |-- root_cause/
|       |   |-- repair/
|       |   |-- robust_design/
|       |   |-- stress_testing/
|       |   |-- digital_twin/
|       |   |-- export_adapters/
|       |   |-- reporting/
|       |-- ai/
|       |   |-- gemini/
|       |   |-- prompts/
|       |   |-- tools/
|       |   |-- orchestration/
|       |-- tests/
|
|-- benchmarks/
|   |-- ieee/
|   |-- industrial/
|   |-- cpidb/
|   |-- scenarios/
|   |-- reference_results/
|   |-- experiments/
|
|-- documentation/
|
|-- scripts/
|-- docker-compose.yml
|-- .env.example
|-- .gitignore
|-- README.md
|-- PROJECT_STATUS.md

Adapt the existing repository rather than forcing a wholesale rewrite.

---

# PART AA — TESTING AND ENGINEERING VALIDATION

## 49. AUTOMATED TESTING

Testing must be included throughout development.

### Unit Tests

Test:

- Electrical equations.
- Unit conversions.
- Component models.
- Topology.
- Connectivity.
- Load flow.
- Fault calculations.
- Protection curves.
- Motor models.
- Harmonic calculations.
- Optimization constraints.
- Verification predicates.
- Dependency tracking.
- Repair algorithms.
- Export adapters.

### Reference Engineering Tests

Use IEEE benchmarks and documented engineering references.

Test:

- Expected voltage profiles.
- Power balance.
- Transformer loading.
- Fault levels.
- Network losses.
- Optimization feasibility.
- Contingency outcomes.

Use appropriate numerical tolerances.

### Safety-Critical Verification Tests

Specifically test:

- Missing inputs do not generate PASS.
- Non-converged simulation does not generate PASS.
- Invalid model does not produce successful verification.
- Unsupported calculations are identified.
- Stale evidence is invalidated.
- Incorrect equipment ratings produce violations where appropriate.
- Project versions remain consistent.

### Integration Tests

Test complete frontend and backend connections.

### End-to-End Tests

Test the full signature demonstration.

Use test doubles for external services in isolated unit tests.

Distinguish mocked testing from actual external-simulator validation.

Do not claim tests have passed if they have not been run.

---

# PART AB — SECURITY AND DATA MANAGEMENT

## 50. SECURITY RULES

Implement:

- Firebase token verification.
- User authorization.
- Project ownership.
- File upload restrictions.
- Environment-based credentials.
- Audit logging.
- Secure database operations.
- Rate limiting.
- Safe exception handling.

Keep:

- Firebase Admin credentials outside the repository.
- Gemini keys on the backend.
- Database credentials private.
- Uploaded private industrial drawings access-controlled.

The previously exposed Firebase service-account key must be revoked and replaced.

Never include private keys in prompts, source files or client-side bundles.

---

# PART AC — FINAL DOCUMENTATION

## 51. MAINTAIN THE FOLLOWING DOCUMENTATION

Create or update:

README.md

MASTER_PRODUCT_SPECIFICATION.md

SYSTEM_ARCHITECTURE.md

USER_WORKFLOW.md

ENGINEERING_METHODOLOGY.md

ENGINEERING_ASSUMPTIONS.md

RESEARCH_CONTRIBUTIONS.md

LITERATURE_REVIEW.md

RESEARCH_GAP.md

RESEARCH_DECISIONS.md

REQUIREMENTS_COMPILER.md

DESIGN_SPACE_EXPLORER.md

OPTIMIZATION_METHODOLOGY.md

MOTOR_STARTING_ANALYSIS.md

POWER_QUALITY_ANALYSIS.md

PROTECTION_COORDINATION.md

ENGINEERING_ADVERSARY.md

PROOFCHECK_SPECIFICATION.md

DEPENDENCY_TRACKING.md

AUTOMATIC_REPAIR.md

ROBUST_DESIGN.md

STRESS_TESTING.md

DIGITAL_TWIN_ROADMAP.md

INTEROPERABILITY.md

BENCHMARKING_METHODOLOGY.md

API_DOCUMENTATION.md

DATABASE_SCHEMA.md

VALIDATION_METHODOLOGY.md

PROJECT_STATUS.md

USER_GUIDE.md

Every document must reflect actual implementation status.

Never document a future or unimplemented feature as completed.

---

# PART AD — COPILOT DEVELOPMENT BEHAVIOUR

## 52. HOW YOU MUST EXECUTE THIS PROJECT

### STEP 1: AUDIT THE REPOSITORY

Inspect the complete repository.

Determine:

- Current frontend architecture.
- Current backend architecture.
- Authentication status.
- Database status.
- Existing Gemini integration.
- Existing engineering engines.
- Existing design modules.
- Existing test coverage.
- Existing deployment configuration.

Do not overwrite working implementation.

### STEP 2: RECONCILE THE SPECIFICATION

Compare the repository against this entire master specification.

Create a structured implementation matrix:

- Already implemented.
- Implemented but incomplete.
- Missing.
- Requires external dependency.
- Research extension.
- Unsupported by current environment.

Identify the most important gaps.

### STEP 3: IMPLEMENT IN PRIORITY ORDER

Work through complete functional vertical slices.

Do not attempt to code all modules in one uncontrolled generation operation.

However, do not stop at writing plans.

Start implementing immediately.

### STEP 4: CONNECT MODULES

Ensure that:

- Frontend and backend communicate.
- Chat and engineering models are synchronized.
- Diagram and canonical network are synchronized.
- Simulation uses the current model version.
- Optimization uses actual simulation results.
- ProofCheck uses actual requirements and evidence.
- Engineering Adversary uses reproducible scenarios.
- Repair produces new model versions.
- Export adapters use the correct canonical model.

### STEP 5: TEST EACH MILESTONE

Run:

- Backend tests.
- Frontend tests.
- Type checking.
- Linting.
- Engineering reference tests.
- Integration tests.
- End-to-end tests.

Fix errors before declaring a feature functional.

### STEP 6: MAINTAIN PROGRESS

Update PROJECT_STATUS.md after every major development session.

Record:

- Files modified.
- Modules implemented.
- Features completed.
- Features partially completed.
- Tests actually run.
- Results.
- Limitations.
- Remaining issues.
- Next implementation task.

When development is interrupted, preserve the exact state.

### STEP 7: CONTINUE IMPLEMENTATION

Do not repeatedly ask for permission for normal technical decisions.

Make sensible architectural decisions.

If critical electrical parameters are missing, ask for them or explicitly mark them as unknown.

Do not manufacture values.

If an advanced feature depends on an unavailable licensed solver, implement a suitable adapter boundary and document the requirement.

Do not build fake versions.

---

# PART AE — FINAL PRODUCT ACCEPTANCE

## 53. WHAT COUNTS AS A COMPLETED PRODUCT

CircuitProof must not be marked complete merely because all application pages render.

A capability is complete only when:

1. Its user interface exists.
2. Its backend exists.
3. Its engineering logic exists.
4. Inputs are validated.
5. Actual calculations are performed.
6. Results are reproducible.
7. Results are persisted correctly.
8. Failures are handled.
9. Tests are written and executed.
10. Documentation is accurate.

The final system must support the complete signature demonstration.

At the end, conduct a full application audit covering:

- Broken routes.
- Broken APIs.
- Invalid models.
- Engineering formula errors.
- Unit inconsistencies.
- Solver convergence.
- Database inconsistencies.
- Incorrect design versions.
- Stale verification records.
- False PASS outcomes.
- Broken exports.
- Security vulnerabilities.
- Non-functional UI controls.
- Missing dependencies.
- Performance bottlenecks.

Produce an honest final technical report.

---

# PART AF — THE FINAL PRODUCT IDENTITY

CircuitProof is not intended to be merely an AI assistant for electrical engineers.

It is intended to create a new engineering workflow.

An engineer describes an electrical system.

CircuitProof understands what must be designed.

It generates different electrical architectures.

It calculates their physical behaviour.

It optimizes their topology and components.

It challenges the selected design.

It finds counterexamples and weaknesses.

It identifies engineering root causes.

It generates corrective alternatives.

It recalculates and verifies the revised design.

It maintains a reproducible engineering evidence trail.

It exports the result for further use in professional engineering environments.

**The defining capability is not that CircuitProof can design an electrical system. It is that CircuitProof can design, challenge, improve and verify an electrical system through an integrated computational engineering process.**

# FINAL COMMAND TO COPILOT

You now have the complete CircuitProof product and research specification.

Start by inspecting the existing repository and auditing every feature against this specification.

Do not create another project.

Do not replace working modules unnecessarily.

Do not respond with another large development plan.

Update the existing application.

Begin with the highest-priority incomplete functional milestone.

Write actual code.

Connect the frontend, backend, database and electrical computation engines.

Run the application.

Run tests.

Fix errors.

Validate electrical results.

Continue development in a disciplined, incremental manner.

Implement the core research contributions before superficial future extensions.

Maintain PROJECT_STATUS.md and engineering documentation continuously.

If the implementation cannot complete every advanced capability within the available development environment or development period, preserve the architecture, implement the highest-value achievable features properly and clearly document the remaining work.

Never claim an unavailable or untested feature is complete.

**THE FINAL GOAL IS TO BUILD CIRCUITPROOF INTO A FULLY FUNCTIONAL, USER-FRIENDLY, INDUSTRY-ORIENTED AND RESEARCH-GRADE AUTONOMOUS ELECTRICAL ENGINEERING DESIGN, SIMULATION, OPTIMIZATION, ADVERSARIAL VERIFICATION AND SELF-REPAIR PLATFORM.**

BEGIN BY AUDITING THE EXISTING CODEBASE AND IMPLEMENTING THE NEXT COMPLETE FUNCTIONAL MILESTONE.