# Weekly retrospectives

A short review at the end of each week: what worked, what did not, and one concrete change for the next week. Weeks without merged work are left out.

## Week of 2026-11-23
- **Done:** Split v2.0.0 into user stories with acceptance criteria (#9 to #18), and added the issue, pull request and retrospective templates (#7).
- **Went well:** The whole release was broken down before any code was written, so its scope and order were clear from the start.
- **To improve:** No v2.0.0 story was merged in the following three weeks.
- **Action for next week:** Start with the smallest story that the others build on.

## Week of 2026-12-14
- **Done:** Hosting accounts ready (#9), and Gold now records the source file behind its data (#10).
- **Went well:** The first v2.0.0 story that changes the data went from pull request to `master` in a day, with CI green on the first run.
- **To improve:** A dependency update opened on 5 December waited almost two weeks to be merged (#19).
- **Action for next week:** Make dependency updates less frequent and group them, so that they get reviewed.

## Week of 2026-12-21
- **Done:** Tested query layer over Gold (#11) and the first version of the REST API (#12). Dependency updates are now monthly and grouped (#23).
- **Went well:** Narrowing #11 to the queries needed first, and leaving the rest to the stories that use them, kept it small enough to finish.
- **To improve:** CI failed on #26 with a type error that did not appear locally, because DuckDB was not pinned and the versions could differ. The version is now fixed.
- **Action for next week:** Pin every package the code imports directly, and run the same checks as CI before opening a pull request.
