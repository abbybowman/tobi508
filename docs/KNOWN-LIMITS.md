# Known limits, per test

What each built test cannot do today. The limits that give a PASS or a
DOES NOT APPLY a tester would not are also in the README's "Known wrong
outcomes" table, each with a page that shows it. Everything else here
is NEEDS REVIEW-safe unless it says otherwise. Browser checks still to
run (mostly Windows headed Chrome) are in
[specs/rules/_browser-checks.md](../specs/rules/_browser-checks.md).

A fix removes its line in the same commit. The README's table of
wrong PASS and DOES NOT APPLY outcomes is a short list of the lines
below; fix them there too. When a line was found, and
by which step, is a note at its end, not a heading. Lines marked
**⚑ Check** may be out of date (reorganised 2026-11-17 without
re-testing): confirm and remove, or remove the mark.

## Every test

- **Results can shift with the browser version.** TOBI tests in the
  Chromium its Playwright pin ships, and Chrome changes behavior the
  tests read (where Tab goes after a modal dialog closes moved between
  Chrome 153 and 157, #142). An outcome from one browser version is not
  promised on another: a tester's installed Chrome (`BROWSER_CHANNEL=chrome`)
  or a later pin may differ. Every report records the browser and
  Playwright versions (`versions.browser`, `versions.playwright`); compare
  two runs only on the same one. Each upgrade reruns the rounds and shows
  every moved cell ([upgrade-the-browser.md](how-to/upgrade-the-browser.md)).
- **Recordings and replays.**
  - A page that loads code only when it is used may lack it in the
    recording; guard GU then holds a PASS at NEEDS REVIEW
    ([solutions](solutions/recordings-miss-lazy-scripts.md)). The chunk
    store saves such code (the freeze runs it too) up to 10 MB a file, 24
    MB and 300 files a page, 5 levels deep; more stays unrecorded. Round
    3's community pages need about 163 files, two of 6.9 MB and 5.6 MB,
    which the limits before step 25 ([#134](https://github.com/abbybowman/tobi508/issues/134))
    refused, so guard GU held 4.B and 5.D there. Round 3's own freeze
    still lacks them; the rerun uses a copy with them added
    (`evals/judging/gate-2026-11-20-134/`).
  - A frame whose address changes on every load (reCAPTCHA, a lazy
    video embed, an OpenID Connect sign-in frame) is not in a frozen
    copy: its replay asks for an address the recording never saw and is
    aborted. The freeze lists such frames in `freeze.json`
    (`frames_not_recorded`, step 10a). On round 3's community pages the
    app may leave the page when its sign-in frame is missing (not shown
    in the reports).
  - An application that serves the same HTML at every address: since
    step 26 ([#134](https://github.com/abbybowman/tobi508/issues/134)) an
    identical document is the tested page again only at the tested
    page's host and path apart from the query string, so 9.A to 9.C and
    19.A compare such pages once drawn. The cost: 19.A no longer verifies
    an `index.html` alias by its document (round 2's CILab serves
    `/cilab/index.html` as the same file as `/cilab/`, no redirect, key
    Pass), so such a page can be NEEDS REVIEW where a person passes it.
  - A page whose script fails on load shows what a visitor sees, but
    the report does not say so: page script errors are not recorded as
    a note. Round 1's "Was this page helpful?" popup never opens, live
    or recorded ("jQuery is not defined"), except on a replay of a
    heavily loaded machine, where it opened on two pages and changed
    4.C, 4.E, 4.F and 5.D there. Reruns that score a round run one round
    at a time.
  - A stuck page load can run past its time limit. An other page's media
    download once ran 342 s past a 20 s limit (step 6h); that cause is
    gone (other pages no longer record media), the general one is not.
- **Pages drawn after load.** Every load waits until the count of
  elements that take focus has not changed for 2 s (at most 10 s;
  step 23, 4.C 1.17.0), so a page drawn about a second after load is
  read as drawn (round 3's applications, 0.7 to 1.1 s on replay). The
  first load of each address costs 2 s more. When the page more than
  doubled its elements after the walk began (or had no form field and
  then had some), the tests that read the walk decide nothing (row WL,
  step 22: 4.A, 4.C, 4.F, 5.A to 5.D, 5.F). A page still drawing itself
  when the 10 s wait ends (its count changed in the wait's last 2 s) is
  now caught: 4.A, 4.C, 4.F, 5.A to 5.C and 5.F cannot PASS or say DOES
  NOT APPLY on it (guard WL, #134; fixture `walk/drawn-after-wait.html`,
  controls drawn at 11 s: before, 4.A and 4.C PASS and 5.A to 5.F DOES
  NOT APPLY). **Still open:** 5.D does not take the guard yet (#135 and
  #137 hold its spec), nor 4.D, 4.E, 5.G and 5.H. A page whose count
  does not change for its first 2 s and that draws only after the walk's
  recount (at least 3 s after load, later on a long walk) ends the wait
  early and is read as it stood: no guard sees it.
- **Web components and frames** are read by every reader and decided
  on the same rows (step 8). Not read: a closed shadow root, and a
  frame the recording lacks (PASS and DOES NOT APPLY are held,
  `frames_missing`). A frame's fields are read on the frame opened
  alone and pictured in place on the page, with the page's words beside
  the frame added to their nearby text (5.A 1.18.0, #137 step 37). For a
  frame inside a frame, only the top page's words are added. 4.F's J1 on
  a frame's pop-up order (round 2 p09) still reads the frame alone.
- **Content that opens.** Menus, tabs, accordions and filters are opened
  on a fresh load (`reveal.py`; guards RV and RC), and 4.C and 4.E walk
  what opened (`opened.py`, step 6g), 4.D pictures it (4.D 1.13.0,
  step 15; a menu that closes when focus leaves it gives no before
  picture, so its items go to the judge), and 5.D fills the fields in it
  (5.D 1.13.0, step 15). 4.A and 4.F read opened content since 4.A
  1.21.0 and 4.F 1.16.0 (step 15, [#135](https://github.com/abbybowman/tobi508/issues/135)).
  A form behind a plain button (no ARIA marker) is opened too since
  #135 H-08 (4.A 1.22.0, 4.C 1.20.0, 4.D 1.14.0, 4.E 1.10.0, 4.F 1.17.0,
  5.A 1.17.0, 5.B 1.15.0, 5.C 1.17.0, 5.D 1.14.0): guard CN's sweep finds
  the button that shows it, and that button is opened as a menu is. Not
  opened: a plain button that shows something other than a form field
  (links, text), and one that is not a Tab stop (4.A's pointer scan finds
  it; the other tests hold a PASS, guard RV). On a page with more than 40
  things to press the sweep does not run, so a hidden form no menu showed
  holds a PASS too. 5.F and 5.G do not read opened content: guard CN
  keeps them at NEEDS REVIEW there, and an editable text area is not
  read by any test.
- **Guard CN matches hidden fields by their place in the page:** a page
  that rebuilds its elements when a section opens can make a field that
  was read look unread, so a test is NEEDS REVIEW when it need not be.
  Abby accepted it on 2026-11-12 "until part D's shared reader gives
  elements a stable identity". **⚑ Check:** part D (step 8) is built;
  whether it gave elements a stable identity is not recorded.
- **Fields hidden from everyone (guard CN; 5.A to 5.H).** Only a hidden
  part of a form shown on load can be out of scope, and only when
  nothing a careful tester does shows it (the reveal pass, every opener
  pressed, a 15 s watch and a scroll, a choice and typing sweep, then
  its buttons pressed with values typed). A field whose whole form is
  hidden on load (a popup, a panel, a mobile copy) stays counted.
  Accepted, each a rare wrong DOES NOT APPLY or PASS: a field shown only
  by typing a particular value, by hovering, after more than 15 s, or by
  leaving the page. The check adds about 17 s a page with hidden fields;
  nothing is decided when the reveal pass did not run, left a trigger
  unopened, or the page has more than 40 openers. Waiting: a mobile copy
  out of scope, by a positive test (a form hidden at the tested window
  and shown on load at a phone-width window). Abby, 2026-11-15.
- **Dialogs that open on some loads only:** the walk confirms a trap on
  a second load ([solutions](solutions/trap-seen-once.md)), but a
  check's own replay can still meet such a dialog. A check that
  verifies where focus arrived goes to NEEDS REVIEW; one that does not
  may read the dialog. Not measured.
- **Words in English only:** 4.B's timing words and 5.H's consequence
  words. No match is PASS in 4.B and DOES NOT APPLY in 5.H, so a page in
  another language can pass (M-03, E-09; step 16). 4.B matches "press
  twice" but not "press Enter twice". Known over-match in
  5.H and the "checked" words: "order" in "tab order" or "in order to".
- **Browsers:** results are for the Chromium the report records.
  Firefox needs its own focus reader (no CDP) and every fixture rerun;
  not planned. CI runs headless Chromium; headed Chrome on Windows is
  checked by hand.
- **A recording freezes network responses, not randomness or time.**
- **The test browser bypasses the page's Content-Security-Policy** so
  that ANDI can run (`BYPASS_CSP`, on by default; the report records it).

## 2.A to 2.D and 3.A: what plays, moves and flashes

- **3.A on svs.gsfc.nasa.gov/5340 says NOT TESTED; the key says DOES NOT
  APPLY** (#142, #151). A dialog's entrance (a 150 ms fade and slide)
  moves lines of text past each other in the first 0.4 s, and the flash
  analysis counts that as 7.5 flashes a second over 49,120 px. Before 3.A
  1.5.0 the outcome changed from run to run (NOT TESTED, DOES NOT APPLY or
  NEEDS REVIEW, Chrome 153 and 159 alike): DOES NOT APPLY whenever Chrome
  sent the screen recording no frames during it (#151, f08: about one run
  in three, with or without load). Since 1.5.0 the entrance is read as it
  starts and measured frame by frame: NOT TESTED in 4 runs of 4 (gate
  2026-12-11-151). Whether sliding text should count as flashing is open.
- **The watch is 6.5 s.** What starts later is DOES NOT APPLY in 2.A,
  2.B and 3.A (2.C says NEEDS REVIEW); a blink 2.5 times a second can be
  missed; flashing below the first screen that is not an image is not
  measured (N-02 to N-09, W-02, W-09; part J).
- **2.B misses two kinds of motion:** text that blinks by `visibility`
  is filed as updating, never as moving (N-03); and a pair of frames in
  which more than half the screen changed is set aside as a page-wide
  change, so motion that fills most of the screen is not seen (W-07).
  Both give DOES NOT APPLY.
- **2.C's scrolled watch scrolls to the first element only,** so a
  counter that starts when the second of several elements scrolls into
  view gives DOES NOT APPLY (N-07).
- **Images** (2.B 1.5.0, 3.A 1.4.0): up to 300 per page are read, lazy
  ones after a scroll. One the recording lacks, an animated one only the
  scroll found, or one whose frames at the size shown exceed 100 MB
  keeps 2.B and 3.A at NEEDS REVIEW (guard CN or 3.A's A3).
- **2.C's clock check** (2.C 1.2.0, 2.D 1.3.0) clears a timer longer
  than the watch only when one more load sets it again, runs the page's
  clock past it and sees nothing change (five screenshots of the first
  screen, the whole page's text, elements and image sources, a count of
  every change, what is playing). A page with a canvas keeps the timer
  as a sign; a timer longer than a day, or one that asks the server for
  data, keeps the page NEEDS REVIEW.
- **A working mechanism** (a pause button, a key) is NEEDS REVIEW (E3),
  never PASS, until ER 3's shortlist is built (6.A, 7.A, 7.E, 12.D,
  13.A, 13.B, 13.C, 18.A). 2.C J1's wording when the mechanism is page
  text naming a key.
- **Real YouTube and Vimeo embeds** are NEEDS REVIEW in 2.A (A2), 2.B
  (A1) and 3.A. 2.A: audio that does not play from the recording is
  NEEDS REVIEW.
- **3.A:** CSS background animated images are not decoded (only
  `<img>`); H.264 video cannot be decoded in Chromium (NEEDS REVIEW).
  Flashing only the screen recording can see (a CSS background animated
  image, a canvas drawn off the page's timers) is missed when Chrome
  sends the recording no frames during it, and gives DOES NOT APPLY
  (#151); a recording that did not run at all is NEEDS REVIEW (A3). No
  held-out pages with flashing exist. Optional: the IRIS cross-check
  ([research](research/2026-11-03-3a-flashing.md), section 7).

## 4.A to 4.F: keyboard and focus

- **4.C, error states:** a form that sends to the server and gets a new
  page back (its answer, perhaps with the error) is never walked: the
  recording does not hold the answer, since the tool never sends a form
  to the live site, so a trap there is not found; that page is tested as
  a page of its own. An application that draws its results or error at
  another address without loading a page is walked from there (step
  35e, [#134](https://github.com/abbybowman/tobi508/issues/134)).
- **Radio groups:** a group is one element that takes focus, since Tab
  lands on one radio of it; the walk does not visit a group's radios
  one by one (arrow keys are not walked), so how the others look on
  focus is not read (step 6d). 4.A presses the arrow keys from the
  group's stop and counts a radio as reached only when focus lands on it
  (1.19.0, [#136](https://github.com/abbybowman/tobi508/issues/136));
  it was asking whether "Last Month" in round 1's search filters "works
  with a mouse but cannot be reached". At most `ARROW_MAX` (5) widgets
  and radio groups a page are probed; past that, NEEDS REVIEW.
  A group whose change makes the page leave is counted reached when one
  ArrowDown and one ArrowUp each select another radio of it (1.20.0, Abby,
  option 1): a page that blocks only the radio buttons between is passed.
- **4.A:** a native button or link is executed only when it, or an
  element round it below `body`, listens for keys (1.16.0, step 28,
  [#136](https://github.com/abbybowman/tobi508/issues/136)): one whose
  Enter is cancelled by a listener on `body` or `document` is not seen.
  A key whose effect differs from the click's in a way the changed region
  cannot tell (both change the same part of the page differently) passes
  M8; a click that does nothing in a replay but something live leaves
  the control at M8r (NEEDS REVIEW). The hedge check reads words, so an
  answer that is sure but uses one ("likely") goes to a person.
  Handlers delegated to an ancestor are not tied to the child they serve.
  Content that opens is read since 1.21.0 (#135 step 15) on a load opened
  as `reveal.py` opened it; only `reveal.py`'s triggers (at most 20) are
  read, the onward Tabs stop at the page's stops + 3 (at most 200), and
  at most 250 opened stops are hovered (`HOVER_OPENED_MAX`). When a
  pop-up that opens by itself (a timed feedback slide-in) takes focus
  during that walk, the trigger's content is not read and goes to a
  person (1.23.0; 4.F 1.19.0 does the same for its order): the tool does
  not close the pop-up and walk again, as a tester would. A key press
  whose only change is a scroll and a positioned layer's style, or its
  class set again unchanged, counts as no effect (1.21.0): a real effect
  made only that way reads as none, which can only move a cell toward
  FAIL. A key that changes text in the same part of the page as the click
  passes M8 even when it does something else (fixture F49 was moved out
  of that part to test the scroll rule). Frames and
  listeners with no visible area, and listeners on the whole page, are not
  sent to a person (1.17.0, step 32, [#136](https://github.com/abbybowman/tobi508/issues/136)): a mouse-only feature built only on a
  `document` listener is not flagged. The hover scan reaches 160 stops
  (`HOVER_MAX`, measured on the three rounds' pages; a longer page is NEEDS
  REVIEW) and costs about 0.16 s a stop, more on a heavy page (round 2's
  home page about 0.7 s). `CLICK_MAX` is not calibrated on real pages
  (`EXECUTE_MAX` and `HOVER_MAX` are). A page whose frames show content
  the tool cannot read is NEEDS REVIEW.
  A title that rewords the element's name is not essential by the
  judge's reading (1.18.0, [#136](https://github.com/abbybowman/tobi508/issues/136)):
  that rests on the judge, not a match, so a judge that misreads "same
  meaning" passes a title that adds something; runs 39 and 40 found none.
  A link named by a feed or file format ("(RSS)") whose title spells it
  out is not essential either (1.19.0, Abby 2026-11-22).
- **4.C:** traps past the cap of 60 stops have no budget of their own.
  A page whose controls a frame from another site holds can leave the
  walk short of its press limit on a slow machine (the grid's
  `frame-other` page in CI, twice: once more on #137's pull request,
  2026-11-29, passing alone locally; 12 runs under load ended normally):
  NEEDS REVIEW, not wrong. A menu whose controls the Tab key does not
  reach, or that could not be opened, is NEEDS REVIEW (as in 4.E and
  5.D).
- **4.D:** a change counts toward a PASS only when it is there with focus
  and neither just before nor just after (1.11.0, step 27, [#135](https://github.com/abbybowman/tobi508/issues/135)).
  Pictures cannot tell the next element's ring from an indicator two
  neighbours share (a card that underlines its title for both its links),
  so either goes to the judge, never straight to FAIL. A stop with no
  before picture (past 5 replays a page, or out of time) goes to the judge
  too; so do the items of a menu that closes when focus leaves it, and its
  last item's off picture shows the page under the menu, so the judge is
  often unsure there (NEEDS REVIEW). Where the page moves between 4.D's
  measure and its pictures, the judge's marked box sits off the element
  (round 2's SVS 14592) and it answers unsure. A
  link whose only sign of focus is that its box moved is NEEDS REVIEW
  unless it is shown only on focus (F-02, 4.D 1.8.0); if more than 1 in
  5 of a round's 4.D stops end there, Abby's option B: take the two
  pictures again once the page settles. The judge is often unsure on
  small focus pictures, so many cells wait for a person.
- **4.D and 4.E:** a control that blurs itself as it gets focus is FAIL
  on a plain page and inside a web component, but inside a frame from
  another site the walk never reaches it: NEEDS REVIEW (row WK). 4.C and
  4.E count a menu's controls the Tab key reaches only after other stops
  (the onward Tabs; 4.C 1.21.0, 4.E 1.11.0, #135); a menu whose controls
  no Tab reaches (one that closes when focus leaves, one the arrow keys
  enter), or that could not be opened, stays NEEDS REVIEW, and so does
  4.C when the onward Tabs loop or stick.
- **4.E:** an address change the page makes on its own soon after load
  was read as caused by focus when it landed on an early key press
  (round 3: 3 false FAILs). Step 23 moved all three (the walk now starts
  after the app has drawn and changed its address), and 1.9.0 (step 24,
  [#134](https://github.com/abbybowman/tobi508/issues/134)) makes the
  control replay wait as long after load as the original step, so a
  change that still lands on a key press is the page's own (M2, fixture
  `4e/f20`). The page stays NEEDS REVIEW: the walk left it. On round 3's
  community pages 4.E is NEEDS REVIEW for another reason: six dialogs
  that open on focus, each "unsure" for the judge (M11), and the seventh
  not confirmed before 4.E's 60 s ran out (17.5 and 22.3 s in the blind
  run; assumed, not measured: each confirmation is now a fresh load and
  draw wait to a late Tab, since the walk reaches all 76 and 91 elements).
- **4.F:** the next-column exception (1.14.0, step 33c, [#136](https://github.com/abbybowman/tobi508/issues/136)) reads boxes:
  columns that overlap or a footer laid out with floats that wrap may
  still raise S3. A menu that opens with Enter but moves by arrow keys
  only once focus is on its first item (not from the button) still raises
  S6. J1 sees the first 60 stops and the ones the signals name, not the
  rest of a long page (1.13.0). (Round 2's p02, p03 and p07,
  unsure in one rerun and a false FAIL in the next, came from elements
  placed out of line while the page scrolled, a sidebar that scrolls by
  itself and a player's new id on each load: fixed in 4.F 1.11.0.) The judge is often
  unsure, so many cells wait for a person. A tag cloud the judge called
  "independent links" (round 3's forum page, p08, a false PASS in gate
  2026-11-23-135e) now raises S7 (4.F 1.18.0): a group of at least 6 like
  items with a quarter or more of its steps jumping back up the page, and the
  rubric says such a group is not independent items. A scattered group of
  5 or fewer, or one placed by a transform S3 cannot see, is not caught. Since 1.16.0 (#135 step 15) opened
  content comes from the shared walk (every trigger `reveal.py` opens, not
  the first six); S6 is raised when Tab reaches a menu only after other
  stops (F85; round 3's SDE "All" menu, a FAIL against a Pass key, Abby's
  option a), and not when no key reaches it (4.A's). A Tab loop's move back to its
  start is no signal (1.15.0, #136), but only when the whole loop is in one
  document; a loop that crosses a frame is read move by move.

## 5.A to 5.H: forms

- **5.A to 5.C:** how often nearby text sends a field to J1 is not
  measured on real pages. 5.C's J1 counts a control's own content (a
  card button's date or time zone) as content, not a cue (5.C 1.18.0,
  #137 step 35c); a name that leaves out content that is also the only
  cue (a date shown inside a date picker's own button) is then complete.
- **5.B:** icon-only buttons are left out (pass L has no picture of
  buttons); a field whose only label is an icon button beside it is
  judged by that picture, one whose only cue is its own button's words
  by those words. A field 5.A could not decide makes 5.B NEEDS REVIEW
  when no other field is judged (A2u, 1.10.0); beside other judged
  fields it is not counted, so a PASS there is "in what 5.B judged". On a
  page with no `<form>`, controls are grouped by the page's header, navigation regions and footer (step 35a, [#134](https://github.com/abbybowman/tobi508/issues/134)); in the
  rest of the page every control is still one group, so a button there
  joins every field there. A dropdown made of a menu button (SDE home's
  "All" category, which the key judges) is never an item. The judge
  is often unsure, so many cells wait for a person. A button with no
  show/hide marker in its code is left out when a press
  shows it only shows and hides content (5.B 1.17.0; round 2's 5144):
  at most 6 buttons a page are pressed, `<input>` submit and reset
  buttons never, and one not tried is judged by its words. A drop-down
  whose only cue is a first option that is a prompt ("Choose a file
  format") is unsure, so a person decides (5.A 1.19.0). A checkbox or radio
  button the page's style hides is read from its shown label (5.A
  1.18.0, #137 step 35d); a file field drawn as a button is not. J1's
  `seen` saying an item is not in the picture holds the answer for a
  person (M5): a word match on `seen`, so an answer that says so in other
  words is not caught, and one that mentions something else not shown
  ("no error message visible") is held too. 5.A's and 5.C's J1 have no
  such check.
- **5.D:** a navigation sends the form when it is a POST or a GET to a
  form's own address carrying one of its fields (5.D 1.15.0, #137); a
  script that sends the fields somewhere else reads as navigation (the
  outcome is the same). A jump forward past a field
  after Tab-away is not detected. A field whose request the recording
  lacks (a filter that asks the server for its list) is left for a
  person (M16, 5.D 1.15.0, #137 step 35b): the replay cannot show what
  the answer would have done, so round 3's blog filters are NEEDS
  REVIEW, not PASS. Only same-host fetch and XHR requests count; one to
  another host is not read. When nothing on the page changed, a request
  the field also sends when it is left unchanged does not count (5.D
  1.17.0, #137). Usage tracking on the page's own host still leaves the
  field for a person when it is sent only on a change, or carries a time
  or a random number. A page that sends the very same request either way,
  and only then looks at the field to decide what to do with the answer,
  is not caught. A results panel (a frame) that a
  drop-down's choice loads is read as content; the recording rarely holds
  that page, so the field is then left for a person (M16; round 1's
  spot-the-station). "The same field drawn again" is a field of the same kind and
  name in the same frame, with the field that was left gone from the
  page. When other fields share that name (a quantity box in each row), its
  place in the page tells them apart, so a redraw that moves the same
  field elsewhere reads as a move. Focus on whatever field now stands in
  the place of the one filled in reads as no move, whatever its name:
  when ticking an item removes its row and focus goes to the next row's
  field, only the change of content is judged, and a list that fills up
  again can then PASS (in a list that only gets shorter, a later field
  is no longer reached and the page does not PASS). A page that only hides the old field reads as a move to another
  field. Focus lost to the page
  after a redraw is left for a person when J2 says content only (M17;
  round 2's SVS filters). `FIELD_MAX` (40) and
  `FIELD_SECONDS` (1.1 s) are not calibrated on real pages. Fields
  inside a menu or section that opens are filled (pass FO, 5.D 1.13.0,
  #135); what 4.C's walk did not reach there still leaves it NEEDS
  REVIEW (guard RC), options of a custom drop-down too (round 3's SDE
  "All" list, Abby 2026-11-23). A field the Tab key reaches in opened
  content only past the content's end is not filled. Round 3 has no
  field inside opened content, so pass FO is shown on fixtures only
  (f25 to f28).
  Focus the page moves by itself (a pop-up on a timer, round 1's
  Artemis III) is told from the field's by who made the `focus()` call
  (5.D 1.16.0, #167; `cause.py`). A fill the page interrupts is done once
  more on a fresh load; a pop-up that opens on every load leaves the
  field NEEDS REVIEW (M18), and a pop-up shown on one load in ten seldom
  hits the refill too. What cannot be traced is "not known": code that
  resumes after `await`, a poll (an interval, or a timer that re-arms
  itself), a page event that fires after typing began, server replies
  and frames. Into a new pop-up or panel that is NEEDS REVIEW (M19);
  elsewhere today's rows read it, so a FAIL is kept. A page timer set
  at load that reacts to typing through a value the field's handler set,
  without reading the field and without re-arming itself before typing
  began (a poll whose first tick falls inside the fill), would read as
  the page's own: assumed rare, not seen on any round. Focus that moves
  with no call (an element removed, `autofocus`) is not known. 4.E's
  dialogs that open on focus do not use `cause.py` yet.
- **5.F and 5.G:** the browser's own error messages are judged by their
  words, as the browser the test ran in shows them (5.F 1.18.0, 5.G
  1.13.0, #137): Chromium's are read; another browser or version can word
  them otherwise, and only a run in it reads those. The browser shows one
  field's message at a time, so only the first field in error of each
  attempt gets one. A site search with filters beside its box is DOES NOT
  APPLY only when the page marks the form as a search (round 3's blog
  filters, posting to `/blog`, stay NEEDS REVIEW). Text
  with no word (two letters in a row) is not a message (5.F 1.14.0, 5.G
  1.12.0), so a one-character message in Chinese or Japanese is left
  for a person. `time`, `datetime-local`, `month` and `week` fields are
  left as loaded in attempt 2. Error handling done on the server cannot
  be replayed from a recording: a form that is sent is NEEDS REVIEW, as
  is a change that cannot be read as an error.
- **5.A:** a picture drawn inside a field (its background, or an image
  over its box) sends the field to J1 (5.A 1.18.0, #137 step 29); a
  picture beside the field but outside its box is read as a nearby
  picture, as before. A button that opens one field is not counted as its
  label (no page has needed it yet; Abby, 2026-11-29).
- **5.F and 5.G:** a form that is only a button is DOES NOT APPLY: it has
  no field to fill in wrong (checked 2026-12-23, #137). 5.H reads such a
  form and leaves one with a consequence word ("Delete my account") to J1
  (M-02, fixture `delete-button-form`).
- **5.H** reads hidden forms for applicability only (5.H 1.9.0): one
  that J1 finds consequential and multi-step stays NEEDS REVIEW (it is
  never submitted); a hidden field inside a frame is not read. Since
  1.10.0 the page's own text is read with the hidden forms when pass E
  takes no form.

## 9.A to 9.C: the same site's other pages

- **Parts of a site** (9.A 1.10.0, 9.B 1.10.0, 9.C 1.13.0, #138): an
  other page sharing fewer than 2 navigation components with the tested
  page (a microsite against the main site) is left out, but only while a
  page of the tested page's own part is given. With only such pages given,
  they are compared as before (9.B: NEEDS REVIEW on one shared item). A
  page whose whole menu was renamed may share too little and be left out,
  so 9.C would not see the renaming; set low (2) to keep that rare.

- **9.B** compares navigation outside the main content, and since 1.11.0
  (#138) a navigation region or breadcrumb trail inside it; other links
  inside `main` (a row of links in no region) are still left out as
  content. With one matched component it says NEEDS REVIEW, where
  there is no order to get wrong. Two lists whose comparison table
  passes 6 million cells pair in order, not by alignment (1.7.0), so an
  extra copy of a link could still read as a swap there (not seen on
  any round's pages).
- **9.C** compares less than the TT text covers (read, not run): links
  pair by address only inside the header, menus, search and footer, and
  otherwise by `id`, an equal name or a place outside the main content.
  Since 1.14.0 (step 19b, [#138](https://github.com/abbybowman/tobi508/issues/138))
  buttons and fields in the pages' own content also pair by their first
  word and by their place, and the judge says whether they do the same
  thing. Links in the content still pair only by `id` or an equal name
  (they are prose and tags there), and no control pairs by its picture
  (ANDI's read keeps no image address), so two content links or two icons
  that do the same thing under different names can still go uncompared.
  Pictures that are not controls are not compared (the PDF's how-to is
  ANDI's focusable elements).
- **9.A to 9.C and 19.A:** an other page that cannot be read in full, or
  that is the tested page again, is left out and named, and the test
  decides on the rest (step 26; Abby, 2026-11-20: one usable other page
  is enough). With fewer pages, less is seen to repeat: 9.A's DOES NOT
  APPLY rests on the pages that loaded. An other page that draws itself
  after loading is read twice and left out when the reads share less than 90% of their texts (#134's
  rerun: one read of round 3's community home page lacked part of its
  header, and 9.A said DOES NOT APPLY on the forum where the key fails).
  Two reads that agree but are both incomplete are not caught; 9.C's own
  ANDI read of the other pages is not read twice. 9.B's region match and 9.C's
  same-place pairing are not calibrated on real templates. A page with
  more than 5,000 items is NEEDS REVIEW.

## 19.A: more than one way

- **The site search depends on where the tool runs:** where the results
  page cannot load its scripts, or the container cannot reach the site,
  the search is "not verified" and 19.A stays NEEDS REVIEW where a
  search that loaded would decide (round 2, steps 6h and 9b). A rerun
  served from the freeze has no search at all. A page whose other pages
  have closed menus the tool did not open, and a link to the page under
  another address whose content changes on every load, are NEEDS REVIEW
  too.
- **Breadcrumbs** are a way of their own (19.A 1.18.0, Abby's keys):
  a trail is found by its region's or list's name ("breadcrumb"), or its
  list's class or id. A trail marked some other way (links with ">"
  between them and no such name) counts as navigation or a content link,
  so a page found only by the menus and such a trail stays one way.
- **A blocked analytics tag** no longer holds the search (19.A 1.21.0):
  a script that failed counts only when it could draw the results. On
  science.data.nasa.gov `script.crazyegg.com/…/2090.js` fails in every
  run: its Cloudflare answers the `HeadlessChrome` user agent with a 403
  HTML page, which Chromium's ORB refuses (#138). A results page drawn
  by a script from another host that loads `async` and still shows some
  results is read as it stands.
- **Applications** (19.A 1.21.0, row W10): when the tested page draws
  itself by script after loading and fewer than two ways are found, 19.A
  says NEEDS REVIEW, never FAIL: such sites often open their pages from
  elements that are not links (round 3's forum opens each post from a
  card with no address), so the tool cannot follow them.
- **Content links on pages nobody names** are found only through the
  site's own search (19.A 1.21.0: the pages a search lists, 5 a run). A
  page linked only from a page the search does not list, and not given,
  can still FAIL where a tester's web search finds the link.

## Not limits: kept here until they have a home

- **Fixtures to write:** a late-refocus fixture for 4.C (refocus 600 ms
  after blur, no DOM change) once the xfail in `tests/test_traverse.py`
  is settled; rows no fixture triggers (9.A M2, M6 and the 8-candidate
  cap; 9.B N1, N5; 9.C C2, C5; a page or ANDI that cannot be read; an
  other page that redirects off the host). **⚑ Check:** "run 4.C's f19
  (cross-origin frame), f24 (open shadow root) and f32 (two traps) for
  4.D, and f32 for 4.F" was listed too; the grid of hard pages (step 7)
  may cover the first two.
- **A question for Abby:** a `role="alert"` added together with its
  error text is not counted as a notice (5.F M7 FAIL), though 5.F's
  Terms say "present before the attempt or added with the text".

## Removed on 2026-11-17

- "A walk that stops at a trap, or runs out of time, can still PASS in
  5.D, 5.F and 4.C (H-03, M-05, E-07)": the review marks all three fixed
  (5.D in part B, 5.F to 5.H in step 6b, 4.C's E-07 in part A), and step
  6d's coverage check holds the rest.
- "19.A's site search on real .gov sites" as a calibration to-do: done
  in steps 6h and 9b (the search runs where the site lets it; above).
