# Engineering Adversary and reviewed changes

## Reproduce the industrial study

1. Create the industrial demo project. The example has an 11 kV source, 415 V distribution, 50 Hz, 40% critical demand, 2 MW maximum demand and 5% planned growth. The modeled base is 2.10 MW. Confirm the illustrative fault data, equipment, load growth and costs before adapting the case.
2. Generate and select the dual-transformer architecture. Open **Engineering Adversary**. Choose 80% low demand, 120% high demand, 0.07 pu offset and three demand levels. The deliberately wide source variation tests the 0.95–1.05 pu project limits.
3. Select the 120% cell at zero offset. Replay it, inspect bus voltages and compare the two independent changes to CBL_NONCRIT. Select **Use this change** for six runs, then **Preview change**. The original has five runs.
4. Inspect changed parameters, affected rules, price and measurements. Approve here or in the project conversation. Approval writes a new version, runs nominal ProofCheck and queues the same grid of operating points. **View repeated challenge** opens the new study. Rejecting leaves the network unchanged.
5. Download **Evidence JSON** for both completed studies. The exports include project requirements, the model, solver readings and proposed changes. Treat project exports as sensitive. A historical sample can be replayed, while a new edit requires the current design and requirements.

### Measured example

These are the [first run](examples/Challenge.json) and [approved revision](examples/Recheck.json) from the browser test. The [before](examples/Challenge.png) and [after](examples/Recheck.png) screenshots use the real study page with a test navigation bar. All values below are at 2.52 MW demand and zero grid offset unless indicated.

| Result | Five runs | Six runs | Seven runs, trial only |
| --- | ---: | ---: | ---: |
| Noncritical feeder loading | 91.12% | 75.62% | 64.63% |
| Minimum voltage in pu | 0.96448 | 0.96841 | 0.9712 |
| Active losses in kW | 57.845 | 52.781 | 49.215 |
| Illustrative incremental equipment price in USD | 0 | 23,400 | 46,800 |
| Samples with a violation across the full sweep | 7 of 9 | 6 of 9 | Unmeasured |

Six runs resolve the 80% overload at this point. At the same demand with −0.07 pu source offset the revised peak feeder loading is 81.84% and minimum voltage is 0.89481 pu. All six nonzero offsets violate at least one voltage limit. The source itself is outside the specified range. Additional cable capacity alone cannot bring a fixed slack voltage inside that range. Examine the source assumptions and the applicable voltage window before selecting equipment.

### Offline replay

From the backend directory with the project Python environment active, run

```sh
python -m app.engineering.replay_study ../documentation/examples/Challenge.json
python -m app.engineering.replay_study ../documentation/examples/Recheck.json
```

The command reads the saved model and requirements, checks the method, pandapower version, hashes and point grid, then recomputes all samples and trials. It ignores timestamps and reference labels in the sample comparison. Exit code 0 means exact agreement, 1 indicates differing samples and 2 indicates invalid inputs. Use the same backend revision, catalogue and numerical environment. Floating-point or dependency changes can affect exact equality. Reproduction establishes computational consistency only. The files are unsigned.

## Study definitions

- Each run tests nominal demand and the two requested endpoints, optionally adding the midpoint on each side of nominal. Each distinct level is paired with zero and both signs of the requested offset. Duplicate points collapse. The range is 10–100% on the low side, 100–200% on the high side, and 0–0.1 pu offset. Each grid setpoint must remain strictly between 0.8 and 1.2 pu. At most 15 points are tested.
- The engine deep-copies the canonical model and scales active and reactive load together, retaining demand factors. It shifts all active grid setpoints equally and holds switching and dispatch fixed. Each sample uses balanced AC Newton–Raphson load flow. This sweep has no random inputs.
- LF-002 checks voltages, LF-004 transformer loading and LF-005 feeder loading. Comparisons use unrounded solver values. The lower of project and individual thermal limits governs each device. Missing installation metadata makes the affected cable rating unknown. Active and reactive mismatch must each be below 0.001 in MW and MVAr respectively.
- A numerical violation takes precedence over unknowns on other equipment. Incomplete, unbalanced or failed calculations remain inconclusive. A sample with no violation observed carries no implication about other operating points, transients, protection, N−1 or statutory approval.
- For the largest loading-to-limit ratio among violating cables and transformers, the engine tries one and two additional cable runs or up to two compatible higher catalogue transformer sizes. Each trial starts from the same base. A revised load flow records target loading, costs, losses, minimum voltage and remaining violations. This is a local comparison. It does not optimize all components or establish physical root cause. The model assumes equal current sharing and unchanged installation factors. Review grouping, space, protection, fault duty and installation costs separately.

## Conversation and drawing controls

Use an exact device ID from the diagram. The supported grammar is deterministic. Examples include `run load flow`, `increase industrial load by 20%`, `decrease load LD_1 by 5%`, `change TX_1 to 2.5 MVA`, `set CBL_NONCRIT to 6 runs` and `add 300 kvar capacitor bank at BUS_LV_MAIN`. IDs vary with the model. Unsupported instructions return guidance without changing equipment. A direct demand edit changes the model, leaving the compiled requirement as the comparison basis.

The diagram inspector and conversation share the same proposal service. **Preview restore** creates a proposal from an earlier approved snapshot in the same network. Approval records another version, preserving intervening history. A stale proposal must be previewed again. A manual change outside a challenge runs nominal ProofCheck on approval. Start a new sweep to test additional operating conditions.

## Operations

The project API is described in [the workflow reference](API_DOCUMENTATION.md). Sweeps use an in-process FastAPI background task with a separate SQLAlchemy session. Each completed point is committed. A server termination can leave a run marked running. The page allows a fresh run after a minute without progress. There is no automatic recovery after restart. Retain the original run when investigating failures.
