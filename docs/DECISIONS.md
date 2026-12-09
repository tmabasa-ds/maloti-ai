# Decisions

1. **Rebuilt as a package, not a script.** v0.1 was one file. Gates that matter (lock, ledger, protocol hash) need clear seams and tests.
2. **Protocol as hashed JSON.** The plan the code runs is the plan that was frozen.
3. **Stages instead of train/validation/test.** Primary: train 2024, test 2025. Model upgrade: train 2024 and 2025, test 2026. This answers the model-cycle problem (49R1 versus 50R1) openly: the 2026 season mostly comes from a different IFS cycle, so it is reported as an upgrade check, and results are split by cycle.
4. **Verdict uses unseen sites.** Terrain beating weather at known sites can be site identity. The third check holds out each site and its neighbours within 40 km.
5. **Site-intercept model is context, not a pass mark.** It has one free parameter per site, so it is more flexible than four terrain columns. Beating it is not a fair bar for terrain physics; the unseen-site check is.
6. **Attestations by a person.** The code cannot verify the provider contract offline. It refuses to freeze until each item is recorded.
7. **No server, no public product yet.** The deliverable is a static research record. A dashboard before real results would be decoration.
8. **Dropped matplotlib.** The report draws inline SVG. Fewer dependencies, readable in light and dark.
9. **numpy below 2.5.** With pandas 2.3 it emits thousands of deprecation warnings. CI treats warnings as errors.
10. **Maloti Health stays out of this repository.**
