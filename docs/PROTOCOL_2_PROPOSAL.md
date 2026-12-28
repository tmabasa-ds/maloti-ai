# Draft protocol 2.0 (not in force, nothing locked)

Protocol 1.2.1 stays the authoritative plan until this is accepted, coded and hashed. The labels of the test winters, 2025 and 2026, have not been read. On 28 December 2026 Jack chose the pass mark below and asked that nothing be locked yet, so everything here can still change.

**Why change.** Protocol 1.x asks for three clear wins at once, including one that isolates terrain. A rule of that kind (beat NOAA's own forecast, the last satellite look, and the same model without terrain), replayed on random pairs of development winters, gives a clear yes 20% of the time, even though all three gains are clear across the 24 winters together. The likely outcome is "inconclusive" whatever the truth.

**Proposal.**

1. Forecast: NOAA GEFSv12, control and four members, for training and test.
2. Sites: the 97 in `data/practice/sites.csv`, chosen by elevation alone.
3. Training: 2000 to 2019 and 2021 to 2024. Test: 2025 and 2026 opened together, once, as one test.
4. Model: `maloti` in `src/maloti/practice.py`, unchanged from the development run.
5. Pass mark (draft): beat both NOAA's own forecast and the last satellite look. Each 95% interval of the Brier difference, from resampling whole weeks across the two winters, must lie above zero.
6. Always reported, never part of the verdict: the gain from terrain, every other comparison, unseen places, each winter on its own, and the NDSI 0.1 label.
7. If the result is inconclusive, winter 2027 is added under a rule written before 2025 and 2026 are opened.

**Chance of a clear yes on two test winters** (400 replays; the second column uses only 2021 to 2024, which look more like the test winters but are just four):

| Pass mark | From all 24 winters | From the last 4 |
|---|---|---|
| Beat NOAA's own forecast | 66% | 52% |
| **Beat NOAA's forecast and the last satellite look (draft choice)** | 41% | 34% |
| Beat both, and the same model without terrain | 20% | 18% |
