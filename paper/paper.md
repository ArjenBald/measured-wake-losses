# Measured wake losses between neighbouring offshore wind farms: Hornsea 1 after Hornsea 2, and Moray East after Moray West

Aleksei Subachev

Working paper, November 2026. Code and results: this repository. Text licensed CC BY 4.0.

## Abstract

When a new offshore wind farm is built upwind of an operating one, the operating farm loses energy to the new
farm's wake. Engineering models predict this loss, and planning disputes in Great Britain now turn on it, but
measured values for specific farm pairs are rare. This paper estimates the loss from public data only: metered
half-hourly output from Elexon, system-operator instructions and declared availability, ERA5 and CERRA
reanalysis winds, and Contracts for Difference settlement data. For each farm, an empirical power curve by
wind direction and speed, fitted before the neighbour existed, gives the expected output in every hour. The
loss is the change, after the neighbour arrived, in actual relative to expected output in the hours when the
neighbour lies upwind, compared with the other hours and net of the same change at five control farms.

After Hornsea 2 was commissioned, Hornsea 1's output in the hours with Hornsea 2 upwind fell by 11.1
percentage points of expected output (95 % CI −17.4 to −5.1) at 5–11 m/s. The loss has the signature of a
wake. It sits in the directions where the layout places Hornsea 2 and peaks at 7–9 m/s. It falls mainly on
the western sub-array: −17.0 pp, against −5.9 and −4.1 pp for the centre and east. And it shrinks by 17–19 pp
in matched hours when Hornsea 2 is held down for grid reasons. With CERRA winds on identical hours the
estimate is −14.8 pp, against −13.4 pp with ERA5; this test and its decision rule were fixed in writing
before the data were seen. The loss amounts to about 63 GWh a year (CI 29–99), 1.3 % of Hornsea 1's expected
output in 2023–2025. That is worth £5.4 m a year at market prices, or about £12 m a year to the owner at the
CfD strike price. On matched terms the measured loss equals the Bastankhah wake model (64 GWh) and is half of
TurbOPark (137 GWh). Moray East shows a larger loss after Moray West (−19.5 pp), and the deficit grows with how
much of Moray West is running. That case is exploratory: half of its hours are excluded, and its gap was
already falling before Moray West was built.

## 1. Introduction

Wakes between neighbouring wind farms are well established. In 7 122 satellite radar images of more than
60 offshore farms, near-surface wakes persist beyond 100 km under very stable conditions (Li et al. 2026), and wake models built for clusters of farms predict losses of
several per cent for farms a few kilometres apart (Nygaard et al. 2020, 2022). What is less established is
how much energy a specific operating farm actually loses to a specific new neighbour, measured from its
output and separated from weather, grid curtailment and market behaviour.

The question has practical weight in Great Britain. The National Policy Statement for renewable energy
infrastructure (EN-3, updated January 2026) expects developers to assess effects on neighbouring farms and
leaves compensation to commercial negotiation. Such negotiation needs a defensible ex-post number. The
farms studied here have been part of that debate since 2015. In the Hornsea 2 examination, the Hornsea 1
companies estimated that Hornsea 2 might raise Hornsea 1's wake losses by about 40 % and asked for a buffer
zone. They later withdrew the representation as a commercial matter. The as-built turbines of the two farms
are 1.16–1.28 km apart at the boundary (Morgan Generation Assets, Annex 4.1, 2025).

Modelling studies map wake losses from reanalysis winds and wake models: globally for a standard farm
(Warder & Piggott 2025), and in the North Sea including losses between farms. There, a machine-learning
surrogate of WRF puts the mean inter-farm loss of the current fleet at 0.98 %, rising to 2.44 % with the
build-out planned over the next decade (Warder et al. 2026). Under a build-out scenario to 2050, already
installed turbines produce about 6 % less power because of new neighbours (Warder & Piggott 2026). These are
model-based projections. On the measurement side, Nøst (2025) analyses half-hourly output of 31 North Sea farms, largely the
same Elexon data, to relate power density to farm area, but not the effect of neighbours. Van Steenberghe &
Ovaere (2026) use BM-unit data to show that GB offshore wind units cut output by 70–83 % in negative-price
hours, and by 79–93 % under CfDs when the six-hour rule suspends payment: market self-curtailment, the main
confounder to rule out here. Housley (2026) infers availability and grid curtailment
from the same Elexon datasets used here.

This paper contributes an observational, ex-post estimate for two farm pairs from multi-year metered output.
Hours under system-operator instructions, with reduced declared availability or with negative prices are
excluded, and the wake signature is checked by direction, wind speed, the neighbour's operating state and
position within the farm. Section 2 describes the data and Section 3 the method. Section 4 reports the
Hornsea case, Section 5 its value in energy and money, and Section 6 the Moray case. Section 7 discusses the
results against wake models, and Section 8 lists the limitations.

## 2. Data

All sources are public and free (Table 1).

**Table 1. Data sources.**

| Source | Content | Coverage used |
|---|---|---|
| Elexon BMRS B1610 | metered output per BM unit, 30 min | 2019-02 to 2026-10 |
| Elexon BOALF | system-operator bid-offer acceptances (instructions) | 2019-01 to 2026-10 |
| Elexon PN | physical notifications (the farm's own planned output) | 2019-01 to 2026-10 |
| Elexon MELS | declared maximum export limit (available capacity) | 2019-01 to 2026-10 |
| Elexon MID (APX) | market index price per settlement period | 2019-01 to 2026-10 |
| ERA5 (Hersbach et al. 2020) | hourly wind at 10 and 100 m, air and sea temperature, boundary-layer height; one 0.25° point per farm | 2019-01 to 2026-10 |
| CERRA (Ridal et al. 2024) | 100 m wind speed and direction, 5.5 km grid, analyses every 3 h; nearest grid point to each farm | 2020-01 to 2026-08 |
| LCCC Actual CfD Generation | daily CfD generation, strike price and payments per contract | 2022 to 2026-10 |
| Morgan Generation Assets, Annex 4.1, Fig. 1.1 | as-built turbine positions (digitised) | — |

Metered output matches the copy of B1610 published by Nøst (2025) on Dryad to every half-hour and to
0.1 GWh for all nine farms checked; Hornsea 1 produced 23 217.4 GWh over that period in both
(`results/data_dryad_check.csv`).

The farms are Hornsea 1 and 2 and Moray East and West (the two cases), and five control farms with no new
neighbour since 2019: Walney 1+2, Walney Extension and West of Duddon Sands in the Irish Sea, and Westermost
Rough and Humber Gateway off the Yorkshire coast.

CERRA (Copernicus European Regional ReAnalysis; HARMONIE-ALADIN at 5.5 km with its own data assimilation,
driven by ERA5 at its lateral boundaries) is used as a second, partly independent wind input. It is a model
too: agreement between ERA5 and CERRA is agreement between two reanalyses, not a check against observations.
No public mast or lidar record exists at these farms.

Turbine positions were digitised from Figure 1.1 of the Morgan Generation Assets Annex 4.1 (January 2025,
as-built positions). The digitisation recovered 171 of 174 Hornsea 1 turbines (56, 57 and 58 in the west,
centre and east sub-arrays the figure names) and 161 of 165 Hornsea 2 turbines. It reproduces the distances
stated in the document: the median spacing is 1.26–1.28 km, and the closest Hornsea 1 – Hornsea 2 pair is
1 146 m apart, against 1 157 m stated (Figure 1).

![Figure 1](figures/fig1_layout.png)

*Figure 1. Left: digitised as-built layout of Hornsea 1 (by sub-array) and Hornsea 2. Right: geometric
exposure of Hornsea 1 to Hornsea 2 by wind direction (Section 3.5), normalised to the farm maximum. Hornsea 2
borders Hornsea 1 to the west, north-west and along the whole northern edge.*

## 3. Method

The key idea: if a neighbour causes a loss, the loss must appear only when the wind blows from the neighbour,
and only after the neighbour was built.

### 3.1 Hourly panel and clean hours

Metered output per farm is aggregated to hours centred on the ERA5 time stamps. The correlation of capacity
factor with ERA5 wind speed peaks at lag zero, which confirms the alignment. An hour is excluded, not
reconstructed, when it has:

- a system-operator instruction (BOALF);
- an export circuit down (one BM unit at zero while its siblings run);
- the whole farm at zero at 6 m/s or more;
- a negative market price;
- declared availability (MEL) below half of the farm's usual maximum.

The loss is therefore measured in unconstrained hours. For Hornsea 1, 92.8 % of hours remain, and the clean
sample keeps the wind climate: no 30° sector or speed band changes its share by more than 1.5 percentage
points. The control farms keep 77–97 % of their hours. Moray East keeps only 48.7 %, mostly because of
instructions (`results/filters.csv`).

### 3.2 Expected output

Expected output comes from an empirical power curve per 30° sector and 0.5 m/s bin. The curve is fitted on
the farm's pre-event hours, on output normalised by declared availability. Each hour's expectation is that
curve value scaled by the hour's availability (MEL divided by the farm's 95th-percentile MEL). Cells with
fewer than five hours fall back to the all-sector curve. ERA5 and CERRA contain no wind farms, so the
expectation carries no neighbour wake. The sector dimension keeps each farm's own internal wakes and siting
effects inside the expectation.

Fitted on one pre-event year and tested on the other, the model's mean bias is below 0.016 in hourly capacity
factor for every farm, and its mean absolute error is 0.09–0.12 (`results/curve_validation.csv`). Hornsea 1's
pre-event curve has 156 cells at 5–11 m/s, with a median of 47 hours each.

### 3.3 Sector gap, difference-in-differences and triple difference

For farm $f$ and a set of weeks $W$, the sector gap is

$$G_f(W) = \frac{\sum_{\text{up}} P}{\sum_{\text{up}} \hat P} - \frac{\sum_{\text{other}} P}{\sum_{\text{other}} \hat P},$$

where $P$ is metered and $\hat P$ expected output, summed over clean hours at 5–11 m/s in the exposure
sectors ("up") or in all other sectors. The effect at Hornsea 1 net of the controls $C$ is

$$\Delta = \left[G_{H1}(\text{post}) - G_{H1}(\text{pre})\right] - \left[G_{C}(\text{post}) - G_{C}(\text{pre})\right].$$

The first bracket alone is a difference-in-differences on Hornsea 1. Subtracting the second, computed on the
pooled controls with the same exposure sectors, removes changes common to the region.

The exposure sectors of the main specification are 240–300° (30° sectors centred on 240, 270 and 300). They
were chosen from the bearing of Hornsea 2's centre seen from Hornsea 1's centre (296°). Because the two farms
share a long boundary, this choice is checked against sectors derived from the layout and against a
continuous exposure index (Section 4.3).

Windows for Hornsea 1 are:

- pre: January 2020 to November 2021;
- commissioning, excluded: December 2021 to July 2022;
- post: August 2022 to December 2025.

The 5–11 m/s band is where a wake costs energy and the data resolve it. Below 5 m/s output is small, and above
rated speed (about 12–13 m/s) a wake no longer reduces output.

### 3.4 Uncertainty

Confidence intervals come from a moving-block bootstrap over calendar weeks: blocks of two weeks, resampling
the same blocks for Hornsea 1 and the controls so that common weather stays together. Block lengths of 1 to 13
weeks are compared. Random seeds are fixed, so every number in this paper is reproduced exactly by the code;
intervals from separate bootstrap runs of the same point estimate differ in the last digit.

This interval is statistical only. Structural uncertainty is reported separately as the spread across
specifications:

- choice of controls;
- availability treatment;
- exposure sectors;
- reanalysis;
- sampling of hours.

### 3.5 Layout geometry and wake models

A geometric exposure index measures how much each Hornsea 1 turbine is shaded by Hornsea 2 for a given wind
direction. Each Hornsea 2 turbine counts with weight $\exp(-d/L)$ for distance $d$, with $L$ = 10 km, times a
Gaussian in the angle between the wind direction and the bearing to that turbine ($\sigma$ = 6°). The index is
geometric, not a wake model. It is used in three ways:

- to choose alternative exposure sectors;
- as a continuous treatment that needs no sector borders;
- on Hornsea 1's own internal wake before Hornsea 2 existed, to calibrate the reanalysis wind direction.

As a physical benchmark, the digitised layout is run in PyWake 2.6 (Pedersen et al. 2023) with and without
Hornsea 2. The turbines use generic power and thrust curves: Siemens SWT-7.0-154 with a 113 m hub for
Hornsea 1, and Siemens Gamesa SG 8.0-167 DD with a 115 m hub for Hornsea 2. Turbulence intensity is 6 %, and
the wind climate is the 2023–2025 ERA5 climate at Hornsea 1. Two wake models bracket the range:

- Bastankhah & Porté-Agel (2014), with PyWake's default wake expansion and with expansion tied to turbulence
  intensity (Niayifar & Porté-Agel 2016);
- TurbOPark (Nygaard et al. 2020, 2022), designed for long offshore cluster wakes.

### 3.6 From relative loss to energy and money

Hour by hour from 2023 to 2025, the expected energy in every non-instructed hour with the neighbour upwind and
wind at 5–11 m/s is multiplied by the estimated relative loss. For Hornsea 1 these are 1 346 hours a year,
out of 2 924 upwind hours. This assumes that the loss measured in clean hours also applies in capped and
outage hours.

Each lost MWh is valued in three ways:

- **Market value:** the hourly market index price (MID, APX day-ahead).
- **Owner revenue:** the CfD strike price for the day, from LCCC daily actuals, where the difference payment
  applies.
- **CfD top-up:** strike minus market price. This is the payment levy-payers no longer make, so owner revenue
  equals market value plus top-up.

The MID stands in for the hourly CfD reference price; both are GB day-ahead hourly prices.

Moray East's AR2 contract suspends the difference payment in hours that belong to a run of six or more
negative-price hours; this rule is applied. Hornsea 1's 2014 Investment Contracts predate the first auction
round and are taken to have no such rule. That is an assumption, and its size is reported.

## 4. Results: Hornsea 1 after Hornsea 2

### 4.1 Main estimate

Table 2 gives the main estimate and its variants.

**Table 2. Hornsea 1, change of the sector gap (240–300° vs other), 5–11 m/s, pp.**

| Specification | Estimate (95 % CI) |
|---|---|
| Triple difference, five controls (main) | **−11.1 (−17.4 to −5.1)** |
| Hornsea 1 alone (difference-in-differences) | −10.3 (−15.0 to −5.7) |
| Irish Sea controls only | −13.2 (−19.2 to −6.9) |
| North Sea controls only | −10.1 (−15.7 to −4.6) |
| Placebo date: 2021 vs 2020, five controls | +4.3 (−5.1 to 13.0) |
| Placebo date: 2021 vs 2020, Hornsea 1 alone | +10.2 (4.3 to 16.6) |
| Year 2023 / 2024 / 2025, five controls | −12.6 / −12.6 / −9.1 |
| Synthetic control (weights: Humber Gateway 0.89, West of Duddon Sands 0.11) | −10.4 |

Source: `results/main_estimate.csv`, `results/synthetic_control.csv`.

After Hornsea 2 reached full output, Hornsea 1's gap was between −9.2 and −11.3 pp in every full year from
2023. The control farms stayed between −3.4 and +7.0 pp with no common shift (Figure 2,
`results/gap_by_year.csv`).

![Figure 2](figures/fig2_monthly_gap.png)

*Figure 2. Monthly sector gap (actual/expected in 240–300° minus other sectors, 5–11 m/s) at Hornsea 1 and
at the pooled control farms.*

The placebo date fails for Hornsea 1 alone: its gap rose by about 10 pp from 2020 to 2021. The same jump
appears at the Irish Sea control farms but not at the two Yorkshire farms, so the triple difference removes
most of it. Section 4.6 traces the jump at Hornsea 1 to ERA5's wind speed.

Synthetic control weights the five controls to track Hornsea 1's monthly gap before the event. It gives
−10.4 pp, the same as the triple difference. With each control treated in turn as a placebo, the effects are
+0.6, −0.5, +0.7, −3.6 and +1.3 pp, so Hornsea 1's is the largest of six. That is the best rank a five-donor
design allows, and with so few donors the method confirms the size of the effect more than it adds
independent inference.

### 4.2 Timing

Each half-year is compared with the whole pre-event window (Figure 3, `results/event_study_halfyear.csv`).
With five controls, the four pre-event coefficients are −0.4, −2.5, +9.1 and −2.6 pp. All four intervals
include zero, though 2021-H1 only just (−0.6 to 17.2). All nine post-event coefficients are negative, and four
exclude zero; the largest is in 2024-H1 (−23.2 pp).

The pre-event coefficients are measured against their own average, so they are consistent with parallel
trends but do not prove them; their spread shows how much the gap moves without a neighbour.

![Figure 3](figures/fig3_event_study.png)

*Figure 3. Half-year event study: each half-year against the pre-event window, with 95 % intervals.
Hornsea 2's commissioning (December 2021 – July 2022) is excluded.*

### 4.3 Direction

Without choosing a sector, the post-minus-pre change of Hornsea 1 relative to the controls, in 10° bins, is
deepest at 290–300° (−12.7 and −15.4 pp; Figure 4, `results/directional_change.csv`). The geometric exposure
of the farm also peaks near 295°.

![Figure 4](figures/fig4_directional.png)

*Figure 4. Post-minus-pre change of Hornsea 1's actual/expected relative to the controls, by 10° direction
bin (shown relative to its median, since the estimator uses differences between sectors), against the
with/without-Hornsea-2 ratio of the two wake models at 5–11 m/s.*

Re-estimating with exposure sectors taken from the layout instead of the farm-centre bearing gives Table 3
(`results/sector_variants.csv`).

**Table 3. Triple difference with other exposure sectors, pp.**

| Exposure sectors | Basis | Estimate (95 % CI) | Placebo 2021 vs 2020 |
|---|---|---|---|
| 240–300° | farm-centre bearing (main) | −11.1 (−17.7 to −5.3) | +4.3 (−4.4 to 12.3) |
| 270–330° | layout: west and north-west blocks | −11.0 (−16.5 to −5.1) | +1.5 (−8.3 to 9.9) |
| 210–300° | wider south-west | −8.0 (−13.2 to −2.5) | +4.6 (−4.3 to 13.5) |
| 0–60° | layout: northern strip only | +9.6 (2.0 to 16.9) | +10.2 (1.3 to 18.8) |
| 0–60° and 240–330° | layout: all exposed sectors | −4.9 (−11.4 to 1.2) | +10.4 (1.4 to 19.1) |
| 240–300°, vs 90–180° only | unexposed reference | −10.8 (−17.5 to −3.0) | +14.6 (3.7 to 25.7) |
| 0–60°, vs 90–180° only | unexposed reference | +4.9 (−3.0 to 12.8) | +19.6 (9.4 to 29.7) |

The west and north-west blocks, where the layout puts most exposure, give the same estimate as the main
specification with a cleaner placebo. No loss is seen with wind from the north (0–60°), although a strip of
Hornsea 2 lies about 1.2 km north of Hornsea 1. The +9.6 pp for those sectors is an artefact of the
comparison group, which then contains the waked west sectors. Against the layout-unexposed sectors the north
shows +4.9 pp (−3.0 to 12.8): no detectable loss, but too noisy to rule out a small one. Using the unexposed
sectors as the only reference makes every placebo fail, so the main design keeps all other sectors as the
reference.

The continuous exposure index explains most of the missing north. The slope of actual/expected on the exposure
at each hour's wind direction is compared post minus pre, net of the controls evaluated with Hornsea 1's
exposure curve. It is −4.0 pp per unit of exposure (−6.9 to −1.6) with ERA5, and −5.6 pp (−8.5 to −2.8) with
CERRA on its 3-hourly hours (`results/exposure_continuous.csv`, `results/cerra_exposure_continuous.csv`).

The loss therefore scales with geometric exposure without any sector being chosen. The exposure of the
northern sectors (1.1–1.3) is less than half of that at 270–300° (2.6–3.3), so the continuous model expects
only about 1 pp of extra loss there, below what the data resolve. The implied energy (79 GWh a year, CI
32–136) is larger and wider than the sector estimate, because it extrapolates along every direction the index
rates as exposed. Relative to the unexposed sectors, the data show more loss at 240° and less at 330° than the
index predicts (`results/exposure_residuals.csv`). The measured loss sits somewhat further south-west than the
layout geometry suggests.

The reanalysis wind direction was checked on Hornsea 1's own wake before Hornsea 2 existed. Each sub-array's
share of farm output by 10° direction follows the geometric index of shading by the other Hornsea 1 turbines,
with correlations of 0.90, 0.81 and 0.92 for west, centre and east. The fit is best when the index is rotated
by −10° (0.96, 0.91 and 0.94; `results/direction_calibration.csv`). Two things follow:

- The mapping of the three BM units to the west, centre and east sub-arrays is supported by the data, not only
  assumed.
- ERA5 wind direction at 100 m is offset by at most about 10° at this site.

### 4.4 Wind speed and the neighbour's state

After the event, the gap is −8.9 and −5.8 pp at 3–5 and 5–7 m/s, deepest at 7–9 m/s (−15.8 pp), then −8.5
pp at 9–11 m/s and −3.9 pp at 11–13 m/s. It is near zero above 13 m/s, where the turbines run at rated power
and a wake costs no energy (Figure 5, `results/by_windspeed.csv`).

![Figure 5](figures/fig5_windspeed.png)

*Figure 5. Hornsea 1's sector gap after Hornsea 2, by wind speed at 100 m.*

In some upwind hours Hornsea 2 is held down for a non-weather reason: an export circuit is out, or the system
operator has instructed it down. These hours are compared with hours in the same 30° sector, 0.5 m/s bin,
quarter of the year and stability class when Hornsea 2 runs normally (Table 4).

**Table 4. Hornsea 1 actual/expected when Hornsea 2 is held down, against matched normal hours.**

| Hornsea 2 state | Matched hours (days) | Hornsea 1 | Matched normal | Difference (95 % CI, day bootstrap) |
|---|---|---|---|---|
| One export circuit down | 87 (18) | 0.896 | 0.727 | +0.169 (0.067 to 0.262) |
| Instructed down by the system operator | 88 (31) | 0.964 | 0.778 | +0.186 (0.080 to 0.290) |

Source: `results/h2_outage_matched.csv`.

When the neighbour extracts less energy, Hornsea 1 recovers 17–19 percentage points of expected output in
comparable weather. Both states are set by grid events, not by Hornsea 1. An instruction to Hornsea 2 can,
however, coincide with system conditions that also affect Hornsea 1, so this comparison is supporting
evidence, not a natural experiment.

A short-window test around each change of Hornsea 2's state was inconclusive. It compares Hornsea 1's
actual/expected in the three hours after the change with the three hours before, using directions with no
wake to remove (60–210°) as a placebo. Events defined by the flags alone move the placebo as much as the
exposed group (+26.7 vs +24.3 pp). Most flagged hours barely reduce Hornsea 2's output: their median deficit
is 5 % of capacity.

Only 12 events show a real drop of Hornsea 2, at least 25 % of capacity below its own power curve. In those,
Hornsea 1 rises by 11.3 pp when Hornsea 2 is upwind and falls by 22.3 pp in the placebo directions. The
difference, +33.6 pp (−12.1 to 67.6), has the expected sign but is far from significant
(`results/h2_events_deficit.csv`). Public hourly data hold too few clean events for this test.

### 4.5 Within the farm

Hornsea 1 exports through three 400 MW BM units serving the west, centre and east sub-arrays. Each unit gets
its own pre-event curve, so the comparison is in absolute energy, not in shares (Table 5,
`results/units_vs_farm.csv`). The sample is the 29 817 hours in which all three units report and none is down.

**Table 5. Hornsea 1 by BM unit, change of own actual/expected, pp, and energy, GWh a year (2023–2025).**

| Unit | Five controls | No controls | Energy, five controls |
|---|---|---|---|
| T_HOWAO-1 (west) | **−17.0 (−23.2 to −11.3)** | −16.4 (−20.5 to −11.7) | 35.6 (23.7 to 48.6) |
| T_HOWAO-2 (centre) | −5.9 (−12.9 to 0.6) | −5.3 (−10.1 to −0.3) | 11.1 |
| T_HOWAO-3 (east) | −4.1 (−12.1 to 4.7) | −3.4 (−10.6 to 3.5) | 7.0 |
| Farm as the sum of the three, same hours | −9.7 (−15.4 to −3.5) | −9.1 (−13.7 to −4.3) | 54.9 (19.9 to 87.7) |

The loss is graded from west to east, as the layout and both wake models predict (Figure 6). The three units
add up to 53.7 GWh a year, and the farm estimated on the same hours gives 54.9 GWh. Units and farm agree on
one sample. The difference from the headline 63 GWh comes from the sample, which keeps only hours with all
three units running, not from the estimator.

Which turbines each unit serves is inferred from Hornsea 1's own internal wake (Section 4.3). An official
mapping of export circuits to BM units has not been found.

![Figure 6](figures/fig6_units.png)

*Figure 6. Hornsea 1 by BM unit and as the sum of units on the same hours: triple difference with 95 %
intervals.*

### 4.6 A second reanalysis

ERA5's error is not constant between years. With CERRA winds on the same 3-hourly hours, the pipeline was
re-run with ERA5 and CERRA, and with speed and direction swapped between them (`results/cerra_shift_2021.csv`).
The 2020-to-2021 jump of Hornsea 1's gap then follows the source of wind speed:

- ERA5 speed: +8.9 pp (3.0 to 15.2).
- CERRA speed: −2.0 to −3.0 pp.

The ERA5–CERRA direction difference is the same in both years. At the Walney farms the jump survives with
CERRA, so there it lies in their output or is shared by both reanalyses. Which reanalysis is closer to the
true wind cannot be said without observations.

Because a sector-dependent speed error can drift, the main estimate was re-run with CERRA over the whole
window. The test and its decision rule were written down and committed before the post-event CERRA data were
downloaded (`docs/cerra_plan.md`). Table 6 gives the result (`results/cerra_main.csv`, Figure 7).

**Table 6. Main estimate on the 3-hourly CERRA hours with four wind inputs, pp (95 % CI).**

| Wind input | Five controls (primary) | Hornsea 1 alone | Irish Sea | North Sea |
|---|---|---|---|---|
| ERA5 | −13.4 (−19.6 to −7.4) | −11.5 | −16.4 | −12.1 |
| CERRA | −14.8 (−21.3 to −8.1) | −13.3 | −16.5 | −15.8 |
| ERA5 speed, CERRA direction | −13.9 | −12.2 | −15.9 | −13.4 |
| CERRA speed, ERA5 direction | −13.2 | −12.4 | −15.1 | −15.3 |

By the pre-specified rule the result is robust: both primary estimates are negative, neither interval
includes zero, and they differ by 1.4 pp. With CERRA, Hornsea 1's own pre-event gap is flat. The western unit
gives −17.0 pp with ERA5 and −17.8 pp with CERRA, and the west-minus-east difference is −11.9 pp with either
(`results/cerra_units.csv`). A direction or speed error in ERA5 would have shifted that gradient.

Half-year event studies were run with both reanalyses for each control set and for Hornsea 1 alone
(`results/cerra_event_study.csv`). All 56 post-event coefficients are negative, and 4 of the 32 pre-event ones
exclude zero. These are not independent tests: they share one treated farm, one event and overlapping data.

![Figure 7](figures/fig7_cerra.png)

*Figure 7. Main estimate on the 3-hourly CERRA hours with ERA5, CERRA and mixed wind inputs, for each
control set.*

The 3-hourly ERA5 estimate (−13.4) is larger than the hourly one (−11.1) because of the sampling of hours, not
the reanalysis. ERA5 alone on each third of the hours gives −13.3, −11.6 and −9.3 pp
(`results/hour_subsamples.csv`); CERRA's analysis hours happen to be the third with the largest estimate.

### 4.7 Sensitivity

Across specifications, the structural spread is about as wide as the statistical interval, and every
specification in this section excludes zero:

- **Leave one control out:** −10.1 to −12.2 pp.
- **A single control farm:** −8.1 (Westermost Rough) to −15.1 pp (West of Duddon Sands).
- **Availability treatment** (none, a quarterly high-wind proxy, declared MEL): −10.8, −12.2 and −11.1 pp.
- **Bootstrap blocks** of 1 to 13 weeks: all intervals exclude zero.
- **Reanalysis and sampling of hours:** −9.3 to −14.8 pp.

Sources: `results/robustness_controls.csv`, `results/robustness_availability.csv`, `results/block_length.csv`.

The placebo date fails only where the controls are absent or limited to the coastal North Sea farms.
Declared availability has the same distribution in exposure and other sectors and across wind-speed bins,
so the availability scaling does not differ by direction.

## 5. Energy and money

The Hornsea 1 loss amounts to about 63 GWh a year in 2023–2025, 1.30 % of its expected output of 4.85 TWh
(Table 7). Losses fall in windier, higher-priced hours: the loss-weighted market price is about £86/MWh,
against a mean of £77/MWh over all upwind hours.

**Table 7. Hornsea 1, energy and value lost per year, 2023–2025 mean.**

| Estimate | Effect, pp | GWh/yr (95 % CI) | Market value, £m/yr | Owner at CfD strike, £m/yr |
|---|---|---|---|---|
| Main: triple difference, five controls | −11.1 | **63.0 (28.9 to 98.8)** | **5.4** (2.5 to 8.5) | **12.1** (5.5 to 18.9) |
| Irish Sea controls | −13.2 | 74.9 | 6.4 | 14.4 |
| North Sea controls | −10.1 | 57.3 | 4.9 | 11.0 |
| Hornsea 1 alone (DiD) | −10.3 | 58.5 | 5.0 | 11.2 |
| CERRA hours, ERA5 winds | −13.4 | 76.1 | 6.6 | 14.6 |
| CERRA hours, CERRA winds | −14.8 | 80.3 | 7.0 | 15.3 |
| Each third of the hours | −13.3 / −11.6 / −9.3 | 75.6 / 65.6 / 53.0 | 6.5 / 5.6 / 4.5 | 14.5 / 12.6 / 10.2 |

Source: `results/valuation_summary.csv`. The intervals are statistical; the rows show the structural spread.

Hornsea 1's three 2014 Investment Contracts top the market price up to an indexed strike price. LCCC daily
data give that strike directly: £183, £193 and £199/MWh in 2023, 2024 and 2025. Each lost MWh is therefore
worth more than twice its market value to the owner: about £12 m a year in total, of which about £6.7 m is
CfD top-up that levy-payers no longer pay (Table 8, `results/valuation_by_year.csv`).

**Table 8. Value by year.** The owner column gives the CfD revenue with its 95 % CI.

| Farm, year | Lost GWh | Strike, £/MWh | Market, £m | Owner, £m | Top-up avoided, £m |
|---|---|---|---|---|---|
| Hornsea 1, 2022 (Aug–Dec) | 15.9 | 175 | 3.2 | 2.8 (1.3–4.4) | −0.4 |
| Hornsea 1, 2023 | 65.2 | 183 | 6.7 | 11.9 (5.5–18.7) | 5.3 |
| Hornsea 1, 2024 | 58.5 | 193 | 4.2 | 11.3 (5.2–17.7) | 7.1 |
| Hornsea 1, 2025 | 65.3 | 199 | 5.3 | 13.0 (6.0–20.3) | 7.7 |
| Hornsea 1, 2026 (Jan–Oct) | 45.1 | 205 | 5.1 | 9.2 (4.3–14.5) | 4.2 |
| Moray East, 2024 (May–Dec) | 12.0 | 78 | 1.1 | 0.9 (0.5–1.3) | −0.2 |
| Moray East, 2025 | 39.2 | 79 | 3.3 | 3.1 (1.8–4.3) | −0.3 |
| Moray East, 2026 (Jan–Oct) | 22.9 | 82 | 2.2 | 1.8 (1.1–2.5) | −0.4 |

When the market price exceeds the strike, as in late 2022, the sign of the top-up flips: the generator would
have paid back, so the wake costs levy-payers money.

The contracts change who carries the loss. Moray East's 2019 auction strike (£78–82/MWh) is close to or
below the market price. Its owner loses about the market value, and the wake slightly raises levy costs.
Moray East's commissioning months are scaled by Moray West's monthly declared availability.

Negative-price rules change little:

- **Moray East (AR2 six-hour rule):** only 0.1–0.8 GWh a year of the loss falls in suspended hours, which
  moves its figures by at most £0.1 m.
- **Hornsea 1 (assumed to have no such rule):** applying the six-hour rule to it as well would lower the
  owner's loss by about £0.2–0.3 m a year.

All figures are energy that would have been produced in hours the system operator did not curtail. They are
valued under the stated CfD assumptions, and the owners' power purchase agreements and hedges are not known.
Replacing the lost energy has a system cost, which this paper does not estimate.

## 6. Moray East after Moray West (exploratory)

The same code, unchanged, was applied to Moray East after Moray West. Moray West lies at about 239° and
20 km from Moray East, so the exposure sectors are 210–270°. The windows are:

- pre: August 2021 to April 2024;
- commissioning, excluded: May 2024 to March 2025;
- post: April 2025 to October 2026.

There is no control-farm adjustment, because no unaffected farm shares the Moray Firth's weather. Walney 1+2
serves as a placebo farm instead.

**Table 9. Moray East tests, pp (95 % CI).**

| Test | Change |
|---|---|
| Moray West upwind (210–270°) vs other sectors | **−19.5 (−27.5 to −11.4)** |
| Placebo sector 30–90° | +4.5 (−3.9 to 14.3) |
| Placebo farm Walney 1+2, 210–270° | −0.1 (−6.4 to 6.2) |
| Placebo farm Hornsea 1, 210–270° (Hornsea 2 already present) | +4.0 (−2.4 to 9.9) |
| Placebo date: 2023–24 vs 2021–22 (both pre-event) | −6.9 (−17.2 to 2.6) |
| With CERRA winds, post to 2026-08 (ERA5 on the same hours: −18.2) | −24.2 (−33.9 to −13.7) |

Source: `results/moray_tests.csv`, `results/cerra_moray.csv`.

Moray West was commissioned in stages and is often curtailed, so its hour-by-hour operation gives a dose.
The output dose is Moray West's metered output divided by its potential at its own ERA5 wind; an alternative
uses its declared availability. Only hours from May 2024 onwards are used, so the dose-response comes from
variation in Moray West's operation, not from the pre/post comparison.

Moray East's deficit grows steadily with dose (Figure 8): +0.1, −10.2, −17.0, −17.5 and −21.0 pp from the
lowest to the highest dose fifth. The weighted slope is −16.3 pp per fully running Moray West (−29.7 to 0.0)
with the output dose and −16.4 pp (−29.1 to −0.4) with the declared-availability dose (`results/moray_dose.csv`).
The placebos are wide and include zero (`results/moray_dose_placebos.csv`).

![Figure 8](figures/fig8_moray.png)

*Figure 8. Left: Moray East's monthly sector gap (210–270° minus other sectors, 5–11 m/s). Right: the gap by
Moray West dose bin, from May 2024 onwards, with the pre-event gap for reference.*

The case is kept as exploratory, for four reasons:

- **Selection.** Only 48.7 % of Moray East's hours survive the filters, mostly because of instructions, and
  the clean sample is not representative of the wind climate: hours above 13 m/s fall from 20.5 % of all hours
  to 5.3 % of clean hours.
- **Pre-event drift.** Moray East's gap was already falling in 2023, before Moray West existed (Figure 8);
  the placebo date gives −6.9 pp (−17.2 to 2.6). Part of the pre/post change may not be due to Moray West.
- **Size.** −20 pp (−24 pp with CERRA) is about twice the Hornsea estimate, and changing
  the reanalysis does not reduce it.
- **The dose.** The output dose shares ERA5 errors with Moray East; the declared-availability dose is largely
  the calendar of the commissioning ramp. Hours with Moray West curtailed but Moray East clean are too few
  (350) to isolate the effect of curtailment.

## 7. Discussion

### 7.1 Comparison with wake models

Table 10 sets the measured loss against the two wake models (`results/wakemodel_*.csv`).

**Table 10. Measured loss against wake models (TI 6 %).**

| Quantity | Measured | Bastankhah | TurbOPark |
|---|---|---|---|
| Hornsea 1 loss from Hornsea 2, all speeds, model baseline, GWh/yr | — | 83 | 184 |
| same, % of model AEP | — | 1.5 | 3.4 |
| 5–11 m/s, on the empirical baseline, GWh/yr | **63 (29–99)** | 64 | 137 |
| Gap change, 240–300° vs other, 5–11 m/s, pp | −11.1 | −3.3 | −7.1 |
| Gap change, 270–330° vs other, pp | −11.0 | −5.7 | −12.0 |
| Loss by sub-array, west / centre / east, % of own AEP | west largest (Table 5) | 2.4 / 1.3 / 0.8 | 5.8 / 3.0 / 1.6 |
| Hornsea 1 internal wake loss without Hornsea 2 | — | 5.5 % | 10.3 % |
| Increase of Hornsea 1's total wake loss due to Hornsea 2 | — | +25 % | +30 % (west +54 %) |

The models' baseline is higher than the empirical one. PyWake's Hornsea 1 output without Hornsea 2 is
5.66 TWh (Bastankhah) and 5.37 TWh (TurbOPark), against an empirical expected output of 4.85 TWh, 86–90 % of
that. The models assume full availability, no electrical losses to the metering point and generic power
curves, and the measurement counts only 5–11 m/s hours. On equal terms, applying the models' 5–11 m/s loss
share to the empirical baseline, the measured loss matches Bastankhah (63 vs 64 GWh). TurbOPark's 137 GWh lies
outside the measured interval.

Turbulence intensity from 4 to 10 % moves Bastankhah between 1.1 and 2.3 % of output (with expansion tied to
turbulence) and TurbOPark between 2.7 and 3.9 % (`results/wakemodel_ti.csv`). The measured 1.3 % stays inside
the Bastankhah range and below the TurbOPark range at every turbulence level.

The shape agrees better than the size suggests:

- **Direction.** The deepest measured loss (290–300°) coincides with TurbOPark's (295–300°) and with the peak
  of geometric exposure (Figure 4).
- **Within the farm.** The west-to-east gradient has the same order in data and models.
- **Most exposed sectors.** The measured gap change (−11.0 pp at 270–330°) is close to TurbOPark's (−12.0).

The models disagree with the data in two places. First, both predict losses with wind from the north
(0–60°), which the data do not show. The continuous exposure analysis suggests that the expected loss there
is below what the data can resolve. Second, the measured directional curve is narrower than the modelled one
and sits somewhat further south-west. Rotating the TurbOPark curve to fit the measured one does not give a
stable offset across stability and veer classes (`results/direction_offset.csv`), so the mismatch is not a
simple direction bias.

### 7.2 Relation to earlier estimates

Both models put the increase of Hornsea 1's total wake loss due to Hornsea 2 at 25–30 %. That is the same
order as the "about 40 %" the Hornsea 1 companies estimated in 2015, which was a relative increase of wake
losses, not a share of output. The measured 1.3 % of output, a model-free estimate for one farm pair, is of the same order as the mean
inter-farm loss modelled for the current North Sea fleet (0.98 %; Warder et al. 2026).

### 7.3 What the estimate means

The estimate is the loss of one farm to one neighbour, measured in unconstrained hours and extrapolated to all
upwind hours at 5–11 m/s. It is consistent with a wake on every check available from public data:

- direction;
- wind speed;
- the neighbour's operating state;
- position within the farm;
- a second reanalysis;
- two engineering wake models.

It is not a demonstrated causal effect in the experimental sense: there is one treated farm and one event, and
many hours do not make many experiments.

## 8. Limitations

- **One treated farm, one event.** The control farms remove regional shocks, but the result rests on a single
  change at a single farm.
- **Reanalysis winds.** One ERA5 grid point per farm cannot resolve a farm of several hundred km², and its
  sector-specific speed error drifts between years. CERRA agrees, but it is also a model. The CERRA check uses
  3-hourly analyses, so it is always compared with ERA5 on identical hours.
- **Excluded, not reconstructed.** Curtailed, capped and negative-price hours are dropped, and the annual
  figure assumes that the clean-hour effect holds in them.
- **Declared availability.** MEL is a declaration, not SCADA availability. Results barely move without it
  (−10.8 to −12.2 pp), but a cross-check with an independent availability reconstruction (Housley 2026) is
  outstanding.
- **Layout.** Turbine positions are digitised from a published figure, not taken from coordinate files. The
  mapping of BM units to sub-arrays is inferred from the data, and the mapping of CfD contracts to BM units is
  not known, so no per-contract split is given.
- **Money.** The hourly market index price stands in for the CfD reference price. Hornsea 1's contracts are
  assumed to have no negative-price rule (worth £0.2–0.3 m a year). Owners' other contracts are not known.
- **Moray East.** The case is exploratory: heavy selection, pre-event drift and an unexplained size
  (Section 6).

## Data and code availability

All code is in this repository under the MIT licence; this text is under CC BY 4.0. Raw data are not
redistributed. The scripts download them from their sources: Elexon BMRS (no key needed), the Copernicus
Climate Data Store (ERA5 and CERRA; a free account and API key are needed) and the LCCC data portal.
`scripts/06_build_panel.py` builds the hourly panel. Steps 10–17 produce every table in `results/`,
`scripts/20_figures.py` produces the figures, and `scripts/99_check_results.py` checks that a fresh run
reproduces the numbers quoted in this paper.

Data licences and attribution:

- Elexon BMRS data: BMRS open data licence.
- ERA5 and CERRA: generated using Copernicus Climate Change Service information.
- LCCC data: Open Government Licence v3.0.
- Validation copy of B1610: Nøst (2025), Dryad, doi:10.5061/dryad.w6m905qzk (31 North Sea farms, 2020–2024).

## References

Abadie, A., Diamond, A. & Hainmueller, J. (2010). Synthetic control methods for comparative case studies.
*Journal of the American Statistical Association* 105, 493–505.

Bastankhah, M. & Porté-Agel, F. (2014). A new analytical model for wind-turbine wakes. *Renewable Energy* 70,
116–123.

Department for Energy Security and Net Zero (2026). National Policy Statement for Renewable Energy
Infrastructure (EN-3), January 2026.

Hersbach, H. et al. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological
Society* 146, 1999–2049.

Housley, P. (2026). Informing wind farm availability and grid curtailment from publicly available energy
trading data. Poster PO10, WindEurope Technology Workshop 2026.

Li, R., Zhang, J. & Zhao, X. (2026). Long-range near-surface wake signatures of offshore wind farm clusters
revealed by satellite observations. *Communications Engineering* 5, 144. doi:10.1038/s44172-026-00684-7.

Morgan Offshore Wind Limited (2025). Morgan Generation Assets, Annex 4.1 (S_D5_4.1), 16 January 2025.

Niayifar, A. & Porté-Agel, F. (2016). Analytical modeling of wind farms: a new approach for power prediction.
*Energies* 9, 741.

Nøst, O. A. (2025). Power production and area usage of offshore wind and the relationship with available
energy in the atmosphere. *PLOS ONE* 20(5), e0321528. doi:10.1371/journal.pone.0321528.

Nøst, O. A. (2025). Offshore wind power production in the North Sea [dataset]. Dryad.
doi:10.5061/dryad.w6m905qzk.

Nygaard, N. G. et al. (2020). Modelling cluster wakes and wind farm blockage. *Journal of Physics: Conference
Series* 1618, 062072.

Nygaard, N. G. et al. (2022). Large-scale benchmarking of wake models for offshore wind farms. *Journal of
Physics: Conference Series* 2265, 022008.

Pedersen, M. M. et al. (2023). PyWake 2.5.0: an open-source wind farm simulation tool. DTU Wind, Technical
University of Denmark.

Ridal, M. et al. (2024). CERRA, the Copernicus European Regional Reanalysis system. *Quarterly Journal of the
Royal Meteorological Society*.

Van Steenberghe & Ovaere (2026). Market inefficiencies in renewable support policies: evidence from offshore
wind Contracts for Difference in Great Britain. Working Paper 2025/1124 (revised), Faculty of Economics and
Business Administration, Ghent University.

Warder, S. C. & Piggott, M. D. (2025). Mapping global offshore wind wake losses, layout optimisation
potential, and climate change effects. *Energy* 331, 136573. doi:10.1016/j.energy.2025.136573.

Warder, S. C. & Piggott, M. D. (2026). Wind farm wake losses under future build-out scenarios. *Wind Energy
and Engineering Research* 5, 100025. doi:10.1016/j.weer.2026.100025.

Warder, S. C., Clare, M. C. A., Bhaskaran, B. & Piggott, M. D. (2026). Assessment and optimisation of regional
scale wind farm deployment using machine learning. *Communications Engineering* 5, 121.
doi:10.1038/s44172-026-00673-w.
