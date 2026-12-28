# Draft protocol 2.0 (not in force, nothing locked)

Protocol 1.2.1 stays the authoritative plan until this is accepted, coded and hashed. The labels of the test winters, 2025 and 2026, have not been read. On 28 December 2026 Jack chose the pass mark below and asked that nothing be locked yet, so everything here can still change.

**Why change.** Two reasons. The strict snow rule in protocol 1.x (NDSI at least 0.4) finds only 12% of the mornings on which Sentinel-2 shows snow (`docs/ROUND_3_DESIGN.md`). And under that rule a two-winter test would most likely have ended inconclusive.

**Proposal.**

1. Snow rule: Terra NDSI at least 0.1 on at least 5% of the ground within 3 km, on mornings when at least 70% of it was clear. Chosen as the main rule by Jack on 28 December 2026.
2. Forecast: NOAA GEFSv12, control and four members, for training and test.
3. Sites: the 97 in `data/practice/sites.csv`, chosen by elevation alone.
4. Training: 2000 to 2019 and 2021 to 2024. Test: 2025 and 2026 opened together, once, as one test.
5. Model: `maloti_3_aqua` in `src/maloti/round3.py`.
6. Pass mark (draft): beat both NOAA's own forecast (`raw_forecast`) and the satellites alone (`satellite_3_aqua`, which sees every satellite input the model sees). Each 95% interval of the Brier difference, from resampling whole weeks across the two winters, must lie above zero.
7. Always reported, never part of the verdict: the gain from terrain (`no_terrain_3_aqua`), the strict rule, Sentinel-2 as referee, unseen places, and each winter on its own.
8. If the result is inconclusive, winter 2027 is added under a rule written before 2025 and 2026 are opened.

**To settle before locking.** The chances run too low against Sentinel-2. Terra stopped new observations on 1 December 2026 and Aqua's 2026 record may be incomplete, so check that both cover the test winters without reading any snow value.

**Chance of a clear yes on two test winters** (400 replays; the last column draws from only four winters, which gives just six possible pairs, so read it as rough):

| Pass mark | From all 24 winters | From the last 4 |
|---|---|---|
| Beat NOAA's own forecast | 100% | 100% |
| **Beat NOAA's forecast and the satellites alone (draft choice)** | 84% | 100% |
| Beat both, and the same model without terrain | 79% | 100% |

With these odds the pass mark could be made stricter by adding the terrain comparison, which is the project's original question. That is Jack's choice and is not made here.
