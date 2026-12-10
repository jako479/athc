athc - Assistant to the Head Coach
==================================

Tools for Front Page Sports Football Pro '98 coaches and league managers:
check and edit game plans and profiles, check the play pool, turn
WinLogStats PDBs into Excel workbooks, show the standings, and click the
game's Continue button for you.


WHAT YOU NEED
-------------

64-bit Windows. Nothing else: athc brings its own Python, and installing
needs no internet and no admin rights.

   Windows 8.1 or newer:   check-ppp, config, convert-pdb, gameplan,
                           playpool, profile, standings
   Windows 10 or newer:    autocontinue, generate-schedule


INSTALLING
----------

1. Run athc-<version>-setup.exe.
2. Open a new Command Prompt or PowerShell window and run:  athc --help

athc installs to %LOCALAPPDATA%\Programs\Assistant to the Head Coach,
with these files beside it:

   README.txt               this file
   <command>.txt            one file per command: what it does, examples,
                            options, settings, messages and exit codes
                            (autocontinue, check-ppp, config, convert-pdb,
                            gameplan, playpool, profile, standings, and
                            generate-schedule for the league commissioner)
   CHANGELOG.txt            what changed in each version
   LICENSE.txt              the license

The Start menu has a shortcut to this README.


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

Skip path and play_path if the game is in C:\SIERRA\FBPRO98.
athc config get play_path shows a setting.

athc also comes with the PCFL. To switch league, run the line below, then
set the PCFL's path, play_path and team the same way:

   athc config set league PCFL

To add a league, copy a league folder (see SETTINGS) and rename it.


GETTING STARTED
---------------

   athc --help                  list the commands
   athc <command> --help        help for one command, with examples
   athc --version               show the installed version

A few to try:

   athc check-ppp               check your team's profiles and game plans
   athc gameplan check off1     check your 1st-half offense game plan
   athc convert-pdb 49W6.pdb    make an Excel workbook from a PDB
   athc standings               show the league's standings

off1, def1, off2 and def2 stand for your team's 1st-half offense,
1st-half defense, 2nd-half offense and 2nd-half defense file.

Each command's file (gameplan.txt, profile.txt, ...) describes it in full.

set-normals, set-specials, replace-play and profile copy change your files
in place and make no backup. Copy your game plans and profiles first if
you may want them back.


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
   130   stopped with Ctrl+C (autocontinue stops that way on purpose: 0)

A folder or list of files is done in full, then the code is the worst
outcome: 2, then 1, then 0.

Results, OK and SKIP lines go to stdout; progress, WARN and FAIL lines go
to stderr. So > out.txt keeps the results, 2> err.txt keeps the problems,
and > nul hides all but the problems.


SETTINGS
--------

Your settings live in %LOCALAPPDATA%\athc (athc config reveal opens it):

   athc.toml              the league in use, and the autocontinue and
                          convert-pdb settings
   leagues\PNFL\          the PNFL:
      league.toml           path, play_path, team, ppp_path (where you
                            keep your profiles and game plans, if not in
                            the game) and the league's category names
      gameplan.toml         the league's game plan rules
      profile.toml          the league's profile rules
      scheduler.toml        the schedule builder's settings
   leagues\PCFL\          the PCFL, same files
   Logs\athc.log          the run log
   Cache\                 athc's saved reading of your play files, so
                          commands that read the play pool start fast;
                          safe to delete

Each file explains its settings in comments. athc config edit opens
athc.toml; athc config edit league.toml opens the league's league.toml.


UPGRADING
---------

Run the new version's setup.exe. Your settings are kept: setup only adds
settings files that are missing. To get a fresh copy of a shipped file,
delete it and run setup again.

A setup.exe older than the installed version will not install; uninstall
first to go back.


UNINSTALLING
------------

Uninstall "Assistant to the Head Coach" from Windows Settings > Apps.

This also deletes %LOCALAPPDATA%\athc: your settings, league rules and
run log. Copy anything you want to keep first.


TROUBLESHOOTING
---------------

"athc is not recognized"
   Open a new Command Prompt or PowerShell window; one opened before the
   install does not see athc. If it still fails, run setup again.

A setting seems ignored
   athc reads the league set with athc config set league; athc config get
   league shows it, and athc config path league.toml shows its file.

Every play "is not in the play pool"
   play_path is not your league's play folder. Check it with
   athc config get play_path; fix it with athc config set play_path.

"The system cannot find the file specified."
   The file at the start of the line is not there. For off1, def1, off2
   and def2, check path, team and ppp_path in league.toml.

"Unknown section ...", "Unknown key ..." or "Invalid ..."
   The file at the start of the line holds a name athc does not know
   (often a typo) or a value it does not take. Every problem in the file
   is listed. Fix each in that file (athc config edit opens athc.toml;
   athc config edit league.toml the league's file); the comments in the
   shipped files say what each key takes.

"Unexpected error"
   Something went wrong inside athc. See GETTING HELP.


GETTING HELP
------------

Send these:

   - the command you ran and what it printed (a screenshot is fine)
   - what athc --version prints
   - the run log, %LOCALAPPDATA%\athc\Logs\athc.log
