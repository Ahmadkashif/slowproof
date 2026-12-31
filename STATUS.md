# Status: done

- Tests: `21 passed in 0.47s` (`uv run pytest`, from a clean copy)
- Demo: `uv run slowproof demo`, offline, under a second

| Criterion | Evidence |
|---|---|
| 1. Finds steps and their start | `test_finds_one_step_at_the_right_run`, `test_steady_noise_and_one_wild_run_raise_nothing`, `test_late_alert_is_moved_back_to_the_true_start` |
| 2. Chance, verdict, reasons | `test_each_clue_pushes_the_right_way`, `test_chance_is_the_same_when_the_unit_changes`, `test_verdict_edges` |
| 3. The command | `test_direction_flags`, `test_record_changes_the_answer`, `test_bad_files_get_a_plain_message` |
| 4. Measured on later alerts | slower: 81.7% against 80.8% for the best simple rule (lead 0.9, interval -3.2 to 4.8); faster: 78.3% against 71.0% (lead 7.3, 2.3 to 12.7); `study/test.json` |
| 5. Demo page | `test_demo_page_stands_alone`, `test_page_escapes_names`, viewed at 1200 and 390 pixels |

The later alerts were scored once, after the clues, weights and verdict edges were fixed. `study/families.json` is a look back made afterwards. Nothing in the method changed because of it.

## Known gaps
- For slowdowns it does not clearly beat the family's record alone.
- With no record it is weak: 58.1% on slowdowns.
- "Likely noise" was wrong 39% of the time on the older alerts and 7.6% on the later ones.
- Measured on Mozilla's data only. Finding steps in a CSV was tested on made-up timings only.
