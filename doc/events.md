# Events

How the feed's events are built: what each one spans, what its description says and in what order, which event carries a period you didn't subscribe to, and what happens near the poles. The [README](../README.md) has the overview.

## The events

| Event | Title | From | To |
|-------|-------|------|----|
| Morning astronomical twilight | 🌌 Astronomical dawn | astronomical dawn (sun 18° below) | nautical dawn (12° below) |
| Morning nautical twilight | ⚓ Nautical dawn | nautical dawn | civil dawn (6° below) |
| Morning civil twilight | 🌅 Civil dawn | civil dawn | sunrise |
| Daylight | 🔆 *length* daylight (*share*) | sunrise | sunset |
| Evening civil twilight | 🌇 Civil dusk | sunset | civil dusk (6° below) |
| Evening nautical twilight | ⚓ Nautical dusk | civil dusk | nautical dusk (12° below) |
| Evening astronomical twilight | 🌌 Astronomical dusk | nautical dusk | astronomical dusk (18° below) |
| Night | *moon phase* *length* night (*share*) | sunset | the next sunrise |
| Moon phase (`moon=1`) | 🌕 Full Moon, 🌗 Last Quarter, … | all day | |
| Lunar eclipse (`moon=1`) | 🌘 Partial lunar eclipse, 🔴 Total lunar eclipse | all day | |
| Blue hour (`photo=1`) | 🔵 Morning blue hour, 🔵 Evening blue hour | sun 6° below | 4° below |
| Golden hour (`photo=1`) | 🟠 Morning golden hour, 🟠 Evening golden hour | sun 4° below | 6° above |

- Titles are short, so month and week views show them whole. The twilights are named dawn and dusk, so a title seen without its time (in an agenda, a notification or a search) still says morning or evening. Each twilight runs between the instant it is named after and the next one on the sun's side.
- Daylight and Night lead with their length and its share of the date's 24 hours. They tile the day: Daylight is the sun up, Night the sun down. With twilight events subscribed too, those sit inside the Night event.
- Civil twilight runs from first light to sunrise and from sunset to last light, as weather apps such as Apple Weather use the terms; the military uses them for nautical twilight's 12°.
- Sunrise and sunset are when the sun's top edge crosses the horizon, allowing for refraction. From a height (`elev`) the horizon lies lower, so the sun rises earlier and sets later, and the calendar's description and Daylight's About say so; twilight keeps its angles.
- A date's events belong to the solar day whose transit (solar noon) falls nearest the date's local noon; the day runs from the solar midnight before it to the one after, so each crossing belongs to one day.
- All-day events, on their local date, whatever event types the feed includes:
  - equinoxes and solstices, named by the local season, with the exact moment and facts for the location;
  - days when something changes: sunrises or sunsets turning earlier or later, 12 hours of daylight, the start of each meteorological season (outside the tropics), and the start and end of midnight sun, polar night and fully dark nights.
- With daylight and night (`daynight=1`), a weekly summary runs all day from Sunday to Saturday: the drift of sunrise and sunset, the change in daylight, the moon's principal phases.
- An event states facts about its own day only; a fact about another day gets an event on that day.
- The calendar's description gives the location's daylight range, midnight sun, polar night and white nights.

## The moon's events

With `moon=1`, each principal phase gets an all-day event on its local date, its emoji as the moon looks from the place's hemisphere:

```
🌕 Full Moon
Full Moon at 02:28, 100% lit
Moonset 08:42
Moonrise 17:00
Supermoon, 356,700 km away
It looks 8% larger than an average full moon.
```

- The moonrise and moonset are the date's own, in time order.
- A full moon nearer than 360,000 km is a supermoon, farther than 405,000 km a micromoon, and a calendar month's second full moon a blue moon.
- Partial and total lunar eclipses get an event of their own, with the time of greatest eclipse, the moon's height then, and how much of it the shadow covers, but only when the moon is above the place's horizon at that moment. Penumbral eclipses, which barely dim the moon, are left out.
- The Night event and the weekly summary keep their moon lines.

## Golden and blue hour

With `photo=1`, golden and blue hour are events of their own, named for their half of the day and laid out like the twilights:

```
🟠 Evening golden hour
🕒 This evening
👉 15:56–16:58 🟠 Golden hour
  Warm, low light, long shadows
  Light lingers in the WSW (241°)
16:39 ☀️ Sunset
16:58–17:10 🔵 Blue hour
  Deep, even blue sky

🌗 Moon
Below the horizon

ℹ️ About
The sun sinks from 6° above the horizon to 4° below. …
```

- The schedule lists the blue and golden hours of the event's half of the day and the sunrise or sunset; 👉 marks the event's own, with where the light comes from (the compass point and bearing of the sunrise or sunset).
- The moon during it: up (with how much is lit), below the horizon, or its rise or set.
- About opens with the sun's path, when it crosses both of the period's angles.
- On a day the sun never climbs past 6° there is one golden hour around noon (`🕒 Today`); the morning and evening schedules list it too. Where solar midnight bounds a period, it runs from or to solar midnight, and a day golden from start to finish has an all-day event.

## Descriptions

Each section has an emoji that means the same thing in every event:

| Emoji | Section |
|-------|---------|
| 📊 | The date's 24 hours |
| ☀️ | What the sun does: sunrise and sunset with how far each moved on the clock (`Sunrise 07:40, 1m 13s later`; on the day the clocks change, the hour shows), and solar noon with the sun's height |
| 🔆 / 🌙 | The period's numbers, headed by when it runs: `🔆 Daylight 07:41–16:39` |
| 📷 | Blue and golden hour |
| 🌔 | The moon (the emoji is tonight's phase) |
| 🕒 | A schedule of times, in time order, each twilight with a short note; on a twilight event, every twilight of its half-day, its own marked 👉, and the sunrise or sunset |
| ℹ️ | A closing explanation in a sentence or two |

Daylight and Night run in that order. A twilight opens with its schedule, then the sun, and the hours and numbers of the period it carries, if any. The schedule lists every twilight of its half-day, each with how it changes the sky ("Horizon appears as stars fade"), and the sunrise it leads to or the sunset it starts from (`07:41 ☀️ Sunrise`). 👉 marks the twilight whose event it is, which adds where its light is: the compass point and bearing of today's sunrise or sunset, `Light grows in the ESE (121°)`.

**The numbers** come under a header with the period's times (`🔆 Daylight 07:41–16:39`; none when polar day or night lasts around the clock). The 📊 block and the title give the length. They open with the change since yesterday (`1m 50s shorter than yesterday (−0.3%)`), then:
- a `Year:` line with today as a marker on a track from the year's shortest to its longest, linear, both ends labelled (`9h 08m –●–––––––– 15h 14m`); a marker, not a fill, reads the same in light and dark mode;
- the comparison with each extreme (`Shortest Dec 21: +29m (+5.2%)`);
- the rank among the year's days (`Longer than 58 of 365 days (16%)`).

In polar years the extremes last weeks, so the rank and the dated extremes are left out.

**The moon** gives its phase and illumination, a principal phase that falls in the night, and the moonless parts of the dark sky. Each part names the moonset or moonrise that bounds it (`Moonless from 18:25 to rise 00:44`), and a rise or set that bounds none gets a line of its own. A last line says how much the moon brightens the sky while up.

**Width.** Data lines fit macOS Calendar's event popover, the narrowest place the feed is read: 274 points of the system font at 15 pt, where an emoji takes 21 points, nearly three letters, and a digit up to 9.4. So the 📊 bar carries no hour labels, its header says where it runs, and the `Year:` track is drawn with en dashes. Only prose wraps.

## The 24 hours (📊)

```
📊 24 hours, midnight to midnight
🟦🟦🟦🟦🟨🟨🟨🟨🟦🟦🟦🟦
🟨 Daylight: 8h 59m (37%)
🟦 Night: 15h 01m (63%)
```

- Two colours on purpose: light (🟨, the sun above the horizon) and dark (🟦, the sun below it). Blue rather than black: a black square all but disappears on a dark-mode background, and yellow and blue stay apart for most colour-blind readers. Yellow is faint on a white background (about 1.6:1 contrast, as Apple draws it); every yellow emoji is (1.4 to 2.5:1), so it stays: against the blue beside it it keeps about 3.4:1, and the lines below name both colours. Twilight counts as dark: the twilights have events of their own, and the night's schedule lists them.
- The bar is the date from midnight to midnight in two-hour cells. A cell shows the light that fills most of it, the brighter on a tie, so an hour of polar daylight gets no cell; the line below still gives its length and share.
- Shares are of the date, which has 23 or 25 hours across a DST change (the header says so). They always add up to 100%: each rounds down, then the largest remainders round up, so a share can sit a point under its exact value (9h 01m, 37.6% of the day, reads 37%).
- The Daylight and Night titles show the block's shares. A title's length is its event's own: the night runs into the next morning, and near the poles a daylight can cross midnight, so on those days the title's length and the block's can differ while the share is the block's.
- The block opens Daylight and Night. On a twilight-only calendar it comes with the daylight and night the twilights carry.

## Which event carries what

Any selection of event types still carries every time. A period without its own event goes into the description of the subscribed event that contains it or comes just before it; one with its own event isn't listed again, so with `photo=1` Daylight drops its `📷 Blue and golden hour` block and the twilight schedules their blue and golden hour notes.

- **Daylight-and-night calendar.** Night lists what it holds under `🕒 Tonight`: this evening's twilights, the dark sky (`✨ Dark sky`, the sun more than 18° down) and tomorrow morning's twilights. With twilight events subscribed too, Night lists only the dark sky.
- **Twilight-only calendar.**
  - Daylight rides on the last morning twilight, and night on the first evening one, where it begins; the dark sky closes the schedule of the last evening twilight, which it follows.
  - The twilight nearest sunrise says how sunrise moved and where the sun peaks, the one nearest sunset how sunset moved.
  - The schedules (`🕒 This morning`, `🕒 This evening`) list every twilight of their half of the day and the sunrise or sunset, the event's own twilight marked 👉.
  - Blue and golden hour aren't twilights, so they come as notes rather than entries, on the twilight nearest sunrise for the morning's and nearest sunset for the evening's: blue hour under civil twilight, which holds it (`📷 Blue hour 06:46–06:58`), golden hour under the sunrise or sunset it spans, or under civil twilight on a day without one. That event's About says what they are.

## Alerts

A subscribed calendar is read-only, so its events can't be given a different alert in the calendar app. Without `alert` or `dayalert` the feed has no alarms, and the app's default alert times apply.

- `alert=30` puts an alarm 30 minutes before each sunrise and sunset. Each goes on one event only: the twilight nearest the sunrise or sunset, or Daylight on a calendar without twilights. At 45° latitude civil dawn lasts 30 to 38 minutes, so its alarm comes just after first light. Days without a sunrise or sunset (midnight sun, polar night) get no alarm, and golden and blue hour events never carry one.
- `dayalert=540` puts an alarm at 9:00 on each all-day event's day: equinoxes and solstices, days of change, seasons, moon phases and eclipses, weekly summaries. A negative value counts back into the day before, so `-900` is 9:00 the day before.
- Apple Calendar uses the alarms unless the subscription's Remove Alerts setting is on; it is on by default when subscribing on a Mac. Google Calendar ignores alarms in a calendar added by URL.
- The URL changes with the alerts, so a new choice means subscribing again (a Mac's Calendar can edit a subscription's URL under Get Info).

## Polar day, polar night, white nights

When the sun never crosses a boundary, an event runs to or from solar noon or solar midnight, and its description says why; a twilight's About gives the sun's path that day.

- **Midnight sun:** daylight lasts 24 hours and no twilight or night events appear. On the day it begins or ends, the sun crosses the horizon once, so daylight runs from sunrise to solar midnight or from solar midnight to sunset; twilight boundaries work the same way. The first sunset after the midnight sun can come after local midnight, and its day of change is the date it happens on.
- **Polar night:** the sun doesn't rise, and night runs from solar noon to solar noon. Such a night counts as 24 hours, as daylight under the midnight sun does, though solar days run up to half a minute long or short. Civil twilight then peaks at solar noon. Above about 84.6° the winter noon sun can stay more than 18° below the horizon, and the dark sky lasts around the clock.
- **White nights:** wherever the sun stays within 18° of the horizon all night (above about 48.6° latitude around the summer solstice), the night has no dark sky, and twilight runs through solar midnight.

## Twilight, in more depth

The events keep their explanations short, since they repeat every day. The background:

- At arm's length a fist covers about 10° and three fingers about 6°: civil twilight ends with the sun about three fingers below the horizon, nautical twilight just over a fist, astronomical twilight nearly two.
- Civil twilight is named for everyday activity outdoors without lamps. Aviation rules in many countries count the night from its end to its start; the military uses "first light" and "last light" for nautical twilight's 12°, where weather apps use them for civil twilight's 6°.
- Nautical twilight is named for navigation: the horizon is visible while bright stars are out, which a sextant needs.
- Astronomical twilight is named for astronomers: the faintest galaxies and nebulae need the sun at least 18° down. What glow remains in the dark sky comes from the moon, light pollution, airglow and, under the darkest skies, zodiacal light, sunlight scattered by dust between the planets.
- A twilight's length changes over the year with the angle at which the sun crosses the horizon: the more gently it rises or sets, the longer twilight lasts. It is shortest a little before the spring equinox and a little after the autumn one, and longest in midsummer.
