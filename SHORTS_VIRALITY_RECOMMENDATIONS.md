# pixel-science-shorts: virality and engagement recommendations

Data date: 2026-11-26. Basis: 4 films watched frame by frame (Taipei damper, sunlight age, snowflake growth, pendulum clock) and a Studio screenshot of 6 Shorts. Rain and cloud films were in the screenshot only; their frames were not seen.

## PART 1. PASTE THIS BLOCK INTO NEW SESSIONS

```
RULES FROM CHANNEL DATA (apply before and during every build)

TOPIC GATE (score before writing any script; need 3 of 4, and item 3 is mandatory)
1. A recognizable physical object or place is visible on frame 0 (a tower, a cloud, rain, a clock).
2. The title can state a scale shock or an inversion in 8 words or fewer ("This Giant Ball Stops Skyscrapers", "The sun's light is older than you think").
3. The ending can be a side-by-side race or A/B that answers the opening question by picture before any caption says it.
4. The viewer has a stake ("you", your head, your window).
Reject a topic whose answer is a mechanism told through captions (crystal symmetry, period math) unless it converts into item 3.

TITLE
- The hook must sit in the first 35 characters; the feed cuts titles at about 40.
- Names must match the physics. Pendulum period depends on string length, not on swing amplitude. Say "how far it swings".
- Avoid questions every science channel already answers ("why do snowflakes have 6 arms").

SEQUENCING
- Sample the film every 3 s. At least 10 of 15 consecutive pairs must show a different shot (different archetype or a clearly different camera). Never 3 samples in a row with the same shot.
- Use at least 4 archetypes: one wide location, one interior or macro, one split compare, one data or race scene.
- No scene where the subject is under 30% of frame height and the upper third is empty except for the caption.

PAYOFF
- Last third of the film is a synchronized A/B or race on one screen with a live counter.
- One new number per beat, each bound to the simulation. Cap headline numbers at 6 to 8. If sources disagree, show one range, not four estimates.

FRAME QUALITY
- Warm focal point against a cool field. No near-monochrome palette.
- Subject fills at least half the frame height.
- View your own frames and check label overlaps (Taipei: STEEL CABLES over the 91F tick; sunlight: clipped "285" counter).

GATE COMMAND (run on the final mp4; the bottom two films scored under 2.6)
ffmpeg -v error -i film.mp4 -vf "signalstats,metadata=print:key=lavfi.signalstats.YDIF:file=-" -f null - | awk -F= '/YDIF/{s+=$2;n++} END{print s/n}'
Target 2.8 or higher. Do not use ffmpeg scene detection for cut counting: dither transitions give 0 cuts at thresholds 0.15 and 0.3.
Shot-change count: ffmpeg -i film.mp4 -vf "fps=1/3,scale=216:384,tile=6x4" -frames:v 1 sheet.png, then view the sheet and count.

AFTER EACH UPLOAD
Record in analytics.csv at 48 h and 7 d: views, engaged views, viewed vs swiped away, average view duration, average % viewed, subscribers gained. Also record structure, hook_type, format and experiment from out/meta.json. Change one variable per film when testing.
```

## PART 1B. STORY RULES (kit_version 3, enforced by `psci.py check` and the cold viewer)

- **Structure first.** Every film picks one of five structures (`inversion`, `myth_bust`, `scale_shock`, `mystery`, `what_if`) in `formats/structures.json`; the beats, their windows and their jobs follow from it.
- **Hook.** Line 1 names the object within 8 words, 12 words at most, any of five hook types. A question mark is optional. A rhetorical question the title answers is a weak hook (icefire).
- **Withhold the answer.** A partial result in the first 5 s, the full proof at 60 to 85% of runtime. The wow fact sits at 35 to 65%.
- **Turns.** One "but" or "so" line per 12 s; never two procedure lines in a row.
- **Numbers.** At most 6 headline numbers (4 in a tight film), each with a meaning anchor.
- **End on the peak.** The payoff subject fills 35% of the frame height or more and is the brightest, most moving subject; at most one short line after it.

Analytics columns (one row per film per checkpoint):

```
film,date,checkpoint,views,engaged_views,viewed_pct,swiped_pct,avg_view_s,avg_pct_viewed,subs,structure,hook_type,format,experiment,runtime_s
```

Length test: make two films on comparable topics, one `standard` and one `tight` (`psci.py new <slug> --format tight --experiment len-a`), and compare viewed vs swiped away and average % viewed. Evidence on length is mixed (see the research notes kept outside the repository); the default stays standard until this channel's own data says otherwise.

## PART 2. EVIDENCE

### 2.0 Studio export of 2026-12-04 (13 films, newest reading)

Oleg exported YouTube Studio data for every film made with this kit: 12 usable for the stay rate (viewed vs swiped
away), 11 with a retention curve. Aggregates only; the rows stay outside the repository. Calibration of the cold viewer
against this data: `docs/coldviewer_calibration.md`.

- **The stay rate decides reach.** Spearman of stay rate against engaged views 0.85 (p 0.0005), against views 0.74.
  Body retention barely tracks reach: retention at 10 s, average percent viewed and retention at half the runtime give
  0.20 to 0.37, none significant.
- **Hook and body are separate skills.** all-metals-magnetic has the best stay rate and a body that falls fast;
  taipei101-damper has a middling stay rate and the best body. Stay rate against retention at 10 s: 0.39.
- **The first seconds hold the steepest loss.** Every curve falls fastest in the first 10 s (5 to 20% of runtime);
  snowflake-growth collapses there. A guess of the biggest drop at 15% of runtime hits every curve.
- **One burst, then flat.** Every film gets its views in the first day and then stops growing. The first-day test
  audience decides the outcome, so the package has to work on day one.
- **Frame 0 subject size predicts the stay rate** and is the only simple feature that held on both the 8 tune films
  (leave-one-out Spearman 0.79) and the 4 test films (0.80). Title length scored high on the tune films and fell apart
  on the test films; hook words, number count, motion energy and shot changes were weak or flipped sign.
- The two older findings that shot variety and a settling final picture track reach (2.3) came from 4 films and
  views; on 12 films the stay rate explains reach and shot changes do not hold up as a predictor.

### 2.1 Channel table

Engaged views are views that continue past the first seconds; since the 2026 redefinition a view counts from the first frame ([YouTube blog](https://blog.youtube/inside-youtube/engaged-views-youtube-explained/)). Engaged/views is therefore a stay-rate proxy. Studio also shows "how viewers engaged", the share who stayed past the initial seconds ([Studio help](https://support.google.com/youtube/answer/12220281?hl=en)).

| Film | Age | Views | Engaged | Engaged/views | Views/day | Engaged/day | VPH now |
|---|---|---|---|---|---|---|---|
| Taipei damper | 6 d | ~1,200 | 633 | ~53% | ~200 | ~105 | 8 |
| Sunlight age | 3 d | 762 | 361 | 47% | ~254 | ~120 | 8 |
| Cloud weight | 5 d | 518 | 155 | 30% | ~104 | ~31 | 4 |
| Rain | 1 d | 330 | 114 | 35% | 330 | 114 | 11 |
| Pendulum | 2 d | 300 | 137 | 46% | 150 | ~69 | 6 |
| Snowflake | 3 d | 118 | 52 | 44% | ~39 | ~17 | 2 |

Readings:
- Snowflake is the clear failure on every column.
- Pendulum is mid-pack once age is controlled: its daily rate beats the cloud film, and its stay-rate (46%) is within 1 point of sunlight (47%). Ranking by total views makes it look worse than it is.
- Rain, the newest film, has the fastest day-1 rate (330 views, 11 VPH).
- The two weak films did not lose at the first seconds relative to sunlight. Their gap is distribution, and the screenshot cannot show why. Viewed vs swiped away, average view duration and the retention curve are the missing data.

Limits: one film per topic, ages from 1 to 6 days, rounded "1.2K", VPH is a current rate, and the 6x / 4x / 2.6x badges are undefined here (likely a channel-relative score, unverified). YouTube publishes no official benchmarks for these metrics ([1of10](https://1of10.com/blog/youtube-shorts-analytics/)). Treat everything below as hypotheses to test.

### 2.2 What the four films measure

All four: 1080x1920, 24 fps, 48 to 55 s, loudness -14 LUFS, and every one ends on a frame that returns to its opening. Loudness, format, length and loop closure do not explain the gap.

| | Taipei | Sunlight | Pendulum | Snowflake |
|---|---|---|---|---|
| Duration | 52.5 s | 47.9 s | 55.2 s | 53.4 s |
| File size | 13.0 MB | 14.5 MB | 11.2 MB | 5.6 MB |
| Mean frame difference (YDIF) | 2.97 | 3.26 | 2.53 | 2.21 |
| Shot changes in consecutive 3 s samples | 11 of 16 | 11 of 15 | 3 of 17 | 2 to 3 of 17 |
| Distinct looks | tower exterior, shaft interior, harbor wide, picture-in-picture, split with/without ball | sun cutaway, Earth inset, core zoom, 1 mm texture, race chart, bar chart | one workshop (wide, one push-in, two-clock) | one fog-and-hexagon shot, one lattice zoom |
| Resolving visual | "No ball" vs "Ball" side by side at x3 | straight vs zigzag race, 2.3 s vs 170,000 yr | counters and a bracket | two tiny flakes (about 16 px) and a slider |

### 2.3 Findings, strongest evidence first

1. **Shot variety tracks reach.** The two best films change shot in 11 of 15 to 16 sample pairs; the two weakest in 2 to 3. Motion energy orders the same way except Taipei vs sunlight. Evidence: medium (n=4, confounded with topic).
2. **The best films end on a picture that settles the question.** Taipei shows the tower with and without the ball at triple speed. Sunlight races a straight ray against a random walk and the numbers diverge from 2.3 s to 170,000 years. Snowflake answers "same seed, same flake?" with two flakes too small to read, and pendulum ends on text counters.
3. **Packaging favors object, inversion and stake.** Taipei: a giant golden ball and a skyscraper. Sunlight: a myth-bust with a number reversal. Rain: second-person ("you don't get hurt"). Snowflake and pendulum titles are abstract mechanisms. The snowflake question is asked by every large science channel.
4. **The pendulum title is physically muddled.** "Swing length doesn't change the time" reads as string length, which does change the period (T = 2π√(L/g)). The film shows amplitude. A viewer who knows physics sees an error in the title.
5. **Composition.** Taipei fills the vertical frame with a tall subject and a bright warm ball against a cool sky. Snowflake is near-monochrome navy, the subject sits small in the center, and the upper part is empty apart from the caption. Evidence: visual judgment only.
6. **Number load is not the enemy.** Sunlight carries about a dozen numbers, some conflicting (64,404, 128,522, 170,000, NASA 40,000), and still performs, because one contrast (2.3 s vs 170,000 yr) dominates. Taipei uses about six numbers, each tied to a visual.
7. **Hook structure rules were met by all four and did not separate them.** Every film has a caption by 1.5 s and a loop. Taipei, the best film, has no caption on frame 0, so "caption on frame 0" is unproven for this channel.
8. **Defects seen** (none stopped Taipei from leading): STEEL CABLES label over the 91F tick, "SIMULATION, SWAY DRAWN LARGER" over floor labels, a clipped "285" counter in sunlight.

### 2.4 Experiments to run (one variable each)

- Length: a 30 to 35 s cut of a Taipei-style topic against the current 50 s. Not tested so far; all four films run 48 to 55 s.
- Frame 0: caption present vs absent on otherwise identical films.
- Title: object-first vs question-first on equal topics.
- Collect viewed vs swiped away for all 6 Shorts now. If sunlight and Taipei show a higher "viewed" share than snowflake, the hook is the lever. If they match, retention and loop are.

### 2.5 Open items for Oleg

- The screenshot shows a rain film ("Why you don't get hurt by rain") and a cloud film already live. The handoff lists raindrop-fall as not built. Confirm whether the pack was already used before building it again.
- Upload the rain and cloud films if you want them compared frame by frame; they were not seen here.

Sources: [YouTube blog, engaged views](https://blog.youtube/inside-youtube/engaged-views-youtube-explained/) · [Studio help, content performance](https://support.google.com/youtube/answer/12220281?hl=en) · [vidIQ, viewed vs swiped away](https://vidiq.com/blog/post/get-more-views-youtube-shorts/) · [1of10, Shorts analytics](https://1of10.com/blog/youtube-shorts-analytics/)
