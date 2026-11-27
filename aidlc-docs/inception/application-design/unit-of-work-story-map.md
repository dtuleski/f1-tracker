# Unit of Work Story Map

"Primary" is the unit where the story's main behavior is built and tested. "Also" is a unit that adds a part of it.

| Story | Unit 1 Race Engine | Unit 2 App, UI and Simulation | Unit 3 Camera and Tags |
|---|---|---|---|
| US-1 Register cars and drivers | | Primary | |
| US-2 Print tag cards | | | Primary |
| US-3 Place the camera and the line | | | Primary |
| US-4 Check every car's tag | | | Primary |
| US-5 Use simulation mode | | Primary | |
| US-6 Set up qualifying | Also: settings validation | Primary | |
| US-7 Run qualifying | Primary | Also: countdown and tower display | |
| US-8 Set up the race | Also: settings validation, minimum lap time | Primary | |
| US-9 Start with F1 lights | Also: sequence timing and random hold | Primary | |
| US-10 Penalize a jump start | Primary | Also: "Jump start" and "+5s" display | |
| US-11 Count laps and time them | Primary | | Also: side-by-side detection, once per pass |
| US-12 Follow the timing tower | Primary: positions, gaps, colors | Also: display and update speed | |
| US-13 Final lap and chequered flag | Primary | Also: banners | |
| US-14 Correct laps and retire a car | Primary | Also: control strip and shortcuts | |
| US-15 See the results | Primary: classification | Also: results screen | |
| US-16 Keep a results file | Primary | Also: save on session end | |
| US-17 Start the app with one command | | Primary | |

## Check
- Every story US-1 to US-17 has exactly one primary unit.
- Unit 1 primary: US-7, US-10, US-11, US-12, US-13, US-14, US-15, US-16
- Unit 2 primary: US-1, US-5, US-6, US-8, US-9, US-17
- Unit 3 primary: US-2, US-3, US-4
