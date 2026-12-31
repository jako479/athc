# Our own clock over the scoreboard

Over the scoreboard the scorebug shows the numbers it reads there. When one cannot be
read, it could count on by itself instead of leaving the last number standing.

## Why

- The play clock is drawn in tiny dots, and a 6 is mostly not read. So 27, 26, 25 shows
  as 27, 27, 25.

## How

- For both clocks, only while a number cannot be read. The next one that is read sets
  it right.
- A clock that was ticking counts on at the pace of the last second that was read. That
  pace is normal, or that of a rundown, when the clocks race while a computer coach
  waits to call its play.
- A clock that stood still stays where it is.
- A second far shorter than a normal one means a rundown. Today only the average over a
  whole scoreboard is kept. The last second would have to be remembered until a normal
  one comes, the clock stops or the scoreboard goes away.

## Known limit

- Where a rundown starts or ends while no number can be read, the count is off until the
  next one that is.
