# 11 · Parent Dashboard

A calm, data-rich area for grown-ups, kept behind a **child-lock math gate** so
young children can't wander in. Implemented in
`readingland/screens/parent_dashboard.py`; data from `core/analytics.py`.

## Access
Profile Select → **👪 Parents** → `ParentGate` ("For grown-ups: what is 7 × 8?")
→ on correct answer, opens the dashboard. A wrong answer simply re-rolls the
question.

## What it shows

### Overview KPIs (per child)
| KPI | Source |
|-----|--------|
| Overall progress % | mastered ÷ total items across all stages |
| Current land | highest unlocked stage |
| Stars earned | `stars.total` |
| Accuracy | correct ÷ total answers (event log) |
| Items mastered | e.g. 23 / 89 |
| Day streak 🔥 | consecutive active days |
| Time (7 days) | from `session` events (≈ engaged minutes) |
| Practice next | first open land that still has unmastered items |

### Progress by land
A chunky progress bar per stage (Look & Learn → Story Sky) showing
mastered/total and %, with a 🔒 marker on locked lands — an at-a-glance map of
where the child is and what's next.

### Sounds learned
The Sound Forest words the child has mastered, and the books already read.

### Recent activity
The last 16 events with timestamps, so a parent can see what was practiced and
how a read-aloud went. A pass that skipped a little word is not labeled as
reading every word.

### Settings / management
- **Sound On/Off** (`AudioManager.enabled`).
- **Switch child** (back to profile select).
- **Calm motion** (per child: stills the sky and islands and trims celebrations).
- **Daily goal** (per child: 3, 5, 10 or 15 activities).
- **Lands open through** lets a parent place a child who already knows earlier
  skills. It opens every land up to the chosen one and does not lock later lands.
- **Rename child**, **Reset progress** and **Remove child**, each behind a
  confirmation dialog.

## Privacy & analytics philosophy
- **100% on-device.** Every number is computed locally from the SQLite event log;
  nothing is uploaded or shared. No accounts, no tracking, no ads.
- The dashboard is **insight, not surveillance** — it celebrates growth (streaks,
  mastery, time) and points to the next skill, never shames mistakes.

## How analytics are computed (`Analytics.report`)
```
accuracy            = SUM(correct) / COUNT(answers)
active_days_streak  = consecutive calendar days with ≥1 event (today/yesterday start)
minutes_last_7_days = SUM(session seconds)/60, else ≈ answers×20s estimate
current_stage       = highest unlocked stage
stage_breakdown     = per-stage mastered/total/% (+ unlocked flag)
recent_activity     = last N events, humanized
```
Returns a `DashboardReport` dataclass the screen renders into cards.

## Roadmap (see [`docs/16`](16_future_roadmap.md))
Weekly email-free PDF summary export, multi-child comparison, skill-gap
highlights ("ready for blends!"), and recommended next activities.
