![alt text](image.png)

This is the AR frequency map from ERA5 reanalysis data for the period (March 24-30, 2022). From this reanalysis figure, the following spatial patterns can be observd:

- **Northern California region** displays blue areas with AR frequency of 0.9-1.3 days/week, indicating moderate AR activity.
- **Central California region** shows predominantly blue colors with AR frequency around 0.9-1.3 days/week, representing moderate levels.
- **Southern California region** exhibits blue colors with AR frequency of 0.9-1.3 days/week, indicating low to moderate AR activity.
- **Offshore regions** feature multiple green patches (1.7-2.1 days/week) distributed across the Pacific, particularly around 40°N near 135°W and around 25°N near 120°W, indicating moderately active AR corridors.

---

### Task Description For Our System

Produce the AR (atmospheric river) frequency map for the week of March 24–30, 2022, using ERA5 reanalysis data for the West America region (covering approximately 20°N–50°N latitude and 100°W–140°W longitude). Note that vertically integrated (1000, 925, 850, 700, 500, 300, 200 hPa) IVT threshold data is provided under experiments/user_provided_data/predicted_IVT_thres/\*.nc.

Important:
You must use an explicit AR detection algorithm (not just IVT threshold exceedance) to identify AR events at each grid point and time step. The AR frequency should be calculated as the number of days during the week when an AR is detected at each grid point, following established AR detection criteria (e.g., shape, length, width, and continuity), not simply when IVT exceeds a threshold.

Your deliverables should include:
(1) a map showing the spatial distribution of AR frequency (in days per week) for this period. The map should use a clear color scale (Sequential single-hue ranging from very light blue (almost white) for low values to dark blue for high values) with the legend labeled “AR days/week,” a minimum value of 0.1, a maximum value of 3.3, and a step size of 0.4.
(2) a brief summary describing the main spatial patterns, such as AR frequency levels in Northern, Central, and Southern California, as well as any offshore high-activity areas. Clearly state the reanalysis data used, and indicate the initialization and validity dates on your map.

Note:
Do not simply count grid points where IVT exceeds the threshold. Instead, apply the AR detection algorithm to identify ARs, then count the number of AR days per week at each grid point.
