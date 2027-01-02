# Known limits, per test

What TOBI gets wrong or can't decide today. Read it before relying on a PASS, and before testing a page by hand.

Each section has two tables:

- **Could be wrong.** TOBI gives the result shown and does not warn you. A wrong PASS or DOES NOT APPLY that has been seen on a page is also in the README's [Known wrong outcomes](../README.md#known-wrong-outcomes).
- **Left for a person.** TOBI says NEEDS REVIEW and why, so nothing is hidden. The table says what to check.

"Test page" means a page built to try it. "None recorded" means the code allows it, but no page has shown it.

**Changing this file:** one limit per row, in 50 words or fewer, with no version or step numbers. Add a row only if it was seen on a page or can give a wrong result. How a check works belongs in its [spec](../specs/rules/), and work to do belongs in an issue. A fix deletes its row in the same commit. `tests/test_known_limits.py` checks the format and that the README agrees.

## Every test

- **Results belong to one browser version.** Chrome changes behavior the tests read, so compare two runs only on the same version; every report records it. Firefox is not supported.
- **TOBI tests a recording.** It freezes what the site sent, not randomness or time, and nothing typed or pressed reaches the live site.
- **The page's Content-Security-Policy is bypassed** so that ANDI can run (`BYPASS_CSP`; the report records it).
- **Script errors on the page are not reported.** A feature that is broken for visitors is tested as broken.

**Could be wrong**

| Tests | Result | When | Seen on |
| --- | --- | --- | --- |
| Any; tried on 4.C to 4.E, 5.A, 5.D and 5.F to 5.H | PASS or DOES NOT APPLY | The page looks finished, then draws a form or controls many seconds later (14 s on the page tried) | Test page |
| 4.D, 4.E, 5.D, 5.G, 5.H | PASS or DOES NOT APPLY | The page is still drawing itself when TOBI's 10 s wait ends. The other keyboard and form tests catch this | None recorded |
| 4.A, 4.C, 4.D, 4.E, 4.F | PASS | A plain button, with nothing in its code to say it opens something, shows links or text. TOBI does not look at what it shows: a keyboard trap there passed 4.C | Test page |
| 5.A to 5.H | PASS or DOES NOT APPLY | A field appears only after typing a particular value, hovering, waiting more than 15 s or leaving the page (accepted as rare) | None recorded |
| 4.C, 4.E, 4.F, 5.D | PASS or FAIL | A dialog opens on some loads only, and one check reads the dialog in place of the page | Round 1's "Was this page helpful?" popup, on an overloaded machine |

**Left for a person**

| Tests | When | What to check | Seen on |
| --- | --- | --- | --- |
| 4.A to 4.F, 5.D, 5.F to 5.H | The page loads code only when it is used, and the recording lacks it | The test, on the live page | Round 3's community pages |
| 5.A to 5.D, 5.F to 5.H | A frame's address changes on every load (reCAPTCHA, a sign-in frame), so it is not in the recording | The fields inside the frame | Round 3's community pages |
| 5.A to 5.H | A hidden form, such as a mobile copy or a popup, that TOBI could not show, or a page with more than 40 things to open | Whether anyone can reach the form; if so, test it | None recorded |

## 2.A to 2.D and 3.A: what plays, moves and flashes

[#202](https://github.com/abbybowman/tobi508/issues/202) plans one longer watch, which would cover most of the first table.

**Could be wrong**

| Tests | Result | When | Seen on |
| --- | --- | --- | --- |
| 2.A, 2.B, 3.A | DOES NOT APPLY | Sound, motion or flashing starts more than 6.5 s after the page loads | Test page |
| 2.B | DOES NOT APPLY | Text blinks by switching `visibility` on and off (2.C still catches it) | Test page |
| 2.B | DOES NOT APPLY | Something blinks about 2.5 times a second | Test page |
| 2.B | DOES NOT APPLY | Motion fills more than half of the screen | Test page |
| 2.C | DOES NOT APPLY | A counter starts only when scrolled into view, and it is not the first one on the page | Test page |
| 3.A | DOES NOT APPLY | Something below the first screen flashes, and it is not an image | Test page |
| 3.A | DOES NOT APPLY | A CSS background image or a canvas flashes, and Chrome sends the screen recording no frames during it | Test page |
| 3.A | NOT TESTED | A dialog slides in and its moving text is counted as flashing; the key says DOES NOT APPLY | Round 2's SVS 5340 |

**Left for a person**

| Tests | When | What to check | Seen on |
| --- | --- | --- | --- |
| 2.A to 2.C | The page has a pause button or key that works | That the control itself is accessible; TOBI never gives PASS here | None recorded |
| 2.A, 2.B, 3.A | A YouTube or Vimeo video is embedded | Play it on the live page | Real embeds |
| 3.A | A video is in H.264 format, which TOBI's browser cannot play | Watch the video for flashing | None recorded |
| 2.B, 3.A | An image is missing from the recording, or never shown during the watch | Whether that image is animated | nasa.gov/careers |
| 2.C, 2.D | A timer asks the server for data, runs longer than a day, or is on a page with a canvas | Watch the page for updates | Round 1's Spot the Station |
| 2.C, 2.D | A large image is drawn late and looks like an update ([#213](https://github.com/abbybowman/tobi508/issues/213)) | Whether anything on the page updates by itself | nasa.gov/missions |

## 4.A to 4.F: keyboard and focus

**Could be wrong**

| Tests | Result | When | Seen on |
| --- | --- | --- | --- |
| 4.A | PASS | A button does nothing on Enter or Space, because code on the whole page (`body` or `document`) blocks the key | Test page |
| 4.A | PASS | Something works only by mouse, its click is handled by code on the whole page, and it has no hand cursor | Test page |
| 4.A | PASS | A key and a click change the same part of the page in different ways | Test page |
| 4.A | PASS | In a radio group that leaves the page on change, only the buttons in the middle cannot be reached | None recorded |
| 4.A | PASS | A tooltip adds something the element's name lacks, and the judge reads the two as the same | None recorded |
| 4.A | FAIL | All a key press does is scroll the page or move a floating layer, which TOBI reads as nothing | None recorded |
| 4.B | PASS | Timing instructions are not in English, or say "press Enter twice" ([#199](https://github.com/abbybowman/tobi508/issues/199)) | Test page |
| 4.C | PASS | A form is sent to the server, and the page that comes back has a trap. Test that page as its own page | None recorded |
| 4.D | FAIL | The OVERVIEW tab looks the same with and without focus; the key passes it ([#208](https://github.com/abbybowman/tobi508/issues/208)) | Round 2's SVS 5340 |
| 4.F | FAIL | Tab reaches an open menu only after other stops. TOBI fails this on purpose; the key passed it | Round 3's SDE "All" menu |
| 4.F | PASS | A group of 5 or fewer similar items is reached in a scattered order | None recorded |
| 4.F | PASS | The order goes wrong after the first 60 stops in a way TOBI's own signals miss | None recorded |

**Left for a person**

| Tests | When | What to check | Seen on |
| --- | --- | --- | --- |
| 4.A, 4.B, 4.F | A keyboard trap stops the walk ([#198](https://github.com/abbybowman/tobi508/issues/198)) | Everything after the trap | Round 2's SVS 5340 |
| 4.D, 4.E | A keyboard trap stops the walk ([#197](https://github.com/abbybowman/tobi508/issues/197)) | Everything after the trap | Round 2's SVS 5340 |
| 4.C to 4.E | Tab does not reach what a menu opened, or the menu could not be opened | Open it and go through it by keyboard | Round 3's SDE "All" menu |
| 4.A, 4.F | A popup that opens by itself takes focus while TOBI reads a menu | Close the popup, then go through the menu | Round 1's "Was this page helpful?" popup |
| 4.A | A click does nothing in the recording but works on the live page | Try the control by mouse and by keyboard | None recorded |
| 4.A | The page has more than 160 stops, or more than 5 radio groups and arrow-key widgets | The stops or groups TOBI did not try | None recorded |
| 4.D | The focus mark is small, or the picture is of an element that moved | Tab to it and look | Round 2's SVS 14592 |
| 4.D | The only sign of focus is that the element moved | Whether the move is easy to see | None recorded |
| 4.D, 4.E | A control in another site's frame drops focus as soon as it gets it | Tab into the frame | None recorded |
| 4.E | Many dialogs open on focus, and time runs out before each is confirmed | Whether each dialog is unexpected | Round 3's community pages |
| 4.F | The judge is unsure whether the order still makes sense, often on long pages and in columns | Tab through the page | Rounds 1 to 3 |

## 5.A to 5.H: forms

**Could be wrong**

| Tests | Result | When | Seen on |
| --- | --- | --- | --- |
| 5.B | PASS | One field could not be decided, but the others passed. The PASS covers only the others | None recorded |
| 5.B | PASS | A dropdown is made from a menu button; it is never judged | Round 3's SDE "All" menu |
| 5.B | PASS or FAIL | A page has no `<form>`, so the fields and buttons in its main content are judged as one group | None recorded |
| 5.A, 5.C | PASS | The judge says a field is not in its picture but still answers. Only 5.B holds such an answer | None recorded |
| 5.A to 5.C | DOES NOT APPLY | The only fields are inside a closed web component, which TOBI cannot read | Test page |
| 5.C | PASS | A control's name leaves out something only its own content shows, such as the date inside a date picker's button | None recorded |
| 5.D | PASS | Ticking an item removes it, the list fills up again, and focus lands on a different item | Test page |
| 5.D | PASS | Leaving a field skips over the next field | None recorded |
| 5.D | PASS | Changing a field asks another website for something, the recording lacks the answer, and nothing shows | None recorded |
| 5.D | PASS | A field sends the same request whether or not it was changed, and what the page does with the answer depends on the field | None recorded |
| 5.D | FAIL | A field is drawn again somewhere else on the page, or hidden and replaced by a copy, and focus goes to the new one | None recorded |
| 5.F | FAIL | The error is announced by a `role="alert"` added to the page together with its text. The spec says two different things about this | Test page |
| 5.H | DOES NOT APPLY | A payment or other serious form is not in English ([#199](https://github.com/abbybowman/tobi508/issues/199)) | Test page |
| 5.H | DOES NOT APPLY | A serious form is hidden inside a frame | None recorded |

**Left for a person**

| Tests | When | What to check | Seen on |
| --- | --- | --- | --- |
| 5.A to 5.D | The page has an editable text area that is not a form field | Its label, and what typing in it does | None recorded |
| 5.A, 5.B | A dropdown's only label is a first option such as "Choose a file format" | Whether the purpose is clear once something is chosen | Test page |
| 5.D | Changing a field asks the page's own site for something the recording lacks (a filter, a results panel, usage tracking) | Change it on the live page and see what happens | Round 1's Spot the Station, round 3's blog |
| 5.D | The page redraws and focus is lost | Whether a keyboard user loses their place | Round 2's SVS home |
| 5.D | A popup takes focus on every load, or TOBI cannot tell whether the field or the page opened it | Close it, fill in the field and see whether focus moves | Test page |
| 5.D | A field or option is inside a menu or section that the Tab key did not reach | Open it and fill it in by hand | Round 3's SDE "All" menu |
| 5.D | The page has more than 40 fields and the time limit is on | The fields after the first 40 | None recorded |
| 5.F, 5.G | The form is sent to its server, which does the checking | Send it with mistakes on the live site, if that is safe | None recorded |
| 5.F, 5.G | A site search has filters, and its code does not mark it as a search | Whether any entry can be wrong | Round 3's blog |
| 5.H | The word "order" appears in another sense, such as "tab order" | Whether the form does anything serious | Test page |
| 5.H | A serious form with several steps is hidden when the page loads | Whether it can be checked before it is sent | None recorded |

## 9.A to 9.C: the same site's other pages

**Could be wrong**

| Tests | Result | When | Seen on |
| --- | --- | --- | --- |
| 9.A | DOES NOT APPLY | Some of the other pages could not be read, or were read twice with the same parts missing, so less is seen to repeat | None recorded |
| 9.B | PASS | Links in the main content, outside any menu, are in a different order | None recorded |
| 9.C | PASS | Links in the pages' own content go to the same address under different names, and are in running text or built differently (a picture on one page, a title on the other) | Test page |
| 9.C | PASS | A link in the content does the same job on each page ("Next story" / "Keep reading") but goes to another address under another name, and neither the code nor a page number says it is the next page | Test page |
| 9.C | PASS | A button has the same name and code on both pages but does something else on one of them, which another button there does under another name | None recorded |
| 9.C | PASS or FAIL | A control's code says that it opens or copies something, but using it does something else or nothing; 9.C reads the code and clicks only to confirm a difference in names | None recorded |
| 9.C | PASS | A button under different names stands on fewer than three cards of one of the pages, and the judge takes the cards' subjects for different kinds of thing | None recorded |
| 9.C | PASS | The only controls the pages share have the same name but do different things, so the test should not apply | None recorded |
| 9.C | PASS | A page's whole menu was renamed, so it looks like another part of the site and is left out | None recorded |
| 9.C | PASS | Pictures that are not controls are named differently from page to page | None recorded |

**Left for a person**

| Tests | When | What to check | Seen on |
| --- | --- | --- | --- |
| 9.B | The pages share only one menu item, so there is no order to compare | The pages' menus, side by side | None recorded |
| 9.C | A button shows no result when it is clicked on the recording, and the other page has a button that could be the same one | What each does; if it is the same thing, both need the same name | Test page |

## 19.A: more than one way

**Could be wrong**

| Tests | Result | When | Seen on |
| --- | --- | --- | --- |
| 19.A | FAIL | The page is linked only from a page that nobody named and the site's search does not list | None recorded |
| 19.A | FAIL | A breadcrumb trail is not marked as one in the code, so it is not counted as a second way | None recorded |

**Left for a person**

| Tests | When | What to check | Seen on |
| --- | --- | --- | --- |
| 19.A | The site's search did not load where TOBI runs, or the run uses a frozen copy | Search the live site for the page | Round 2 |
| 19.A | A script draws the page, and fewer than two ways were found | Other ways to the page, such as cards that open it | Round 3's forum |
| 19.A | The page has a second address, such as `index.html` | Whether links to either address count | Round 2's CILab |
