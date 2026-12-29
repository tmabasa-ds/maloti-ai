# Draft protocol 2.0

**Accepted on 29 December 2026 and replaced by `docs/BLIND_TEST.md`, which is what counts. The text below is the draft as it stood.**

Protocol 1.2.1 stays the authoritative plan until this is accepted, coded and hashed. The labels of the test winters, 2025 and 2026, have not been read. On 28 December 2026 Jack chose the pass mark below and asked that nothing be locked yet, so everything here can still change.

**Why change.** Three reasons. The strict snow rule in protocol 1.x (NDSI at least 0.4) finds only 12% of the mornings on which Sentinel-2 shows snow (`docs/ROUND_3_DESIGN.md`). And the Terra snow map marks most heavy snow as cloud, so its label leaves out the largest snow mornings (`docs/ROUND_4_5_RESULTS.md`). Under the strict rule a two-winter test would most likely have ended inconclusive.

**Proposal.**

1. Snow rule: snow on at least 5% of the ground within 3 km, as read by the snow reader in `src/maloti/round4.py` from Terra and Aqua, on mornings it calls clear. The reader is fitted on Sentinel-2 from 2017 to 2024 and fixed before the test winters are opened. This replaces the Terra rule at NDSI 0.1 that Jack chose earlier on 28 December 2026.
2. Forecast: NOAA GEFSv12, control and four members, for training and test.
3. Sites: the 97 in `data/practice/sites.csv`, chosen by elevation alone.
4. Training: 2000 to 2019 and 2021 to 2024. Test: 2025 and 2026 opened together, once, as one test.
5. Model: `alike` in `src/maloti/round7.py`, which passed the fresh exam in `docs/ROUND_7_RESULTS.md`.
6. Pass mark (draft, made harder on 29 December 2026 after `docs/HOSTILE_REVIEW.md`): beat both of these rivals, on our own snow record **and** on Sentinel-2.
   - `noaa_terrain_wide`: NOAA's forecast at the site's real height, with height, slope, aspect and season, in the same trees as the model, and no satellite input. It replaces NOAA's forecast as it comes (`raw_forecast`), which any sensible height correction beats.
   - `satellite_wide`: the satellites alone, seeing every satellite input the model sees.

   Each 95% interval of the Brier difference, from resampling whole weeks across the two winters, must lie above zero. Sentinel-2 images of 2025 and 2026 teach nothing.
7. Always reported, never part of the verdict: NOAA's forecast as it comes, the gain from terrain (`no_terrain_wide`), the old Terra label, Landsat as a referee, unseen places, and each winter on its own.
8. If the result is inconclusive, winter 2027 is added under a rule written before 2025 and 2026 are opened.

**To settle before locking.** The chances still run a little low against Sentinel-2 on heavy snow. Terra stopped new observations on 1 December 2026 and Aqua's 2026 record may be incomplete, so check that both cover the test winters without reading any snow value.

**Chance of a clear yes on two test winters** (1,000 replays; the last two columns draw from only four winters, which gives six possible pairs, so read them as rough):

| Pass mark | Own record, all 24 winters | Sentinel-2, last 4 | Landsat, last 4 |
|---|---|---|---|
| Beat NOAA's forecast as it comes | 100% | 100% | 100% |
| Beat that and the satellites alone (the earlier draft) | 93% | 100% | 70% |
| **Beat NOAA plus terrain, and the satellites alone (this draft)** | 93% | 100% | 0% |
| Beat all of these, and the same model without terrain | 74% | 100% | 0% |

The replays come from winters the model was designed on, so the true chances are lower. Landsat sees too few snowy mornings to give a clear yes to this draft, which is why it is reported and does not decide. Adding the terrain comparison would be stricter still. That is Jack's choice and is not made here.
