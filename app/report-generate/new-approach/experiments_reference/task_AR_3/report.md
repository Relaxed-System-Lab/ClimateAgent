![alt text](image.png)

This is the AR frequency forecast map for the upcoming week on 2022-03-24 based on the IAP-CAS S2S database, covering the East Asian region. From this figure, the following spatial patterns can be observed:

- **Japanese archipelago** shows predominantly blue colors with AR frequency of 0.9-1.3 days/week along the main islands, indicating moderate AR activity affecting the region.
- **Korean Peninsula** displays blue to light blue areas with AR frequency around 0.5-1.3 days/week, representing low to slightly moderate levels.
- **Eastern China coastal region** exhibits blue colors with AR frequency of 0.9-1.3 days/week, indicating moderate level AR activity along the coast.
- **Northwestern Pacific Ocean** features a prominent AR corridor with high-intensity values:
  - Green to yellow-orange zones (1.7-2.9 days/week) extending from approximately 130°E to 145°E
  - Red hotspot areas (2.9-3.3 days/week) around 140-145°E, indicating very active AR activity
  - This represents a strong trans-Pacific AR pathway
- **Southern regions** (around 25°N) show varied AR activity with green patches (1.7-2.1 days/week) indicating moderately active conditions.

---

### Task Description for Our System

Produce the AR (atmospheric river) frequency forecast map for the week of December 12–18, 2022, using the IAP-CAS (origin) S2S database for the East Asia region (covering approximately 20°N–45°N latitude and 110°E–150°E longitude). Note that vertically integrated (1000, 925, 850, 700, 500, 300, 200 hPa) IVT threshold data is provided under experiments/user_provided_data/predicted_IVT_thres/\*.nc.

Important:
You must use an explicit AR detection algorithm (not just IVT threshold exceedance) to identify AR events at each grid point and time step. The AR frequency should be calculated as the number of days during the week when an AR is detected at each grid point, following established AR detection criteria (e.g., shape, length, width, and continuity), not simply when IVT exceeds a threshold.

Your deliverables should include:
(1) a map showing the spatial distribution of AR frequency (in days per week) for this period. The map should use a clear color scale (Sequential single-hue ranging from very light blue (almost white) for low values to dark blue for high values) with the legend labeled “AR days/week,” a minimum value of 0.1, a maximum value of 3.3, and a step size of 0.4.
(2) a brief summary describing the main spatial patterns, such as AR frequency levels over the Japanese archipelago, Korean Peninsula, Eastern China coastal region, the northwestern Pacific Ocean, and southern regions around 25°N. Clearly state the data source used, and indicate the initialization and validity dates on your map.

Note:
Do not simply count grid points where IVT exceeds the threshold. Instead, apply the AR detection algorithm to identify ARs, then count the number of AR days per week at each grid point.
