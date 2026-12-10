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
11. **Protocol 1.1.0 before the freeze (December 2026).** Four changes from the literature review, made while the protocol was still unfrozen so they cost no sealed season:
    - **Lead times 2 to 5 days as secondary endpoints.** Open-Meteo archives IFS HRES runs from March 2024, so every season can be scored at every lead. Keeping 1 day as the only primary endpoint stops five chances to win from being read as one.
    - **Stricter snow label (NDSI 0.4, sensitivity at 0.1).** NDSI above 0 includes cloud edges and other non-snow features; the one MODIS study of Lesotho (Wunderle et al. 2016) used 0.4.
    - **Persistence as a rival, not a pass mark.** A paying user will ask whether the forecast beats the last satellite picture. That is a product question, so it is reported beside the terrain verdict rather than folded into it. The image must be acquired before the run day; whether near-real-time images arrive in time is a person-verified attestation.
    - **VIIRS successor with a pre-registered handover rule.** NASA says MODIS's satellites start shutting down in late 2026 or early 2027. The crosswalk refuses to read sealed seasons.
12. **scikit-learn below 1.10.** 1.10 deprecates `LogisticRegression(C=...)`; CI treats that warning as an error. Moving to `alpha` changes no numbers but needs 1.10 or later, so it waits for a deliberate upgrade.
