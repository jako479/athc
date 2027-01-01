"""One picture per network: every real 2026 score bug with ours below it, same game.

Usage: uv run python tools/scorebug/network_documents.py NETS OVERTIME NO_DOWN OUT [NETWORK...]
       uv run python tools/scorebug/network_documents.py NETS OVERTIME NO_DOWN OUT versus TOP

NETS, OVERTIME and NO_DOWN are the folders of real cut-outs under tools/scorebug/inputs:
nets, overtime/real and nodown/real. It draws ours with the current code, and writes one
PNG per network into OUT; with `versus` and the picture for its top, nodown/versus-top.png,
it writes nfl-vs-ours.png instead. redraw.py runs both, and saves them as the JPGs in
docs/images/scorebug.
"""

import json
import sys
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from athc.scorebug.bars import BARS, bar_rows, draw_bar
from athc.scorebug.display import Display, Play

from plaintext import draw_plain

# The earlier cut-outs, the overtime ones, the ones without a down, which have ABOVE
# rows more at their top, and where the documents go.
HERE, MORE_REAL, NO_DOWN_REAL, OUT = map(Path, sys.argv[1:5])
ABOVE = 40
STYLES = {"c": "cbs", "f": "fox", "n": "nbc", "e": "espn", "p": "prime", "x": "netflix", "w": "world"}
TITLES = {"cbs": "CBS", "fox": "FOX", "nbc": "NBC", "espn": "ESPN", "prime": "Prime", "netflix": "Netflix", "world": "World"}
# The real bar's edges in each cut-out: left, top, right, bottom. FOX has no box: these are
# the outer edges of the places for the two logos, as far left as right of the clock.
EDGES = {
    "c": (8, 5, 822, 121), "f": (8, 9, 872, 195), "n": (5.5, 6, 964, 138), "e": (8, 8, 991.5, 114),
    "p": (17, 12, 909, 99), "x": (13, 8, 886.5, 103), "w": (5, 4, 995, 56),
}
CITIES = dict(
    line.rsplit(" ", 1)[::-1]
    for line in """Arizona Cardinals|Atlanta Falcons|Baltimore Ravens|Buffalo Bills|Carolina Panthers|Chicago Bears|Cincinnati Bengals|Cleveland Browns|Dallas Cowboys|Denver Broncos|Detroit Lions|Green Bay Packers|Houston Texans|Indianapolis Colts|Jacksonville Jaguars|Kansas City Chiefs|Las Vegas Raiders|Los Angeles Chargers|Los Angeles Rams|Miami Dolphins|Minnesota Vikings|New England Patriots|New Orleans Saints|New York Giants|New York Jets|Philadelphia Eagles|Pittsburgh Steelers|San Francisco 49ers|Seattle Seahawks|Tampa Bay Buccaneers|Tennessee Titans|Washington Commanders""".split("|")
)
# file: away points, home points, quarter, time, away and home timeouts, down, to go
# (0 is goal), play clock (- if it does not show), who has the ball
GAMES = """
c10Seahawks@Raiders_60 0 0 1 14:02 3 3 1 10 6 H
c11Cardinals@Chiefs_60 0 0 1 9:50 3 3 3 6 6 H
c11Steelers@Eagles_60 0 0 1 10:45 3 3 3 8 7 H
c12Jets@Dolphins_100 0 0 1 8:49 3 3 3 13 2 A
c13Bengals@Browns_140 7 14 1 7:02 3 3 3 11 40 A
c13Bills@Patriots_60 0 0 1 12:06 3 3 2 0 9 H
c13Chargers@Buccaneers_60 0 0 1 9:41 3 3 1 10 40 H
c13Lions@Falcons_60 7 0 1 7:49 3 3 3 5 40 H
c14Saints@Panthers_275 7 14 2 14:49 3 3 1 10 40 H
c14Texans@Commanders_100 7 0 1 8:37 3 3 1 10 40 H
c15Bears@Bills_140 7 0 1 8:47 3 3 2 8 40 A
c15Broncos@Raiders_140 3 0 1 6:36 3 3 1 10 40 H
c15Browns@Giants_390 10 0 3 10:09 3 3 1 10 6 H
c15Colts@Titans_140 0 14 1 5:51 3 3 3 20 40 H
c15Cowboys@Rams_100 0 0 1 8:28 3 3 2 15 40 H
c15Jaguars@Texans_230 6 0 2 7:28 2 3 1 10 40 A
c15Ravens@Steelers_100 0 0 1 4:58 3 3 3 8 40 H
c1Packers@Vikings_100 3 0 1 8:42 3 3 3 17 10 H
c3Ravens@Cowboys_1200 0 10 1 3:54 3 3 1 10 40 A
c4Broncos@49ers_60 0 0 1 8:22 3 2 2 10 40 A
n10Steelers@Bengals_60 0 0 1 10:21 3 3 3 3 40 H
n11Vikings@49ers_275 7 7 1 0:59 3 3 1 10 40 H
n12Raiders@Browns_60 0 0 1 9:25 3 3 2 8 40 H
n13Texans@Steelers_60 0 0 1 5:03 3 3 3 7 40 H
n14Bills@Packers_275 7 3 1 2:12 3 3 1 10 6 H
n15Lions@Vikings_60 0 0 1 8:36 3 3 3 10 4 A
n1Cowboys@Giants_275 0 7 2 12:26 3 3 1 10 40 A
n1Patriots@Seahawks_100 0 0 1 9:09 3 3 3 5 40 A
n2Colts@Chiefs_140 7 0 1 6:17 3 3 3 9 6 H
n3Rams@Broncos_100 0 0 1 9:39 3 3 3 6 40 H
n4Lions@Panthers_60 0 0 1 12:09 3 3 4 12 39 A
n5Ravens@Falcons_275 3 7 2 12:30 3 3 4 3 38 A
n7Chiefs@Seahawks_60 0 0 1 12:08 3 3 3 12 40 A
n8Eagles@Commanders_100 0 0 1 11:34 3 3 2 8 11 A
n9Buccaneers@Bears_60 0 0 1 11:13 3 3 2 6 4 H
x12Packers@Rams_100 0 3 1 7:12 3 3 1 10 40 A
x149ers@Rams_100 0 0 1 9:06 3 3 1 10 6 A
e10Chargers@Ravens_275 10 7 2 11:59 3 3 2 9 19 A
e11Bengals@Commanders_60 0 0 1 10:15 3 3 3 4 40 A
e12Panthers@Buccaneers_100 0 0 1 6:22 3 3 1 10 40 A
e13Cowboys@Seahawks_100 7 7 1 8:35 3 3 2 6 10 A
e14Steelers@Jaguars_60 0 0 1 7:43 3 3 3 12 6 A
e15Patriots@Chiefs_100 7 0 1 5:54 3 3 2 10 9 A
e1Broncos@Chiefs_230 0 7 1 4:28 3 3 1 10 40 A
e2Giants@Rams_230 0 7 2 12:44 3 3 3 10 40 H
e3Eagles@Bears_330 0 7 2 11:55 3 3 1 10 40 A
e4Colts@Commanders_100 0 3 1 10:32 3 3 1 10 40 H
e4Falcons@Saints_100 7 0 1 11:59 3 3 2 1 2 A
e6Commanders@49ers_100 0 7 1 10:50 3 3 1 10 40 A
e6Texans@Jaguars_275 7 0 2 10:59 3 3 2 10 40 H
e9Bills@Vikings_60 0 0 1 13:48 3 3 3 14 40 A
p10Commanders@Giants_100 0 0 1 7:41 3 3 3 8 40 A
p11Colts@Texans_230 3 7 2 14:54 3 3 3 19 40 A
p12Broncos@Steelers_100 0 7 1 3:45 3 3 1 10 40 H
p13Chiefs@Rams_140 0 0 1 2:27 3 3 3 4 22 H
p14Vikings@Patriots_60 0 0 1 6:27 3 3 3 3 6 H
p1549ers@Chargers_185 7 7 1 4:00 3 3 2 7 40 A
p2Lions@Bills_60 0 0 1 12:54 3 3 2 15 14 H
p3Falcons@Packers_100 0 0 1 12:33 3 3 1 10 13 A
p4Steelers@Browns_60 0 0 1 12:44 3 3 1 10 40 A
p5Buccaneers@Cowboys_60 0 0 1 12:33 3 3 1 10 40 H
p6Seahawks@Broncos_140 3 0 1 6:21 3 3 1 10 40 H
p7Patriots@Bears_100 0 0 1 10:02 3 3 3 7 3 H
p8Panthers@Packers_60 0 0 1 12:25 3 3 3 8 4 A
p9Jaguars@Ravens_140 7 3 1 4:25 3 3 4 4 9 A
w9Jets@Chiefs_185 6 0 1 3:39 1 3 1 10 - H
w8Patriots@Dolphins_140 3 0 1 5:49 3 3 2 11 - A
w9Buccaneers@Bears_230 3 14 2 11:07 3 3 3 3 - H
w9Jaguars@Ravens_185 7 3 1 4:17 3 3 1 10 39 A
w1549ers@Chargers_185 7 7 1 3:56 3 3 2 7 - A
w15Bengals@Panthers_185 7 7 1 4:31 3 3 2 8 14 H
w15Broncos@Raiders_100 3 0 1 7:39 3 3 2 7 - A
w15Cowboys@Rams_100 0 0 1 8:31 3 3 2 15 - H
w15Jaguars@Texans_60 0 0 1 11:57 3 3 2 14 - A
w15Lions@Vikings_275 10 7 2 1:34 3 3 2 4 27 H
w15Seahawks@Eagles_100 0 3 1 6:49 3 3 2 10 6 A
w10Chiefs@Falcons_230 7 3 2 0:58 3 2 2 10 - A
w11Colts@Texans_230 3 7 2 14:52 3 3 3 19 - A
w12Commanders@Cardinals_100 0 0 1 8:09 3 3 2 8 - H
w12Saints@Bengals_185 0 6 1 5:28 3 3 2 9 - A
w13Bengals@Browns_185 7 7 1 8:43 3 3 2 16 - H
w13Bills@Patriots_185 7 7 1 7:10 3 3 2 19 - H
w13Texans@Steelers_275 0 0 2 10:18 2 3 1 0 22 H
w14Bills@Packers_140 7 3 1 3:54 3 3 1 10 - H
w14Giants@Seahawks_140 0 7 1 5:14 3 3 2 15 - A
f10Patriots@Lions_185 3 7 1 5:09 3 3 3 5 - A
f10Patriots@Lions_275 3 7 2 13:00 3 3 2 8 - H
f10Texans@Browns_100 7 0 1 4:34 3 3 3 3 5 A
f10Texans@Browns_230 17 0 2 11:12 3 3 1 10 - H
f12Eagles@Cowboys_100 0 7 1 5:43 3 3 2 15 - A
f12Eagles@Cowboys_275 3 14 2 7:26 3 3 2 6 4 H
f12Falcons@Vikings_230 0 14 1 2:03 3 3 1 10 - A
f12Falcons@Vikings_390 7 14 2 3:14 3 2 1 10 9 H
f12Giants@Colts_100 0 7 1 9:09 3 3 3 6 5 A
f12Giants@Colts_390 20 13 2 2:21 3 3 2 6 - H
f13Dolphins@Broncos_100 0 3 1 6:53 3 3 2 5 10 A
f13Dolphins@Broncos_140 3 3 1 4:05 2 3 1 10 39 H
f13Jaguars@Bears_100 0 0 1 8:42 3 3 1 10 39 A
f13Jaguars@Bears_330 9 0 2 6:38 2 3 3 4 - H
f14Buccaneers@Ravens_330 7 16 2 1:40 3 3 1 10 35 A
f14Buccaneers@Ravens_275 7 9 2 4:37 3 3 3 4 - H
f14Chiefs@Bengals_185 3 3 1 1:03 3 3 3 6 - A
f14Chiefs@Bengals_230 3 3 2 11:38 3 3 1 10 8 H
f14Rams@49ers_275 6 14 2 6:59 2 3 1 10 6 A
f14Rams@49ers_330 6 14 2 0:21 1 3 3 9 - H
f14Titans@Lions_330 7 17 2 0:11 0 2 3 3 - A
f14Titans@Lions_390 10 17 3 13:36 3 3 1 10 - H
f15Bengals@Panthers_100 0 7 1 9:13 3 3 1 10 8 A
f15Bengals@Panthers_230 7 14 2 13:12 3 3 3 6 - H
f15Dolphins@Packers_185 0 7 2 10:42 3 3 2 9 - A
f15Dolphins@Packers_140 0 0 2 12:18 3 3 3 7 - H
f15Falcons@Commanders_390 0 7 3 9:43 3 3 1 10 - A
f15Falcons@Commanders_185 0 0 2 10:38 3 2 3 4 1 H
f15Jets@Cardinals_100 0 0 1 9:47 3 3 1 10 - A
f15Jets@Cardinals_60 0 0 1 12:25 3 3 1 10 10 H
f15Saints@Buccaneers_60 0 0 1 12:48 3 3 2 8 - A
f15Saints@Buccaneers_185 3 0 2 15:00 3 3 1 10 12 H
f15Seahawks@Eagles_230 3 10 2 9:40 3 3 1 10 2 A
f15Seahawks@Eagles_140 3 3 1 1:42 3 3 2 9 39 H
f1Falcons@Steelers_100 0 3 1 8:24 3 3 1 10 13 A
f1Falcons@Steelers_60 0 0 1 11:20 3 3 2 4 - H
f3Chargers@Bills_140 7 0 1 1:13 3 3 3 5 - A
f3Chargers@Bills_100 7 0 1 5:51 3 3 2 10 9 H
f9Raiders@49ers_390 7 21 2 1:53 2 2 3 19 39 A
f9Raiders@49ers_60 0 0 1 10:51 3 3 2 10 8 H
"""
# The second part of each document: a label, then the game as above. A "-" is what the
# real bar does not show.
STATES = """
Left team has the ball | c3Ravens@Cowboys_126 0 0 1 13:57 3 3 3 4 21 A
Right team has the ball | c3Ravens@Cowboys_280 0 0 1 12:36 3 3 1 10 26 H
One timeout used | c3Ravens@Cowboys_2414 14 10 2 9:18 3 2 1 10 9 A
Red play clock | c12Jets@Dolphins_100 0 0 1 8:49 3 3 3 13 2 A
Goal | c3Ravens@Cowboys_478 0 0 1 9:18 3 3 2 0 30 H
Left team has the ball | f3Chargers@Bills_140 7 0 1 1:13 3 3 3 5 - A
Right team has the ball | f15Falcons@Commanders_36 0 0 1 9:38 3 3 3 10 2 H
One timeout used | f1049ers@Cowboys_798 0 3 1 8:10 2 3 1 10 39 A
Goal | f14Titans@Lions_52 0 0 1 3:34 3 3 1 0 21 H
Left team has the ball | n15Lions@Vikings_96 0 0 1 14:13 3 3 2 8 40 A
Right team has the ball | n15Lions@Vikings_600 3 0 1 7:49 3 3 3 5 36 H
One timeout used | n15Lions@Vikings_2904 10 7 2 0:39 3 2 3 8 40 H
Red play clock | n15Lions@Vikings_1770 10 7 2 11:34 3 3 3 11 7 A
Goal | n1Cowboys@Giants_585 7 14 3 7:05 3 3 2 0 7 H
Left team has the ball | e10Chargers@Ravens_360 10 7 2 5:09 3 3 3 4 40 A
Right team has the ball, one timeout used | e10Chargers@Ravens_440 17 7 2 1:40 2 3 1 10 38 H
Red play clock | e4Falcons@Saints_100 7 0 1 11:59 3 3 2 1 2 A
Goal | e6Texans@Jaguars_940 0 0 1 5:28 3 3 2 0 14 A
Left team has the ball, one timeout used | p1549ers@Chargers_816 31 15 4 1:42 2 3 1 10 40 A
Right team has the ball | p1549ers@Chargers_396 21 7 2 1:04 3 3 3 12 40 H
Goal, red play clock | p1549ers@Chargers_464 21 7 3 11:39 3 3 1 0 3 A
Left team has the ball | x12Packers@Rams_20 0 0 1 14:49 3 3 1 10 40 A
Right team has the ball | x12Packers@Rams_44 0 0 1 12:32 3 3 3 2 40 H
One timeout used, red play clock | x12Packers@Rams_336 10 13 2 2:32 2 3 3 7 3 A
Goal | x12Packers@Rams_464 13 13 3 7:03 3 3 2 0 3 H
Left team has the ball, one timeout used | w9Jets@Chiefs_65 0 0 1 9:00 2 3 1 10 - A
Right team has the ball | w10Chiefs@Falcons_130 7 0 2 12:11 3 3 2 7 - H
Goal | w9Jets@Chiefs_85 0 0 1 6:50 2 3 4 0 - A
Overtime | c14Texans@Commanders_9000 19 19 5 7:42 2 2 1 10 40 H
Overtime | f1Saints@Lions_9000 24 24 5 8:45 2 2 1 10 - H
Overtime | n2Colts@Chiefs_9000 27 30 5 3:15 2 2 3 13 40 A
Overtime | e5Bills@Rams_9000 34 34 5 5:35 1 1 2 10 40 H
Overtime | p6Seahawks@Broncos_9000 14 14 5 9:53 2 2 1 10 40 A
Overtime | x12Packers@Rams_9000 13 13 5 8:00 2 2 1 10 40 A
Overtime | w14Texans@Commanders_9000 19 19 5 8:03 2 2 2 10 6 A
Kickoff | c14Texans@Commanders_9101 7 3 1 1:07 3 3 - - - - K
Extra point | c14Texans@Commanders_9102 19 19 4 3:31 3 3 - - 4 - X
Two-point play | c14Broncos@Jets_9103 19 15 4 1:55 3 1 - - 7 A T
Kickoff | f2Packers@Jets_9101 7 7 2 6:04 3 1 - - - - K
Extra point | f14Chiefs@Bengals_9102 3 9 2 10:06 3 2 - - - H X
Two-point play | f15Falcons@Commanders_9103 20 21 4 0:25 0 2 - - 5 A T
Kickoff | n14Bills@Packers_9101 0 3 1 12:51 3 3 - - - - K
Extra point | n2Colts@Chiefs_9102 6 0 1 8:25 3 3 - - 8 A X
Two-point play | n5Ravens@Falcons_9103 15 17 3 6:53 3 3 - - 11 A T
Kickoff | e5Bills@Rams_9101 0 0 1 15:00 3 3 - - 25 A K
Extra point | e5Bills@Rams_9102 19 14 3 2:45 3 3 - - 16 A X
Two-point play | e5Bills@Rams_9103 19 14 3 2:45 3 3 - - 8 A T 34
Two-point play by the right team | e5Bills@Rams_9113 19 14 3 2:45 3 3 - - 8 H T
Kickoff | p6Seahawks@Broncos_9101 3 7 2 12:52 3 3 - - - - K
Extra point | p7Patriots@Bears_9102 7 19 2 0:14 3 3 - - 10 H X
Two-point play | p6Seahawks@Broncos_9103 9 14 4 5:41 3 3 - - 5 A T
Kickoff | x12Packers@Rams_9101 0 0 1 15:00 3 3 - - 25 - K
Extra point | x12Packers@Rams_9102 9 13 2 8:06 3 3 - - 14 - X
Two-point play | x149ers@Rams_9103 6 0 1 9:30 3 3 - - 12 A T
Kickoff | w2Colts@Chiefs_9101 0 0 1 15:00 3 3 - - 25 H K
Extra point | w2Colts@Chiefs_9102 7 9 1 4:34 3 3 - - 11 H X
Two-point play | w6Seahawks@Broncos_9103 9 14 4 5:41 3 3 - - 3 A T 32
Two-point play | w5Ravens@Falcons_9104 15 17 3 6:53 3 3 - - 11 A T 32
Two-point play by the right team | w6Seahawks@Broncos_9113 9 14 4 5:41 3 3 - - 3 H T
"""
# Each team's record in a game, as the real bar shows it: the left team's, then the right
# one's. A game that is not here has none: in week 1 the networks show none either.
RECORDS = """
c10Seahawks@Raiders 5-4 4-5 | c11Cardinals@Chiefs 3-7 7-2 | c11Steelers@Eagles 6-3 2-7
c12Jets@Dolphins 3-8 1-9 | c13Bengals@Browns 8-3 6-5 | c13Bills@Patriots 10-1 6-5
c13Chargers@Buccaneers 1-10 3-8 | c13Lions@Falcons 8-3 3-8 | c14Broncos@Jets 9-3 4-8
c14Saints@Panthers 3-9 6-6 | c14Texans@Commanders 5-7 5-6-1 | c15Bears@Bills 11-2 11-2
c15Broncos@Raiders 10-3 5-8 | c15Browns@Giants 8-5 7-5-1 | c15Colts@Titans 4-9 2-11
c15Cowboys@Rams 5-8 7-6 | c15Jaguars@Texans 9-4 5-8 | c15Ravens@Steelers 4-9 8-5
c3Ravens@Cowboys 1-1 1-1 | c4Broncos@49ers 2-1 3-0
e10Chargers@Ravens 0-8 4-5 | e11Bengals@Commanders 7-2 3-5-1 | e12Panthers@Buccaneers 5-5 3-7
e13Cowboys@Seahawks 5-7 6-5 | e14Steelers@Jaguars 8-4 8-4 | e15Patriots@Chiefs 7-6 9-4
e2Giants@Rams 1-0 0-1 | e3Eagles@Bears 2-0 1-1 | e4Colts@Commanders 1-2 1-2
e4Falcons@Saints 1-2 1-2 | e5Bills@Rams 3-1 2-2 | e6Commanders@49ers 1-3-1 5-0
e6Texans@Jaguars 1-4 4-1 | e9Bills@Vikings 6-1 6-1
f1049ers@Cowboys 7-1 4-5 | f10Patriots@Lions 5-4 6-2 | f10Texans@Browns 3-5 5-4
f12Eagles@Cowboys 3-7 5-6 | f12Falcons@Vikings 3-7 7-3 | f12Giants@Colts 6-3-1 3-8
f13Dolphins@Broncos 1-10 8-3 | f13Jaguars@Bears 8-3 9-2 | f14Buccaneers@Ravens 4-8 4-8
f14Chiefs@Bengals 9-3 8-4 | f14Rams@49ers 7-5 11-1 | f14Titans@Lions 2-10 9-3
f15Bengals@Panthers 9-4 7-6 | f15Dolphins@Packers 1-12 7-6 | f15Falcons@Commanders 3-10 6-6-1
f15Jets@Cardinals 4-9 4-9 | f15Saints@Buccaneers 3-10 5-8 | f15Seahawks@Eagles 8-5 4-9
f2Packers@Jets 0-1 1-0 | f3Chargers@Bills 0-2 2-0 | f9Raiders@49ers 4-4 6-1
n10Steelers@Bengals 6-2 6-2 | n11Vikings@49ers 7-2 8-1 | n12Raiders@Browns 4-7 6-4
n13Texans@Steelers 5-6 7-4 | n14Bills@Packers 10-2 7-5 | n15Lions@Vikings 10-3 10-3
n2Colts@Chiefs 0-1 1-0 | n3Rams@Broncos 1-1 1-1 | n4Lions@Panthers 2-1 1-2
n5Ravens@Falcons 3-1 2-2 | n7Chiefs@Seahawks 5-0 3-3 | n8Eagles@Commanders 2-5 1-4-1
n9Buccaneers@Bears 3-5 6-2
p10Commanders@Giants 2-5-1 5-2-1 | p11Colts@Texans 3-7 3-6 | p12Broncos@Steelers 8-2 6-4
p13Chiefs@Rams 8-3 7-4 | p14Vikings@Patriots 9-3 7-5 | p1549ers@Chargers 12-1 2-11
p2Lions@Bills 1-0 1-0 | p3Falcons@Packers 0-2 1-1 | p4Steelers@Browns 2-1 2-1
p5Buccaneers@Cowboys 0-4 2-2 | p6Seahawks@Broncos 3-2 3-2 | p7Patriots@Bears 4-2 4-2
p8Panthers@Packers 3-3 4-3 | p9Jaguars@Ravens 5-2 4-4
w10Chiefs@Falcons 6-2 3-6 | w11Colts@Texans 3-7 3-6 | w12Commanders@Cardinals 4-5-1 3-8
w12Saints@Bengals 3-7 7-3 | w13Bengals@Browns 8-3 6-5 | w13Bills@Patriots 10-1 6-5
w13Texans@Steelers 5-6 7-4 | w14Bills@Packers 10-2 7-5 | w14Giants@Seahawks 7-4-1 7-5
w14Texans@Commanders 5-7 5-6-1 | w1549ers@Chargers 12-1 2-11 | w15Bengals@Panthers 9-4 7-6
w15Broncos@Raiders 10-3 5-8 | w15Cowboys@Rams 5-8 7-6 | w15Jaguars@Texans 9-4 5-8
w15Lions@Vikings 10-3 10-3 | w15Seahawks@Eagles 8-5 4-9 | w2Colts@Chiefs 0-1 1-0
w5Ravens@Falcons 3-1 2-2 | w6Seahawks@Broncos 3-2 3-2 | w8Patriots@Dolphins 4-3 1-5
w9Buccaneers@Bears 3-5 6-2 | w9Jaguars@Ravens 5-2 4-4 | w9Jets@Chiefs 2-6 5-2
x12Packers@Rams 6-4 6-4
"""


# The games in which a team wore a throwback, which are left out: network, week, team. The
# world feed is not here, as it kept the usual look. From
# https://www.colorwaysports.com/stories/nfl-teams-record-in-throwback-uniforms-2026
THROWBACKS = """
c 1 Vikings
c 3 Jaguars
c 4 Giants
c 5 Patriots
c 7 Jets
c 13 Buccaneers
c 13 Falcons
c 14 Dolphins
n 7 Seahawks
n 13 Steelers
n 14 Packers
p 6 Broncos
p 6 Seahawks
p 10 Giants
p 13 Rams
p 14 Patriots
p 15 49ers
p 16 Eagles
f 7 Falcons
f 9 Eagles
f 9 Giants
f 10 49ers
f 12 Cowboys
f 13 Bears
f 13 Giants
e 2 Rams
e 13 Seahawks
e 14 Jaguars
"""
NOTES = {
    "e4Colts@Commanders": "on NFL Network, with the same score bug",
    "e6Texans@Jaguars": "on NFL Network, with the same score bug",
}
# What is said under the second part of each document.
STATE_NOTES = {
    "": "Ours knows a two-point play by the button for two-point plays on the game's play-calling screen. The game has no play clock without a down, so ours shows none there in a game. Here ours has the real one's, to compare the look.",
    "netflix": "No real Netflix picture of a two-point play was found yet. Until one is, ours writes 2-POINT TRY there. The SCORING DRIVE strip above its extra point is not part of the bar.",
    "world": "Ours has the week there, in turns with PNFL: no Crucial Catch logo.",
    "fox": "On the extra point FOX has the team's color behind its timeouts. One picture does not say why, so ours has not. From 5 seconds down the digits of our play clock are red with a white edge. FOX's own are outlined at :05, on two of three pictures, and white below.",
    "espn": "ESPN's tab for a two-point play was only seen above the visitors. Above the home team, ours is as far from the other end of the bar and turned around, but for its words.",
}
# Teams that did play, but whose score bug was not found.
NOT_FOUND = {"world": "Titans: NFL Brasil's videos of their games all have the network's own score bug."}
# The bars are BAR wide, the real ones and ours, with MARGIN around them.
BAR, MARGIN, LABEL, GAP = 804, 8, 90, 14
W = BAR + 2 * MARGIN
BACK, GREEN, GRAY = (24, 27, 34), (52, 84, 44), (160, 170, 185)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", size)


def throwbacks() -> set[str]:
    """Each throwback as "network week team"."""
    return set(THROWBACKS.strip().splitlines())


def number(text: str) -> int | None:
    return None if text == "-" else int(text)


@cache
def all_records() -> dict[str, tuple[str, str]]:
    parts = [each.split() for line in RECORDS.strip().splitlines() for each in line.split(" | ")]
    return {game: (away, home) for game, away, home in parts}


def records(game: str) -> dict[str, str]:
    """The records of a game as a Display takes them, by its file's name without the number."""
    away, home = all_records().get(game, ("", ""))
    return {"away_record": away, "home_record": home}


class Game:
    def __init__(self, line: str) -> None:
        self.label, _, values = line.rpartition(" | ")
        self.file, *rest = values.split()
        name = self.file.rsplit("_", 1)[0]
        self.net = name[0]
        teams = name[1:]
        # The week, which the 49ers' name makes hard to see: "p1549ers" is week 15.
        away, self.home = teams.split("@")
        self.away = "49ers" if away.endswith("49ers") else away.lstrip("0123456789")
        self.week = int(away[: -len(self.away)])
        points_a, points_h, quarter, clock, out_a, out_h, down, to_go, play, ball = rest[:10]
        kick = {"K": Play.KICKOFF, "X": Play.EXTRA_POINT, "T": Play.TWO_POINT}.get("".join(rest[10:11]), Play.NORMAL)
        # How many rows above the real bar show as well.
        self.above = int(rest[11]) if len(rest) > 11 else 0
        minutes, seconds = clock.split(":")
        self.display = Display(
            CITIES[self.away], int(points_a), CITIES[self.home], int(points_h),
            int(quarter), int(minutes) * 60 + int(seconds), number(out_a), number(out_h),
            number(down), number(to_go), number(play), None if ball == "-" else ball == "A",
            self.week if self.net == "w" else None, self.away.lower(), self.home.lower(),
            kick, **records(name),
        )
        # A throwback has colors and a logo that ours never has.
        worn = [team for team in (self.away, self.home) if f"{self.net} {self.week} {team}" in throwbacks()]
        old = f"throwback: {' and '.join(worn)}" if worn else ""
        self.note = ", ".join(filter(None, (NOTES.get(name, ""), old)))
        self.made_up = False

    def real(self) -> Image.Image:
        """The real one: its bar BAR wide, with MARGIN of the field on all sides."""
        places = [folder / f"{self.file}.png" for folder in (NO_DOWN_REAL, MORE_REAL, HERE / "real")]
        place = next((each for each in places if each.exists()), None)
        if place is None:
            return self.no_picture()
        picture = Image.open(place).convert("RGB")
        left, top, right, bottom = EDGES[self.net]
        if place.parent == NO_DOWN_REAL:
            top, bottom = top + ABOVE, bottom + ABOVE
        top -= self.above
        scale = BAR / (right - left)
        edge = MARGIN / scale
        # A picture that ends too early goes on in its last colors, or in the color of its
        # corner where the bar itself touches the end.
        pad = 20
        wide = Image.fromarray(np.pad(np.asarray(picture), ((pad, pad), (pad, pad), (0, 0)), "edge"))
        if self.net == "p":
            corner = np.asarray(picture)[-12:, :12].reshape(-1, 3).mean(axis=0).round()
            wide.paste(tuple(int(c) for c in corner), (0, picture.height + pad, wide.width, wide.height))
        box = (left - edge + pad, top - edge + pad, right + edge + pad, bottom + edge + pad)
        size = BAR + 2 * MARGIN, round((bottom - top) * scale) + 2 * MARGIN
        return wide.resize(size, Image.Resampling.LANCZOS, box)

    def no_picture(self) -> Image.Image:
        """A place for a real one that does not exist."""
        self.made_up = True
        cell = Image.new("RGB", self.ours().size, (40, 44, 54))
        words = "No real overtime picture exists yet"
        if self.label != "Overtime":
            words = "No real picture exists yet"
        middle = cell.width // 2, cell.height // 2
        ImageDraw.Draw(cell).text(middle, words, font=font(22), fill=GRAY, anchor="mm")
        return cell

    def bar(self, width: int) -> Image.Image:
        """Our score bug alone."""
        return draw_bar(BARS[STYLES[self.net]], self.display, width, "modern")

    def ours(self) -> Image.Image:
        """Ours, with its edges exactly where the real ones are."""
        left, top, right, bottom = our_edges(self.net)
        width = round(BAR / (right - left))
        bar = self.bar(width)
        rows = bar_rows(BARS[STYLES[self.net]], width)
        above = bar.height - rows
        size = BAR + 2 * MARGIN, round((bottom - top) * rows) + above + 2 * MARGIN
        cell = Image.new("RGB", size, GREEN)
        cell.paste(bar, (MARGIN - round(left * width), MARGIN - round(top * rows)), bar)
        return cell


@cache
def our_edges(net: str) -> tuple[float, float, float, float]:
    """The part of our picture that can be seen, over all games, in shares of its size."""
    seen = np.max([np.asarray(g.bar(1000))[..., 3] for g in all_games() if g.net == net], axis=0) > 128
    across, down = np.nonzero(seen.any(axis=0))[0], np.nonzero(seen.any(axis=1))[0]
    height, width = seen.shape
    return across[0] / width, down[0] / height, (across[-1] + 1) / width, (down[-1] + 1) / height


def draw_pair(game: Game) -> Image.Image:
    real, ours = game.real(), game.ours()
    cell = Image.new("RGB", (LABEL + W, 40 + real.height + 6 + ours.height + GAP), BACK)
    draw = ImageDraw.Draw(cell)
    teams = f"{game.away} @ {game.home}"
    draw.text((0, 0), game.label or teams, font=font(26), fill="white")
    about = f"week {game.week}" + (f", {game.note}" if game.note else "")
    if game.label:
        about = f"{teams}, {about}"
        if game.made_up:
            about = "made up, to show ours"
    draw.text((LABEL + W, 8), about, font=font(17), fill=GRAY, anchor="ra")
    y = 40
    for label, picture in (("Real", real), ("Ours", ours)):
        draw.text((0, y + picture.height // 2), label, font=font(20), fill=GRAY, anchor="lm")
        cell.paste(picture, (LABEL, y))
        y += picture.height + 6
    return cell


def never_shown(style: str, games: list[Game]) -> list[str]:
    seen = {team for game in games for team in (game.away, game.home)}
    return sorted((team for team in CITIES if team not in seen), key=str.lower)


def wrap(line: str, width: int) -> list[str]:
    lines, words = [], ""
    for word in line.split():
        if font(20).getlength(words + word) > width:
            lines.append(words)
            words = "    "
        words += word + " "
    return [*lines, words]


def draw_part(title: str, size: int, cells: list[Image.Image], across: bool, notes: list[str]) -> Image.Image:
    """A title, the pairs in two columns, and notes below them."""
    half = (len(cells) + 1) // 2
    columns = (cells[::2], cells[1::2]) if across else (cells[:half], cells[half:])
    width = 2 * (LABEL + W) + 80
    lines = [part for note in notes for part in wrap(note, width - 60)]
    height = max(sum(cell.height for cell in column) for column in columns)
    page = Image.new("RGB", (width, 66 + height + 30 * len(lines) + 24), BACK)
    draw = ImageDraw.Draw(page)
    draw.text((20, 10), title, font=font(size), fill="white")
    for number, column in enumerate(columns):
        y = 66
        for cell in column:
            page.paste(cell, (20 + number * (LABEL + W + 40), y))
            y += cell.height
    for number, line in enumerate(lines):
        draw.text((20, 66 + height + 30 * number), line, font=font(20), fill=GRAY)
    return page


def draw_document(style: str, games: list[Game], states: list[Game]) -> Image.Image:
    games.sort(key=lambda game: (game.away.lower(), game.home, not game.display.away_has_ball))
    if style == "fox":
        # Only the team with the ball has its color: each team once, with the ball.
        colored = {game.away if game.display.away_has_ball else game.home: game for game in reversed(games)}
        games = [game for game in games if game in colored.values()]
    missing, unfound = never_shown(style, games), NOT_FOUND.get(style, "")
    notes = []
    if missing := [team for team in missing if team not in unfound]:
        notes.append(f"Not on {TITLES[style]} in weeks 1 to 15: " + ", ".join(missing))
    if unfound:
        notes.append("Not found: " + unfound)
    if style == "fox":
        notes.append("FOX shows a team's color only while it has the ball.")
    if style == "cbs":
        notes.append("CBS changes a team's color from game to game. Ours has the one it used most, and changes one of two that are too alike: so some of these differ.")
    teams = draw_part(f"{TITLES[style]} 2026", 36, [draw_pair(game) for game in games], False, notes)
    said = [STATE_NOTES[""], *([STATE_NOTES[style]] if style in STATE_NOTES else [])]
    rest = draw_part("Ball, timeout, play clock, goal, overtime and no down", 30, [draw_pair(game) for game in states], True, said)
    page = Image.new("RGB", (teams.width, teams.height + 20 + rest.height), BACK)
    page.paste(teams, (0, 0))
    ImageDraw.Draw(page).line((20, teams.height + 6, teams.width - 20, teams.height + 6), fill=(70, 76, 90), width=2)
    page.paste(rest, (0, teams.height + 20))
    return page


@cache
def all_games() -> list[Game]:
    return [Game(line) for line in GAMES.strip().splitlines()]


def all_states() -> list[Game]:
    return [Game(line) for line in STATES.strip().splitlines()]


# "NFL versus ours": the sheet nfl-vs-ours.jpg, grouped by network. Each network has one
# block: the pair the sheet had first, cut out of that first picture as it is, then its
# kickoff and its two-point play. Run with the word "versus" and the first picture.
# The networks in the first picture's order: four on the left, three on the right.
VERSUS_ORDER = ("cbs", "fox", "nbc", "prime", "espn", "netflix", "world")
# The pairs of a block after its first one: the words above them, which are also the label
# of the state that is shown.
VERSUS_PAIRS = ("Kickoff", "Two-point play")
VERSUS_FIRST = "Down and distance"
# One more pair where a network has it: ours alone, as no real picture shows it.
VERSUS_MORE = "Two-point play by the right team"
# Where ours differs, said below the network it is about.
VERSUS_NOTES = {
    "fox": ["From 5 seconds down our play clock has red digits. FOX's own are outlined at :05 and white below."],
    "netflix": ["No real picture of a two-point play exists yet. Until one is found, ours writes 2-POINT TRY."],
    "world": ["The world feed has a Crucial Catch logo. Ours keeps the week."],
}
VERSUS_LAST = "The game has no play clock on a kickoff or a two-point play. Here ours has the real one's, to compare the look."
# As in the first picture: how wide each picture's place is, how far in a bar starts, the
# room for the words Real and Ours, and where its two columns start.
V_STRIP, V_EDGE, V_LABEL = 820, 10, 90
V_COLUMNS = 20, 950
V_WIDTH = V_STRIP + V_LABEL
WHITE = (255, 255, 255)


# The first pair of these networks is drawn again, with ours as it is now, and not cut out
# of the first picture: the real picture among the earlier cut-outs, and the left and right
# edge of its bar in it, as the first picture had them.
VERSUS_AGAIN = {
    "cbs": ("c15Bears@Bills_140", 8, 822),
    "fox": ("f15Falcons@Commanders_185", 4, 875),
    # The first picture had a game of week 1, before the teams had records.
    "netflix": ("x12Packers@Rams_100", 13, 886.5),
}
# Of these networks only ours is drawn again, for the game the first picture shows; the
# real one above it stays as the first picture has it.
VERSUS_OURS = {
    "nbc": Display("Detroit", 10, "Minnesota", 7, 2, 603, 3, 3, 3, 5, 4, True, None, "lions", "vikings", **records("n15Lions@Vikings")),
    "world": Display("New York", 0, "Kansas City", 0, 1, 410, 2, 3, 4, 0, None, True, None, "jets", "chiefs", **records("w9Jets@Chiefs")),
    # Added on 2026-12-29: the first pairs of these two were still cut out of the first
    # picture, with ours in the one color of then. Their games are those of compare.py,
    # which drew the first picture.
    "prime": Display("San Francisco", 21, "Los Angeles", 7, 2, 118, 3, 3, 1, 10, 40, False, None, "49ers", "chargers", **records("p1549ers@Chargers")),
    "espn": Display("Atlanta", 7, "New Orleans", 0, 1, 719, 3, 3, 2, 1, 2, True, None, "falcons", "saints", **records("e4Falcons@Saints")),
}


def versus_ours(style: str, real: Image.Image, display: Display) -> Image.Image:
    """The real one as it is in the first picture, and ours below it as it is now."""
    bar = draw_bar(BARS[style], display, V_STRIP - 2 * V_EDGE, "modern")
    ours = Image.new("RGB", (V_STRIP, bar.height + 12), GREEN)
    if style == "nbc":
        field = Image.open(HERE.parent / "nbc" / "field.png").convert("RGB")
        ours = field.resize(ours.size, Image.Resampling.LANCZOS)
    ours.paste(bar, (V_EDGE, 6), bar)
    pair = Image.new("RGB", (V_WIDTH, real.height + 8 + ours.height), BACK)
    pair.paste(real, (0, 0))
    y = real.height + 8
    ImageDraw.Draw(pair).text((0, y + ours.height // 2 - 14), "Ours", font=font(20), fill=GRAY)
    pair.paste(ours, (V_LABEL, y))
    return pair


def versus_pair(game: Game, again: tuple[float, float] | None = None) -> tuple[Image.Image, bool]:
    """The real one and ours below it, as in the first picture; and whether it is real."""
    style = STYLES[game.net]
    bar = draw_bar(BARS[style], game.display, V_STRIP - 2 * V_EDGE, "modern")
    ours = Image.new("RGB", (V_STRIP, bar.height + 12), GREEN)
    if style == "nbc":
        # NBC's bar lets the field through, so it needs a real one behind it.
        field = Image.open(HERE.parent / "nbc" / "field.png").convert("RGB")
        ours = field.resize(ours.size, Image.Resampling.LANCZOS)
    ours.paste(bar, (V_EDGE, 6), bar)
    place = (HERE / "real" if again else NO_DOWN_REAL) / f"{game.file}.png"
    if place.exists():
        left, _, right, _ = EDGES[game.net]
        picture = Image.open(place).convert("RGB")
        if again:
            left, right = again
        else:
            # Without the rows above the bar, but for what the network shows there.
            picture = picture.crop((0, ABOVE - game.above, picture.width, picture.height))
        scale = (V_STRIP - 2 * V_EDGE) / (right - left)
        size = round(picture.width * scale), round(picture.height * scale)
        picture = picture.resize(size, Image.Resampling.LANCZOS)
        real = Image.new("RGB", (V_STRIP, picture.height), BACK)
        real.paste(picture, (V_EDGE - round(left * scale), 0))
    else:
        real = Image.new("RGB", ours.size, (40, 44, 54))
        middle = real.width // 2, real.height // 2
        ImageDraw.Draw(real).text(middle, "No real picture exists yet", font=font(22), fill=GRAY, anchor="mm")
    pair = Image.new("RGB", (V_WIDTH, real.height + 8 + ours.height), BACK)
    draw = ImageDraw.Draw(pair)
    y = 0
    for label, picture in (("Real", real), ("Ours", ours)):
        draw.text((0, y + picture.height // 2 - 14), label, font=font(20), fill=GRAY)
        pair.paste(picture, (V_LABEL, y))
        y += picture.height + 8
    return pair, place.exists()


def versus_lines(note: str, width: int) -> list[str]:
    lines, words = [], ""
    for word in note.split():
        if words and font(18).getlength(words + word) > width:
            lines.append(words)
            words = "    "
        words += word + " "
    return [*lines, words]


def versus_block(style: str, first: Image.Image) -> Image.Image:
    """One network: its name, its three pairs with their words above, and its notes."""
    states = {game.label: game for game in reversed(all_states()) if STYLES[game.net] == style}
    pairs = [(VERSUS_FIRST, first, True)]
    pairs += [(label, *versus_pair(states[label])) for label in (*VERSUS_PAIRS, VERSUS_MORE) if label in states]
    lines = [part for note in VERSUS_NOTES.get(style, []) for part in versus_lines(note, V_STRIP)]
    height = 40 + sum(32 + pair.height + 14 for _, pair, _ in pairs) + 26 * len(lines)
    block = Image.new("RGB", (V_WIDTH, height), BACK)
    draw = ImageDraw.Draw(block)
    draw.text((0, 0), TITLES[style], font=font(28), fill=WHITE)
    y = 40
    for label, pair, is_real in pairs:
        draw.text((V_LABEL, y), label, font=font(20), fill=WHITE)
        if not is_real:
            after = V_LABEL + font(20).getlength(label) + 12
            draw.text((after, y + 2), "(ours only, made up to show it)", font=font(18), fill=GRAY)
        block.paste(pair, (0, y + 32))
        y += 32 + pair.height + 14
    for line in lines:
        draw.text((V_LABEL, y - 4), line, font=font(18), fill=GRAY)
        y += 26
    return block


def versus_runs(first: Image.Image, left: int) -> list[tuple[int, int]]:
    """The rows of each picture in one column of the first picture: first and last."""
    # Only the right half of the pictures' place, which no title reaches.
    part = np.asarray(first.crop((left + V_LABEL + 410, 0, left + V_WIDTH, first.height))).astype(int)
    filled = np.abs(part - np.array(BACK)).mean(axis=(1, 2)) > 6
    edges = np.flatnonzero(np.diff(np.concatenate([[False], filled, [False]]).astype(int)))
    runs = [(int(start), int(end)) for start, end in zip(edges[::2], edges[1::2])]
    return [run for run in runs if run[1] - run[0] >= 20]


def versus_plain() -> Image.Image:
    """Our plain text, which no network has."""
    block = Image.new("RGB", (V_WIDTH, 184), BACK)
    draw = ImageDraw.Draw(block)
    draw.text((0, 0), "Basic", font=font(28), fill=WHITE)
    draw.text((V_LABEL - 3, 9), "(ours only, no network has it)", font=font(18), fill=GRAY)
    draw.text((0, 91), "Ours", font=font(20), fill=GRAY)
    place = Image.new("RGB", (V_STRIP, 130), GREEN)
    display = Display("Denver", 17, "Minnesota", 10, 3, 457, 3, 2, 4, 8)
    text = draw_plain(display, 110, GREEN)
    place.paste(text, ((place.width - text.width) // 2, (place.height - text.height) // 2))
    block.paste(place, (V_LABEL, 40))
    return block


def draw_versus(first_file: Path) -> Image.Image:
    """Every network's block in the first picture's two columns, then its plain text."""
    first = Image.open(first_file).convert("RGB")
    runs = [versus_runs(first, left) for left in V_COLUMNS]
    assert [len(each) for each in runs] == [8, 7], runs
    halves = VERSUS_ORDER[:4], VERSUS_ORDER[4:]
    columns = []
    for left, rows, styles in zip(V_COLUMNS, runs, halves):
        blocks = []
        for number, style in enumerate(styles):
            (top, _), (_, bottom) = rows[2 * number], rows[2 * number + 1]
            pair = first.crop((left, top, left + V_WIDTH, bottom))
            if style in VERSUS_AGAIN:
                file, *edges = VERSUS_AGAIN[style]
                game = next(game for game in all_games() if game.file == file)
                pair, _ = versus_pair(game, tuple(edges))
            if style in VERSUS_OURS:
                real = first.crop((left, top, left + V_WIDTH, rows[2 * number][1]))
                pair = versus_ours(style, real, VERSUS_OURS[style])
                if style == "prime" and pair.height < bottom - top:
                    # Added on 2026-12-29: as high as the pair that was cut out, which had one
                    # blurred row more, so that all below it stays where it was.
                    room = Image.new("RGB", (V_WIDTH, bottom - top), BACK)
                    room.paste(pair, (0, 0))
                    pair = room
            blocks.append(versus_block(style, pair))
        columns.append(blocks)
    columns[1].append(versus_plain())
    last = versus_lines(VERSUS_LAST, V_WIDTH)
    note = Image.new("RGB", (V_WIDTH, 26 * len(last) + 4), BACK)
    for number, line in enumerate(last):
        ImageDraw.Draw(note).text((0, 26 * number), line, font=font(18), fill=GRAY)
    columns[1].append(note)
    height = max(sum(block.height + 24 for block in column) for column in columns)
    page = Image.new("RGB", (first.width, 14 + height), BACK)
    for left, column in zip(V_COLUMNS, columns):
        y = 14
        for block in column:
            page.paste(block, (left, y))
            y += block.height + 24
    return page


if __name__ == "__main__":
    wanted = sys.argv[5:] or list(TITLES)
    OUT.mkdir(parents=True, exist_ok=True)
    if wanted[:1] == ["versus"]:
        page = draw_versus(Path(wanted[1]))
        page.save(OUT / "nfl-vs-ours.png", optimize=True)
        print("nfl-vs-ours", page.size)
        sys.exit()
    for style in wanted:
        games = [game for game in all_games() if STYLES[game.net] == style]
        states = [game for game in all_states() if STYLES[game.net] == style]
        page = draw_document(style, games, states)
        page.save(OUT / f"real-vs-ours-{style}.png", optimize=True)
        teams = {team for game in games for team in (game.away, game.home)}
        print(style, page.size, len(games), "pairs,", len(teams), "teams,", len(states), "states")
