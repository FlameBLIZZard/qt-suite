# Changelog

## Unreleased

- **Game mode:** while a full-screen or borderless game runs (or one Launchpad sees running), tray pop-ups and Beam's phone-notification pop-ups wait and come back as one "While you played" summary, Toolkit hotkeys are released, and the clipboard watcher and live wallpaper pause. Beam, Sunshine, Remote and Tailscale keep running. Auto, On or Off from a Home card or the tray menu.
- **Remote access card** on Home: whether Tailscale, Remote Desktop, Moonlight (Sunshine), Remote and Beam are up, who is connected right now, and a Start button for Remote or Beam when they're off.
- **Start with the hub, for real:** a tool that doesn't come up right after Windows starts gets two more tries (20 s and 60 s later); only a tool still down after that shows as failed.
- **VOLT:** a phone button on finished downloads hands the file to Beam.
- **Beam:** a badge shows whether the phone reached the PC over Wi-Fi, Tailscale or USB; the Backup page opened from a phone explains that the backup stays on the PC; the Kharcha page and file list fit phone screens; test Beams no longer touch the USB route.
- **Faster when a tool is off:** on Windows, a connection to a switched-off tool takes about 2 s to fail. Daily, Home's glance strip and Beam's address lookup (which the phone uses on every connect) now check the port first, so they answer in 0.3 s instead of 2 s.
- **Remote access card:** connection chips no longer re-animate on every refresh; a new one pops in and one that ends shrinks away.
- **Fixes:** Steam/Epic deals no longer pile up requests and retry after a failed fetch; Soundboard idles lighter when hidden and its status line no longer slides under Stop all; Party's TV screen stacks on narrow windows.
- **Security:** phone notifications can no longer run commands on the PC. The Windows pop-up for a new notification put the message inside a PowerShell command, and curly quotes (which phone keyboards type all the time) end a PowerShell string, so a crafted message could run code. Message text, game names and paths now reach PowerShell only through environment variables. Also: every tool refuses requests from sandboxed frames and `file://` pages (`Origin: null`); the hub refuses API calls another site triggers; all servers send `nosniff` and `no-referrer` and no longer name their Python version; negative or oversized `Content-Length` values are refused instead of holding a thread open; Party checks the Host header (DNS rebinding) and refuses cross-site posts; a restored backup can no longer inject CSS through the Home accent; the Help shortcut only listens to the suite's own tools.
- **Hub:** one "What's new" card instead of up to four replacing each other on load; uptime and memory no longer overlap the Running badge on narrow tiles; Help's tool cards keep their buttons in a row; Ctrl+K only offers "What's new" when you search for it; the phone tool strip fades at the edge to show it scrolls; squarer rail footer buttons.
- **Motion:** switches stretch while held and land with a squash, the Home numbers bounce when a tool starts or stops, and the new card drops in with a stamped NEW tag. All of it follows the Motion setting.

## 1.3.0 (2026-12-01)

- **Remote:** a new remote desktop tool. Open `http://<your-pc>:7802` on any device in your Tailscale network to see and control the PC from a browser, with touch gestures on phones, special keys, a shared clipboard, file drop and multiple screens. New devices pair with a 6-digit code you confirm on the PC (or from a device you already trust); each one gets a key that only works from that device, can be made view-only and can be removed. A strip on the PC shows who is connected and can end it. The Remote tile also lists your other Tailscale PCs so you can control them from here.
- **Party:** couch games for the big screen, with everyone's phone as the controller. Friends scan a QR code to join.
- **Toolkit** (a new button on the rail): 32 extras in seven groups.
  - Phone: phone webcam and mic, find my phone, clipboard stack, stream deck, phone mirror, party mode.
  - Money: Kharcha spending on Home, subscriptions, bill splits with UPI pay links.
  - PC care: auto-cleaner, scheduled backup, focus mode, startup report, folder time machine.
  - Desktop: snap zones, desktop widgets, live wallpaper, skins and sounds.
  - Media: screen recorder, batch photos, music player with lyrics.
  - Games: game launcher, mini arcade, Steam and Epic deals.
  - Power tools: universal search, hotkeys, macros, a plugin folder, auto-update from GitHub releases, share links, achievements, XP and a streak calendar.
- **Own taskbar button:** the Suite window no longer groups under Microsoft Edge. It has its own taskbar button and icon, and pinning it pins QT Suite.
- **Polish:** a faster hub, sturdier endpoints, layouts that work at phone width, and more motion.
- **Security:** clients from the public internet are refused, foreign Host headers and cross-site requests are blocked, wrong-key guesses lock out, uploads and downloads carry Mark of the Web, raw file views can't run script, every tool can only be framed by the hub, and Toolkit downloads are checked against their release's sha256.

## 1.1.0 (2026-11-25)

A friendlier first run, and help that's always one key away.

- **Welcome:** a five-step first-run setup. Pick your tools (with presets and "needs the phone app" badges), choose how the suite starts, learn three keys, then take a 30-second tour. It can also load a QT backup file.
- **Help** (`F1` or the **?** on the rail): getting-started steps, a card for every tool with how to begin, common questions, search, and "Show me" to spot a tool on the rail. Help opens on the tool you're in.
- **Check my setup:** finds busy ports, a missing VOLT engine, no home network, low disk space or a read-only data folder, with fix buttons.
- **Get set up** list on Home that ticks itself, a first-time tip in each tool, and a tip of the day.
- **What's this?** (`Shift+F1`): point at anything to learn what it does.
- **Settings:** a search box, a Settings tour, text size, stronger contrast and a tips switch.
- **Copy a problem report** with your user name and PC name taken out, for bug reports.
- Start menu shortcut **QT Suite Help**, and a finish page in the installer that says what happens next.

## 1.0.0 (2026-11-25)

First public release: the hub plus Beam, VOLT, Burrow, Launchpad, Soundboard, Space Manager, Daily, Lens PC, Kharcha and Ping pages, Inkmotion, Pixlab, and the Pictures / Player / Reader / Code / Archive viewers. It ships as a per-user Windows installer and a portable zip, with Python bundled.
