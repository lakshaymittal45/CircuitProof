# Industrial distribution review

[Open the two-page review PDF](Industrial-review.pdf)

These exports use the synthetic 50 Hz industrial network in `backend/app/tests/test_engineering_core.py`. They show an 11 kV utility feeding a 2.5 MVA transformer, a 415 V main switchboard and a process feeder.

| [Single-line drawing](Single-line-diagram.svg) | [Equipment blocks](Block-diagram.svg) |
| --- | --- |
| ![Single-line](Single-line-diagram.svg) | ![Blocks](Block-diagram.svg) |

The [equipment schedule](TEST_IND_1-equipment.csv) lists ratings, terminals and relay settings. Each breaker is drawn at its modeled terminal. In this sample the LV incomer is on the secondary of TX_1. Dashed connections in other networks indicate an adjacent open or inactive device. A solid line alone does not establish energization.

## Check the displayed values

- The load contributes 1,500 kW and 800 kvar. The apparent demand is √(1,500² + 800²) = 1,700 kVA. The power factor is 1,500 / 1,700 = 0.882 lagging.
- At 0.415 kV line to line, nominal three-phase current is 1,700 / (√3 × 0.415) = 2,365 A. The transformer secondary rating is 2,500 / (√3 × 0.415) = 3,478 A.
- Six identical feeder runs at 500 A per run give a modeled aggregate rating of 3,000 A. The displayed series impedance uses each per-kilometre impedance multiplied by route length and divided by run count. Values are rounded for display.

The summary adds demand-adjusted active and signed reactive loads before computing apparent demand. It excludes generation, shunts and losses. Use the solved load flow for operating voltages, currents and grid import. Ratings alone do not verify protection coordination or fault duty.

## 3D review

![Illustrative equipment and connectivity](Network-3D.png)

The arrangement follows automatic graph routing. Equipment dimensions, cable paths and clearances are illustrative. The drawings are for review and require independent engineering verification before construction.
