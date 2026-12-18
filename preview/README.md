# Who should I call first?

[Download the 30-second film](compass.mp4?raw=true) · [Play on the local server](http://127.0.0.1:8000/demo) · [Back to Compass](../README.md)

The film animates real browser captures of a fictional search. It uses on-screen captions and instrumental music. All the information is available below.

## 0:00 · A heart doctor for Sam

Dana wants a visit soon. Compass checks 29 offices and recommends Willow Falls on either Juniper plan. It's a 23-minute drive with an estimated 11-day wait. She still needs to confirm coverage and openings.

<p align="center">
  <a href="search.png"><img src="search.png" width="41%" alt="Search by typing a request or selecting the heart doctor example."></a>
  <a href="office.png"><img src="office.png" width="41%" alt="Willow Falls Pediatrics, ages 4 to 18, both plans listed."></a>
</p>

## 0:08 · The first backup changes

Meadow Landing comes next with the PPO, Cedar Landing with the HMO. Dana picks the PPO. Compared with Willow Falls, Meadow Landing adds seven minutes to the drive and has an estimated wait of five days instead of eleven. [Open the full three-office list](backups.png).

## 0:17 · Save tonight and call tomorrow

Dana saves Willow Falls and reopens it after a reload. The office reported accepting the PPO on December 9. The insurer reported it on October 30. Those dates are distinct from the intake reports. She can copy questions about new patients, coverage and the next opening. Compass contacts nobody.

<p align="center">
  <a href="plans.png"><img src="plans.png" width="31%" alt="Plan choices and both possible backups. Dana can also skip."></a>
  <a href="evidence.png"><img src="evidence.png" width="31%" alt="Dated evidence for the PPO and new patients, separated by source."></a>
  <a href="saved.png"><img src="saved.png" width="31%" alt="The saved Willow Falls office and copyable questions in dark mode."></a>
</p>

## 0:25 · Would asking sooner help?

In the [100,000-search reference simulation](../lab/README.md), asking only when the first choice changed took 44,858 plan questions, compared with 59,889 for asking whenever the plan was missing. Both rules found an eligible first lead in 69,586 searches.

The [interactive study](http://127.0.0.1:8000/eval) below shows a separate, smaller run. Set the scenario to Reference, searches to 1,000 and the seed to `234459761` to repeat it.

[![Study comparing ranking methods and insurance questions on a paired set of 1,000 fictional searches.](study.png)](study.png)

## Recapture the screens

After [installing Playwright and Chromium](../tests/README.md#run-the-checks), run `python tests/tour.py` from the repository root. This starts the app with a temporary database, follows the steps above and writes the seven PNG captures to `captures/`. Typography can vary with installed fonts.
