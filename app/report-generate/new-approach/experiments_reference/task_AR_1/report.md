![alt text](image.png)

This is the AR frequency forecast map for the upcoming week on 2022-03-24 based on the IAP-CAS S2S database, covering the West America region. From this figure, the following spatial patterns can be observed:

- **Northern California region** shows blue areas with AR frequency of 0.5-0.9 days/week, indicating lower activity levels.
- **Central California region** primarily displays light blue to blue colors, with AR frequency around 0.5-1.3 days/week, representing low to occasionally moderate levels.
- **Southern California region** shows lighter blue colors with AR frequency around 0.1-0.5 days/week, indicating very low levels.
- **Offshore hotspot area** features a red high-value zone (2.5-3.3 days/week) located around 40°N, 135°W, indicating very active AR activity in this oceanic region.

---

### Task Description

Produce the AR (atmospheric river) frequency forecast map for the week of March 24–30, 2022, using the IAP-CAS (origin) S2S database for the West America region (covering approximately 20°N–50°N latitude and 100°W–140°W longitude). Note that vertically integrated (1000, 925, 850, 700, 500, 300, 200 hPa) IVT threshold data is provided under `experiments/user_provided_data/predicted_IVT_thres/*.nc.`

Important:
You must use an explicit AR detection algorithm (not just IVT threshold exceedance) to identify AR events at each grid point and time step. The AR frequency should be calculated as the number of days during the week when an AR is detected at each grid point, following established AR detection criteria (e.g., shape, length, width, and continuity), not simply when IVT exceeds a threshold.

Your deliverables should include:
(1) a map showing the spatial distribution of AR frequency (in days per week) for this period. The map should use a clear color scale (Sequential single-hue ranging from very light blue (almost white) for low values to dark blue for high values) with the legend labeled “AR days/week,” a minimum value of 0.1, a maximum value of 3.3, and a step size of 0.4.
(2) a brief summary describing the main spatial patterns, such as AR frequency levels in Northern, Central, and Southern California, as well as any offshore high-activity areas. Clearly state the reanalysis data used, and indicate the initialization and validity dates on your map.

Note:
Do not simply count grid points where IVT exceeds the threshold. Instead, apply the AR detection algorithm to identify ARs, then count the number of AR days per week at each grid point.