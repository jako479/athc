athc - Assistant to the Head Coach
==================================

Tools for Front Page Sports Football Pro '98 coaches and league managers:
check and edit game plans and profiles, check the play pool, turn
WinLogStats PDBs into Excel workbooks, show the standings, the power index
and a team's injured players, click the game's Continue button for you, and
show a score bug over the game.


WHAT YOU NEED
-------------

64-bit Windows. Nothing else: athc brings its own Python, and installing
needs no internet and no admin rights.

   Windows 8.1 or newer:   check-ppp, config, convert-pdb, fpi, gameplan,
                           injuries, playpool, profile, standings
   Windows 10 or newer:    autocontinue, generate-schedule, scorebug


INSTALLING
----------

1. Run athc-<version>-setup.exe.
2. Open a new Command Prompt or PowerShell window and run:

      athc --help

athc installs to %LOCALAPPDATA%\Programs\Assistant to the Head Coach,
with these files beside it:

   README.txt               this file
   <command>.txt            one file per command: what it does, examples,
                            options, settings, exit codes and what to do
                            when something goes wrong
                            (autocontinue, check-ppp, config, convert-pdb,
                            fpi, gameplan, injuries, playpool, profile,
                            scorebug, standings, and generate-schedule for
                            the league commissioner)
   CHANGELOG.txt            what changed in each version
   LICENSE.txt              the license

The Start menu's "Assistant to the Head Coach" folder has a shortcut to
this README and to each command's file.


FIRST-TIME SETUP
----------------

athc comes set up for the PNFL, with the game in C:\SIERRA\FBPRO98. Tell
it where your game is and which team is yours:

   athc config set path D:\SIERRA\FBPRO98
   athc config set play_path D:\SIERRA\FBPRO98\PNFL
   athc config set team Denver

   path        the folder with the league's files (PNFL.lge, PNFL.lg2, ...)
   play_path   the folder with the league's plays (.ply files)
   team        your team's name or nickname

Skip path and play_path if the game is in C:\SIERRA\FBPRO98. To see a
setting:

   athc config get play_path

athc also comes with the PCFL. To switch league, run the line below, then
set the PCFL's path, play_path and team the same way:

   athc config set league PCFL

To add a league, copy a league folder (see SETTINGS) and rename it.


GETTING STARTED
---------------

   athc --help                  list the commands
   athc <command> --help        help for one command, with examples
   athc --version               show the installed version

Every command:

   athc check-ppp               check your team's profiles and game plans

   athc gameplan check          check game plans against the league's rules
   athc gameplan list-normals   list the 64 normal plays in a game plan
   athc gameplan list-specials  list the special plays in a game plan
   athc gameplan find-play      find plays by name in game plans
   athc gameplan set-normals    replace all 64 normal plays from a list
   athc gameplan set-specials   replace only the listed special plays
   athc gameplan create         create a game plan from two play lists
   athc gameplan replace-play   replace one play with another

   athc profile check           check profiles against the league's rules
   athc profile copy            copy settings from one profile to others
   athc profile diff            show the differences between two profiles

   athc playpool check          check the league's play pool
   athc convert-pdb             make an Excel workbook from a PDB
   athc standings               show the standings as a page
   athc fpi                     show the power index and playoff projections
   athc injuries                show a team's injured players
   athc autocontinue            click the game's Continue button for you
   athc scorebug                show a score bug over the game or a video

   athc config get              show a setting
   athc config set              change a setting
   athc config path             show where a settings file is
   athc config edit             open a settings file
   athc config reveal           show a settings file in File Explorer

   athc generate-schedule       build a season schedule (Commissioner only)

Note: off1, off2, def1 and def2 are keywords that many commands accept for
your team's game plans and profiles, using the file names and folder in
the league file, or the same names in your "ppp_path" folder if you set
one. This way you don't have to keep entering full file paths.

Each command's file (gameplan.txt, profile.txt, ...) describes it in full.

set-normals, set-specials, create --force, replace-play and profile copy
change your files in place and make no backup. Copy your game plans and
profiles first if you may want them back.


WHAT THE MESSAGES MEAN
----------------------

A status line starts with one of four words:

   OK     done
   SKIP   left alone on purpose
   WARN   done, but worth a look
   FAIL   not done; the line says what went wrong

A line about a file starts with that file, then says what happened.


EXIT CODES
----------

Every command ends with the same codes, for scripts:

   0     done (warnings never change it)
   1     a check found problems, profile diff found differences, find-play
         found nothing, or replace-play replaced nothing
   2     athc could not do it: a bad option, setting or file, or a bug
   130   stopped with Ctrl+C (autocontinue and scorebug stop that way on
         purpose: 0)

A folder or list of files is done in full, then the code is the worst
outcome: 2, then 1, then 0.

Results, OK and SKIP lines go to stdout; progress, WARN and FAIL lines go
to stderr. So > out.txt keeps the results, 2> err.txt keeps the problems,
and > nul hides all but the problems.


SETTINGS
--------

Your settings live in %LOCALAPPDATA%\athc ("athc config reveal" opens it):

   athc.toml              the league in use, and the autocontinue and
                          convert-pdb settings
   scorebug.toml          the scorebug's shortcuts and the look it used
                          last; the scorebug makes this file itself the
                          first time it runs (see scorebug.txt)
   leagues\PNFL\          the PNFL:
      league.toml           path, play_path, rollout_margin, team,
                            ppp_path (where you keep your profiles and
                            game plans, if not in the game) and the
                            league's category names
      gameplan.toml         the league's game plan rules
      profile.toml          the league's profile rules
      scheduler.toml        the schedule builder's settings
   leagues\PCFL\          the PCFL, same files
   Logs\                  the run logs:
      athc-scorebug.log      athc scorebug
      athc-autocontinue.log  athc autocontinue
      athc.log               every other command

Each file explains its settings in comments. To open them:

   athc config edit                opens athc.toml
   athc config edit league         opens the league's league.toml
   athc config edit gameplan       opens the league's gameplan.toml

The keywords are athc, league, gameplan, profile and scheduler.


UPGRADING
---------

Run the new version's setup.exe. Your settings are kept: setup only adds
settings files that are missing. To get a fresh copy of a shipped file,
delete it and run setup again. When a version has to replace a settings
file, CHANGELOG.txt says so.

A setup.exe older than the installed version will not install; uninstall
first to go back.


UNINSTALLING
------------

Uninstall "Assistant to the Head Coach" from Windows Settings > Apps.

This also deletes %LOCALAPPDATA%\athc: your settings, league rules and
run logs. Copy anything you want to keep first.


TROUBLESHOOTING
---------------

"athc is not recognized"
   Open a new Command Prompt or PowerShell window; one opened before the
   install does not see athc. If it still fails, run setup again.

A setting seems ignored
   athc reads the league in use. To see which league that is, and where
   its league.toml is:
      athc config get league
      athc config path league

Every play "does not exist" or "is not in the play pool"
   play_path is not your league's play folder. Check it, then set the
   right one:
      athc config get play_path
      athc config set play_path FOLDER

A play "does not exist", "cannot be read" or is the wrong kind of play
   The play file is not what its game plan saved. See IF SOMETHING GOES
   WRONG in gameplan.txt.

"Uses invalid categories: ..." or "Uses banned categories: ..."
   A profile calls a category its side cannot use, or one the league
   does not allow. See IF SOMETHING GOES WRONG in profile.txt.

"The system cannot find the file specified."
   The file at the start of the line is not there. For off1, def1, off2
   and def2, check path, team and ppp_path in league.toml.

"Unknown section ...", "Unknown key ..." or "Invalid ..."
   The file at the start of the line holds a name athc does not know
   (often a typo) or a value it does not take. Every problem in the file
   is listed. Fix each in that file; the comments in the shipped files
   say what each key takes. To open the files:
      athc config edit
      athc config edit league
   or the keyword of the file named: gameplan, profile or scheduler.

"Unexpected error"
   Something went wrong inside athc. See GETTING HELP.


GETTING HELP
------------

Send these:

   - the command you ran and what it printed (a screenshot is fine)
   - what "athc --version" prints
   - the log of that command, in %LOCALAPPDATA%\athc\Logs:
     athc-scorebug.log, athc-autocontinue.log, or athc.log for every other
     command
