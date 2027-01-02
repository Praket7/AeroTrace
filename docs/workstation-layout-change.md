# Workstation timeline layout change

The timeline keeps three independent, color-coded lanes in both default preview and demo mode. Default preview samples the existing illustrative formulas for height, vertical speed and heading; demo mode samples `demoMissionAt`. Each lane shows a current value, unit and sampled range. Confidence and battery remain hidden because neither source supplies those measurements. Labels identify the timeline as synthetic and modeled.

The view header wraps its status and demo restart control below the scene title on narrow screens. Timeline metric labels and values have larger type and hit targets, and desktop timelines reserve more height for separated lanes. Native live mode continues to hide the synthetic chart and use its existing camera and telemetry presentation.

## Verification

- `CHROME_PATH='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' node tests/browser/workstation.cjs` — passed in Chrome at 1440, 1024, 768, 390 and 320 px. Assertions cover the default preview's plotted lane data and current values, hidden unavailable metrics, demo provenance, controls, clipping, viewport overflow and metric target sizes.
- `npm run build` — passed; public asset provenance reported 0 issues and the static synthetic workstation built successfully.
- No live flight, recorded-run or physical validation was performed. The plotted default and demo values are illustrative synthetic models.
