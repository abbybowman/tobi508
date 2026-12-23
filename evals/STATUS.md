# Status counts behind the README table

Written by `evals/status_table.py`; do not edit. Agent-assisted results, not certified Trusted Tester results. "Agrees" is about our evaluation pages only.

A cell is one page and one test where a Trusted Tester's blind key gives an answer. Columns: agree; PASS or DOES NOT APPLY where the key fails; FAIL or DOES NOT APPLY where the key passes; other mismatch (the key says DOES NOT APPLY or NOT TESTED and the tool gives another outcome); left for a person (NEEDS REVIEW). The status rule, first match: red "passed a page a tester failed" (any PASS or DNA where the key fails); red "wrong more often than right" (wrong cells outnumber agreeing ones, over decided cells); yellow "often fails pages a tester passes" (wrong on more than 1 in 5 decided cells); yellow "mostly left for a person" (fewer than half the cells decided); green "agrees with a tester".

## Runs

- Round 1, www.nasa.gov: rerun on development pages, gate 2026-11-30-142 (#142), Chrome 159, every open question answered by Sonnet agents.
- Round 2, svs.gsfc.nasa.gov: rerun on development pages, gate 2026-11-30-142 (#142), Chrome 159, every open question answered by Sonnet agents; 2.C and 2.D from gate 2026-12-23-171 (#171), rules only.
- Round 3, science.data.nasa.gov: rerun on development pages, gate 2026-11-30-142 (#142), Chrome 159, every open question answered by Sonnet agents (the blind round 3, locked 2026-11-16, stays the record in evals/judging/round3/score.md).

## Counts

| Test | Site | Cells | Agree | PASS or DNA, key fails | FAIL or DNA, key passes | Other mismatch | Left for a person |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2.A | R1 www.nasa.gov | 0 | 0 | 0 | 0 | 0 | 0 |
| 2.A | R2 svs.gsfc.nasa.gov | 10 | 7 | 0 | 0 | 0 | 3 |
| 2.A | R3 science.data.nasa.gov | 10 | 10 | 0 | 0 | 0 | 0 |
| **2.A** | **all: ✅ agrees with a tester** | 20 | 17 | 0 | 0 | 0 | 3 |
| 2.B | R1 www.nasa.gov | 0 | 0 | 0 | 0 | 0 | 0 |
| 2.B | R2 svs.gsfc.nasa.gov | 10 | 5 | 0 | 0 | 0 | 5 |
| 2.B | R3 science.data.nasa.gov | 10 | 10 | 0 | 0 | 0 | 0 |
| **2.B** | **all: ✅ agrees with a tester** | 20 | 15 | 0 | 0 | 0 | 5 |
| 2.C | R1 www.nasa.gov | 0 | 0 | 0 | 0 | 0 | 0 |
| 2.C | R2 svs.gsfc.nasa.gov | 10 | 4 | 0 | 0 | 0 | 6 |
| 2.C | R3 science.data.nasa.gov | 10 | 7 | 0 | 0 | 0 | 3 |
| **2.C** | **all: ✅ agrees with a tester** | 20 | 11 | 0 | 0 | 0 | 9 |
| 2.D | R1 www.nasa.gov | 0 | 0 | 0 | 0 | 0 | 0 |
| 2.D | R2 svs.gsfc.nasa.gov | 10 | 4 | 0 | 0 | 0 | 6 |
| 2.D | R3 science.data.nasa.gov | 10 | 7 | 0 | 0 | 0 | 3 |
| **2.D** | **all: ✅ agrees with a tester** | 20 | 11 | 0 | 0 | 0 | 9 |
| 3.A | R1 www.nasa.gov | 0 | 0 | 0 | 0 | 0 | 0 |
| 3.A | R2 svs.gsfc.nasa.gov | 10 | 7 | 0 | 0 | 1 | 2 |
| 3.A | R3 science.data.nasa.gov | 10 | 10 | 0 | 0 | 0 | 0 |
| **3.A** | **all: ✅ agrees with a tester** | 20 | 17 | 0 | 0 | 1 | 2 |
| 4.A | R1 www.nasa.gov | 9 | 3 | 0 | 0 | 0 | 6 |
| 4.A | R2 svs.gsfc.nasa.gov | 10 | 4 | 0 | 1 | 0 | 5 |
| 4.A | R3 science.data.nasa.gov | 10 | 8 | 0 | 0 | 0 | 2 |
| **4.A** | **all: ✅ agrees with a tester** | 29 | 15 | 0 | 1 | 0 | 13 |
| 4.B | R1 www.nasa.gov | 9 | 9 | 0 | 0 | 0 | 0 |
| 4.B | R2 svs.gsfc.nasa.gov | 10 | 9 | 0 | 0 | 0 | 1 |
| 4.B | R3 science.data.nasa.gov | 10 | 10 | 0 | 0 | 0 | 0 |
| **4.B** | **all: ✅ agrees with a tester** | 29 | 28 | 0 | 0 | 0 | 1 |
| 4.C | R1 www.nasa.gov | 9 | 8 | 0 | 0 | 0 | 1 |
| 4.C | R2 svs.gsfc.nasa.gov | 10 | 10 | 0 | 0 | 0 | 0 |
| 4.C | R3 science.data.nasa.gov | 10 | 8 | 0 | 0 | 0 | 2 |
| **4.C** | **all: ✅ agrees with a tester** | 29 | 26 | 0 | 0 | 0 | 3 |
| 4.D | R1 www.nasa.gov | 9 | 5 | 0 | 1 | 0 | 3 |
| 4.D | R2 svs.gsfc.nasa.gov | 10 | 1 | 0 | 1 | 0 | 8 |
| 4.D | R3 science.data.nasa.gov | 10 | 4 | 0 | 0 | 0 | 6 |
| **4.D** | **all: ⚠️ mostly left for a person** | 29 | 10 | 0 | 2 | 0 | 17 |
| 4.E | R1 www.nasa.gov | 9 | 7 | 0 | 0 | 0 | 2 |
| 4.E | R2 svs.gsfc.nasa.gov | 10 | 9 | 0 | 0 | 0 | 1 |
| 4.E | R3 science.data.nasa.gov | 10 | 8 | 0 | 0 | 0 | 2 |
| **4.E** | **all: ✅ agrees with a tester** | 29 | 24 | 0 | 0 | 0 | 5 |
| 4.F | R1 www.nasa.gov | 9 | 6 | 0 | 0 | 0 | 3 |
| 4.F | R2 svs.gsfc.nasa.gov | 10 | 8 | 0 | 0 | 0 | 2 |
| 4.F | R3 science.data.nasa.gov | 10 | 8 | 0 | 1 | 0 | 1 |
| **4.F** | **all: ✅ agrees with a tester** | 29 | 22 | 0 | 1 | 0 | 6 |
| 5.A | R1 www.nasa.gov | 9 | 9 | 0 | 0 | 0 | 0 |
| 5.A | R2 svs.gsfc.nasa.gov | 10 | 7 | 0 | 0 | 0 | 3 |
| 5.A | R3 science.data.nasa.gov | 10 | 9 | 0 | 1 | 0 | 0 |
| **5.A** | **all: ✅ agrees with a tester** | 29 | 25 | 0 | 1 | 0 | 3 |
| 5.B | R1 www.nasa.gov | 9 | 0 | 0 | 1 | 0 | 8 |
| 5.B | R2 svs.gsfc.nasa.gov | 10 | 6 | 0 | 0 | 0 | 4 |
| 5.B | R3 science.data.nasa.gov | 10 | 5 | 0 | 1 | 0 | 4 |
| **5.B** | **all: ⚠️ mostly left for a person** | 29 | 11 | 0 | 2 | 0 | 16 |
| 5.C | R1 www.nasa.gov | 9 | 1 | 0 | 1 | 0 | 7 |
| 5.C | R2 svs.gsfc.nasa.gov | 10 | 10 | 0 | 0 | 0 | 0 |
| 5.C | R3 science.data.nasa.gov | 10 | 10 | 0 | 0 | 0 | 0 |
| **5.C** | **all: ✅ agrees with a tester** | 29 | 21 | 0 | 1 | 0 | 7 |
| 5.D | R1 www.nasa.gov | 9 | 1 | 0 | 1 | 0 | 7 |
| 5.D | R2 svs.gsfc.nasa.gov | 10 | 5 | 0 | 0 | 0 | 5 |
| 5.D | R3 science.data.nasa.gov | 10 | 5 | 0 | 1 | 0 | 4 |
| **5.D** | **all: ⚠️ mostly left for a person** | 29 | 11 | 0 | 2 | 0 | 16 |
| 5.F | R1 www.nasa.gov | 9 | 0 | 0 | 0 | 0 | 9 |
| 5.F | R2 svs.gsfc.nasa.gov | 10 | 3 | 0 | 0 | 0 | 7 |
| 5.F | R3 science.data.nasa.gov | 10 | 7 | 0 | 0 | 0 | 3 |
| **5.F** | **all: ⚠️ mostly left for a person** | 29 | 10 | 0 | 0 | 0 | 19 |
| 5.G | R1 www.nasa.gov | 9 | 0 | 0 | 0 | 0 | 9 |
| 5.G | R2 svs.gsfc.nasa.gov | 10 | 3 | 0 | 0 | 0 | 7 |
| 5.G | R3 science.data.nasa.gov | 10 | 7 | 0 | 0 | 0 | 3 |
| **5.G** | **all: ⚠️ mostly left for a person** | 29 | 10 | 0 | 0 | 0 | 19 |
| 5.H | R1 www.nasa.gov | 9 | 6 | 0 | 0 | 0 | 3 |
| 5.H | R2 svs.gsfc.nasa.gov | 10 | 9 | 0 | 0 | 0 | 1 |
| 5.H | R3 science.data.nasa.gov | 10 | 9 | 0 | 0 | 0 | 1 |
| **5.H** | **all: ✅ agrees with a tester** | 29 | 24 | 0 | 0 | 0 | 5 |
| 9.A | R1 www.nasa.gov | 9 | 8 | 0 | 0 | 0 | 1 |
| 9.A | R2 svs.gsfc.nasa.gov | 10 | 10 | 0 | 0 | 0 | 0 |
| 9.A | R3 science.data.nasa.gov | 10 | 6 | 0 | 0 | 0 | 4 |
| **9.A** | **all: ✅ agrees with a tester** | 29 | 24 | 0 | 0 | 0 | 5 |
| 9.B | R1 www.nasa.gov | 9 | 9 | 0 | 0 | 0 | 0 |
| 9.B | R2 svs.gsfc.nasa.gov | 10 | 9 | 0 | 0 | 0 | 1 |
| 9.B | R3 science.data.nasa.gov | 10 | 10 | 0 | 0 | 0 | 0 |
| **9.B** | **all: ✅ agrees with a tester** | 29 | 28 | 0 | 0 | 0 | 1 |
| 9.C | R1 www.nasa.gov | 9 | 9 | 0 | 0 | 0 | 0 |
| 9.C | R2 svs.gsfc.nasa.gov | 10 | 6 | 0 | 0 | 0 | 4 |
| 9.C | R3 science.data.nasa.gov | 10 | 6 | 0 | 0 | 0 | 4 |
| **9.C** | **all: ✅ agrees with a tester** | 29 | 21 | 0 | 0 | 0 | 8 |
| 19.A | R1 www.nasa.gov | 9 | 5 | 0 | 0 | 0 | 4 |
| 19.A | R2 svs.gsfc.nasa.gov | 10 | 10 | 0 | 0 | 0 | 0 |
| 19.A | R3 science.data.nasa.gov | 10 | 7 | 0 | 0 | 0 | 3 |
| **19.A** | **all: ✅ agrees with a tester** | 29 | 22 | 0 | 0 | 0 | 7 |
