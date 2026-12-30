# Engineering workflow research notes

Reviewed 30 December 2026. This focused review supports the bounded AC study and evidence workflow. Vendor descriptions establish documented functionality. No commercial solver was executed or scored.

## Prior work and implications

| Source | Existing work | Implication for CircuitProof |
| --- | --- | --- |
| [ETAP contingency analysis](https://etap.com/product/contingency-analysis) and [PowerFactory contingency analysis](https://www.digsilent.de/en/contingency-analysis.html) | Commercial systems already assess outages, network limits and critical cases. PowerFactory describes multiple time phases and remedial switching rules. | Report exactly which contingencies are modeled. The new demand and source grid holds switches fixed. Existing outage screening is a separate study. |
| [Siemens PSS SINCAL electricity modules](https://www.siemens.com/en-us/products/pss-software/pss-sincal-electricity/) | Established network planning tooling combines electrical analyses in a common environment. | A shared diagram and simulation model alone cannot substantiate a research novelty claim. |
| [pandapower AC load flow](https://pandapower.readthedocs.io/en/latest/powerflow/ac.html) and [contingency analysis](https://pandapower.readthedocs.io/en/latest/contingency.html) | Balanced AC and outage studies are established library functions. | Keep the exact local solver version in the evidence. The example runs used 3.0.0. The online reference may describe a newer release. |
| [EPRI OpenDSS power flow](https://opendss.epri.com/PowerFlow.html) | OpenDSS supports distribution studies with multiple temporal modes and multiphase representations. | Use matched circuit assumptions for comparisons. Balanced voltage agreement on a radial example leaves unbalanced feeder and chronological dispatch fidelity open. |
| [Baran and Wu data in MATPOWER](https://matpower.org/docs/ref/matpower6.0b2/case33bw.html) | The published 33-bus reconfiguration problem has an identifiable data source. | Compare the imported in-service radial case with the original library case. The five generated feeders have separate synthetic provenance. |
| [Necula, Proof-Carrying Code](https://homes.cs.washington.edu/~mernst/teaching/6.893/readings/necula-popl97.pdf) | A producer can supply formal evidence for independent checking against a policy. | Keep the declared requirement, inputs, solver, measurement and decision together. Numerical replay is weaker than machine-checked mathematical proof. The Z3 checks cover only encoded discrete conditions. |
| [Grid-Orch preprint](https://arxiv.org/abs/2605.12728) | Natural-language orchestration of OpenDSS studies and multiple analysis tools has been demonstrated. | Study the reliability of changes bound to an exact version and approved by engineers. The current edit grammar is deterministic and limited. |
| [Adversarial optimization and sampling in security-constrained dispatch](https://arxiv.org/abs/2310.06956) | The authors discuss optimistic assessments when adversarial optimization misses critical states. | A finite sweep can identify a concrete violation. Passing all selected points leaves unsampled uncertainty unresolved. |

## Research question and experiment

Does pairing a failed operating point with a costed, independently solved change and an automatic rerun of the same grid reduce unresolved violations or stale decisions at a given engineering effort? The mechanism under study is the recorded link between a requirement, model version, sampled failure, proposed change, human decision and verification of the next version.

One [worked comparison](ENGINEERING_ADVERSARY.md) is available. It demonstrates a local improvement with residual source-voltage violations. It does not establish average success, scalability, a false-pass rate or superiority to other tools.

A controlled study should freeze each case's catalogue, constraints and evaluation grid before comparing manual choice, generation alone, optimized generation, nominal ProofCheck and reviewed challenge repair. Use a separate held-out grid, keep unsolved cases in the denominator and report missing inputs separately. Save raw model snapshots, rejected trials, costs, losses, runtimes, unresolved violations and independent checks. Compare selective invalidation against full recalculation on every edited version. Report comparable units and exactly which analyses ran.

The industrial dataset, measured baseline arms, prior-art search and a systematic review of planning MILPs, formal relay verification, LLM topology synthesis, robust co-optimization and dynamic studies remain open. No patent, priority or standards conformity claim is made.
