# Scorebug: each network's own text change

Approved by the owner in conversation on 2026-12-27.

## Why

When the down changes, all bars do the same today: the box fades to the color of its text
and back. That was made after one network, ESPN, and does not suit the others. On ESPN
itself it is too bright, as the real box keeps its shading.

## What it does

Every bar changes its down as its own network does: the same motion, shading and timing.
All of it was measured picture by picture on real 2026 games.

| Bar | A new down | Time |
| --- | --- | --- |
| CBS | A seam opens in the middle of the box and spreads outward over the old text. The new text fades in behind it, and its letters move a little apart. Then a ring, twice as bright as the box, runs outward and is gone. | 0.9 s |
| FOX | The old text fades out to the left. The box is empty for a moment. The new text fades in and slides left into its place. | 1.0 s |
| NBC | The two small arrows move in with the old text and fade out with it. The new text fades in, and the arrows run back out from the middle. | 0.5 s, the arrows 1 s |
| Prime, with a distance | Two slanted stripes in the color of the text cover it. The first opens in the middle and spreads right, the second follows from the left edge. They fade away over the new text, which slides in a little from the left. | 0.5 s |
| Prime, the down alone | The old text rolls out at the bottom, the new one comes in from the top. | 0.5 s |
| ESPN | The box gets lighter while the text fades, and goes back with the new text. Its edges go three quarters of the way to white and its middle half, so the shading stays. | 0.7 s |
| Netflix | The old text rolls down behind a line above the clock. The new one fades in almost in its place. | 0.6 s |
| World | The old text slides out to the right, the new one in from the left. | 0.6 s |

- The PNFL versions of Prime and the World feed do the same as their network's.
- The plain text style stays as it is.
- From a down alone to the same down with its distance is a full change as well, as seen on
  ESPN, FOX and Prime.
- Only the down's place and what tells who has the ball are animated. The clocks, the scores
  and all else go on during it.
- FOX's play clock is in that box, but does not move or fade.
- Sizes and places go with the size of the bar.

### When the ball goes to the other team

The new down shows right away, without a logo in between. (The owner's choice.)

- **CBS, ESPN and Prime:** the same change as above. What brings in the new text has the new
  team's color: CBS's seam and ring, and Prime's stripes. ESPN's box takes it while it is at
  its lightest, and the triangle above the score changes sides at that moment.
- **FOX:** a white edge runs over the old team's box from the clock's side and closes it.
  Then the new team's box opens on the other side, the same way backward.
- **NBC:** the old team's strip fades out with its text. Then the new team's opens with a
  short flash of light, and its text fades in.
- **Netflix and the World feed:** the same change as above. The old team's arrow fades out
  and the other one in.

### Kickoffs, extra points and two-point plays

What stands in place of the down comes as on its network, too:

- **ESPN:** the logo fades in over the old text while the box turns black, in 0.2 seconds.
- **Netflix:** the old text is wiped away upward, and NETFLIX is written letter by letter,
  1.5 seconds in all.
- **Prime:** the banner is there at once with its words large and moving, and they shrink
  into their place, 0.9 seconds in all. The PNFL version does it with its own words.
- **FOX and NBC:** the box closes, and opens again for the next down.
- **CBS and the World feed:** the same change as for a down.
- **From a logo back to a down,** and for the words of a two-point play, it is the same change
  as for a down. Only ESPN has another: its black box turns gray first, and gets the
  team's color while the logo fades and the down comes.

### Third down

The distance is there 1.5 seconds after the down changes, on every bar. (The owner's limit: a
second, at most a second and a half.) "3RD DOWN" comes with the network's change, stands
alone for what is left, and goes to "3RD & 5" with the network's change. The 1.5 seconds
end when the distance can be read, even if a ring or an arrow still moves.

FOX's two changes alone would take longer than that. So on a third down the moment in which
its box is empty is cut short. On all other downs it is as on TV.

### What stays as today

- FLAG is there at once, without any change, also in the middle of one. From FLAG to the next
  down it is the network's change. The yellow is gone at the moment the old text is; a box
  that closes, closes in yellow.
- The tab above ESPN and the World feed on a two-point play comes and goes at once.
- Nothing is animated when the bar was away, or got another size or style.

## Goals

- Next to the real one, ours is hard to tell apart in motion, shading and timing.
- The owner does not have to correct it step by step.

## Not part of it

- A setting for the speed, or to turn it off.
- Changes of the scores, the clocks and the timeouts.
- The stripe that FOX shows below the timeouts before a kick.
- A logo between two teams' downs.

## What would make it a failure

- The down can be read later than on TV.
- It jerks, or slows the scorebug down.
- A team's color is wrong for a moment.

## Ways to build it

- **Drawn by the scorebug from measured numbers (chosen).** It is sharp at every size and
  right for every team and color.
- **Pictures taken from the broadcasts, played one after the other.** They are blurred, have
  the wrong teams, and are the network's own footage.
- **One change for all, with another speed and direction for each.** Less work, but only like
  the real ones from afar. CBS, NBC and Prime's stripes would not be possible.

## How it is built

- **Layers.** The bar before and after the change is drawn with an empty box, and the old and
  the new text each on their own. Each step only puts these together, as drawing a whole bar
  takes too long for a step. When a clock or a score changes meanwhile, the bar is drawn in
  the background, so that the animation does not stop for it.
- **Each change names its own part of the bar:** the box, Prime's wider banner, both sides on
  FOX and NBC, and the arrows of Netflix and the World feed. All outside it is the bar as it
  is now.
- **Each network's change is a description of its own** next to its bar: how the old text goes,
  how the new one comes, and what the box does, by time and not by picture. So it is smooth
  at any speed.
- **Something new in the middle of a change:** as long as the old text is still there and the
  new one needs the same kind of change, it goes on to the newest text. Otherwise it is
  finished first, and the next one starts right after it, straight to the newest text.

## How it is checked

- Every bar's change is laid picture by picture next to the real frames, for the same teams
  where our colors are the same.
- It is right if the places are within 2 pixels of a 1080p picture, the times within one frame
  of the broadcast (1/30 second), and the box is as light as the real one within 5 %.
- The builder does this and corrects what is off before the owner sees it. The owner gets one
  picture and one clip for each bar.
- Tests cover the start, the end and the moment of the switch of each change, and that the
  clocks go on during it.

## Not seen on TV

These are filled in from the same network's other changes:

- The World feed with a new down: seen only from a down to the week.
- FOX when the ball goes to the other team: its box was seen closing over the old team, but
  not opening over the new one. Ours opens the way it closes, only backward.
- Prime and the World feed when the ball goes to the other team: the video cut away.

Most of it rests on one game for each network. The videos have 30 pictures a second, only
Netflix's has 60.

## Settled while writing this down

These are the writer's calls, not the owner's:

- Prime has both of its changes, split as on the network. As only a third down stands alone
  here, the roll is only seen there.
- The week and the league's name on the World feed, which take turns, slide as well.
- Logos and banners before a kick are copied too, as the frames for them are there.
- What a reviewer asked about FLAG, the middle of a change, the colors when the ball goes to
  the other team, the lone third down and the tab is answered above, from the frames or from
  how it works today.
- The branch with FOX's background changes a few lines next to these. Whichever is merged
  second needs them put together.
