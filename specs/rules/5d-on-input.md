---
tt_test: 5.D
tt_name: 3.2.2-on-input
spec_version: 1.18.0
guards: unrecorded-code, reveal, reveal-walk
count: fields, fields_hidden, contenteditable, frames_missing
source: DHS Section 508 Conformance Test Process for Web (Trusted Tester) v5.1.3, April 2024
---

# Rules spec: Test 5.D (3.2.2-on-input)

The tool gives each page one 5.D outcome: PASS, FAIL, DOES NOT APPLY or NEEDS REVIEW. It never emits NOT TESTED: the PDF allows NOT TESTED only where a test names it (p. 6), and 5.D does not.

**Citations.** Printed page numbers of TT 5.1.3 ([specs/sources/](../sources/README.md); text also in `tt://5.1.3/tests/5.D`). HtT = How to Test step; ER = Evaluate Results item. Forms Identify Content is on p. 25: identify the form elements (ANDI: focusable elements), exclude disabled elements, DOES NOT APPLY to 5.A–5.H if there are none. 5.D is on p. 27: navigate to each form element with the keyboard (HtT 1), complete it, "e.g., select the radio button or check box, type information into the text box, select an item from the drop down" (HtT 2), tab away and decide whether an unexpected change of context happened (HtT 3); changes of context are changes of user agent, viewport, focus, or content that changes the meaning of the page (HtT 4); not unexpected if the user is notified beforehand or the control is clearly intended to change context (HtT 4.a); PASS if changing a value does not initiate an unexpected change of context (ER 1). Note: a text field may need focus moved away to fire its input event.

**Other sources.** [Understanding 3.2.2](https://www.w3.org/WAI/WCAG22/Understanding/on-input.html) and the definition of *change of context* ("a change of content is not always a change of context"; "activating a link or a button does not" change a setting); [G13](https://www.w3.org/WAI/WCAG22/Techniques/general/G13) (the notice precedes the control in reading order); failures [F36](https://www.w3.org/WAI/WCAG22/Techniques/failures/F36) (a form submitted when its last field is given a value or left) and [F37](https://www.w3.org/WAI/WCAG22/Techniques/failures/F37) (a radio, checkbox or select opening a new window); the ICT Testing Baseline 3.1 test [10.C-OnInput](https://ictbaseline.access-board.gov/web-baselines/10Forms/) ("Enter data in all form fields, and exit (tab out of) the field") and its Baseline Alignment cases TC10.C. No ACT rule covers 3.2.2, and DHS publishes no ACT results for it. These inform rules and fixtures; the PDF stays the authority.

**Terms.** *Stop*, passes P1 and P2, stop identity, the settle rule and replays to a stop are defined in [4c-no-keyboard-trap.md](4c-no-keyboard-trap.md) (Terms, section 2). An *effect* (navigation, frame navigation, new page, dialog, focus change, DOM change) is defined in [4a-keyboard-access.md](4a-keyboard-access.md) (Terms). A *field* is a stop that is a text field (`input` of a text-entry type, `textarea`, role textbox, searchbox or combobox), a select (`select`, role listbox when it is a single control), a checkbox or switch, a radio button, a date or time input, or a custom widget with a value (role slider or spinbutton), and is not disabled or read-only. Chrome focuses a date input's parts (month, day, year, picker button) one by one, inside the input's own shadow root; they are one field, read through the input (V3). Radio buttons with the same `name` in the same form (or the same role radiogroup) are one field. A field's *own widget* is the field, the elements it names in `aria-controls`, `aria-owns`, `list`, `aria-describedby` and `aria-errormessage`, and for a radio group its other buttons. A *change of context* is one of: the top URL changes (ignoring the fragment) or the page reloads; the frame that holds the field, or one around it, goes to another page; a new page or window opens; a form is submitted (a `submit` event, or a form submission request, whether or not the recording can answer it); focus goes somewhere other than the expected stop (section 3). An *unanswered request* is a fetch or XHR request to the tested page's own host that the page sent while a field was completed or left and that failed: a replay answers only what the recording holds and aborts the rest, so the page never got the answer it asked for (round 3's blog filters: the site showed its error banner). The page of a panel (below) that did not load counts too, also when the panel showed the browser's error page before. An unanswered request is *sent anyway* when the field sends it without being changed: on a fresh load (section 2, the untouched field), staying on the field and tabbing away sends the same request, with the same method, address, headers and body, at least as many times (the site's own log of what was visited). A request that carries a time or a random number never matches, and neither does one whose body cannot be read. A *panel* is a frame that does not hold the field and that goes to another page while the field stays in the page (a drop-down whose choice shows its results in a frame below it; round 1's spot-the-station, key Pass): a change of content, not of context ("a change of content is not always a change of context", Understanding 3.2.2; [SCR19](https://www.w3.org/WAI/WCAG22/Techniques/client-side-script/SCR19), a drop-down whose choice fills the next one, "will not cause a change of context"). *Who moved focus*: on pass F's loads a script the tool adds before the page's own (`cause.py`, on 5.D's loads only) notes, for each call that moves focus during an action (`focus()`, a dialog's `show()` or `showModal()`), where the code that made it started. *The page*: work the page scheduled before the action began (a timer, an animation frame, a promise or a listener for a page event set while it loaded, and anything those started), with no key press behind it, that read no field's value after the action began. *The action*: a handler of a key press, input, change, focus change or click the action made, or anything such a handler started (a timer, an animation frame, a promise). *Not known*: anything else (code resumed by `await`, a poll: a `setInterval` callback or a `setTimeout` one that schedules itself again (a loop started at load can react to a flag the field's handler set), a page event that fired after the action began, a reply from the server, a frame), and a page chain that read a field's value after the action began. TT asks whether changing a value "does NOT initiate an unexpected change of context" (p. 27, test condition), and WCAG 3.2.2 covers "changes in context due to changing the setting or value of a control" (Understanding 3.2.2): focus the page moves by itself is not initiated by the field. The W3C working group found a dialog that opens by itself is not a 3.2.1 failure and, after a delay, a change of context under 3.2.5 Change on Request (AAA), which TT does not test ([w3c/wcag#538](https://github.com/w3c/wcag/issues/538), 2019; the WebAIM list's 2016 thread "Opening modal window without user action" agrees). A *new layer* is a dialog (`dialog[open]`, role dialog or alertdialog, `aria-modal`) or a positioned box (fixed, sticky or absolute) holding the element focus landed on that was not shown when the action began.

**Terms for row WK.** A form field is *reached* when P1 stopped on it (not read-only, not disabled; a radio group once; P2's stops are not read by this test, since its fields come from P1). The *fields to reach* are the form fields the page has when P1 ended (`PassResult.form_fields_end`: rendered, not disabled, not read-only; a radio group once). A pass that ended in a trap, a loop, a cap or out of time matters here only through what is left unreached. The sentence is built by `walk.field_coverage`, for example: "The keyboard reached 1 of the 2 form fields on this page, so 1 was not checked. Tab got stuck at "Search" (textbox)." It names only what ran.

## 1. Applicability

| # | Evidence | Outcome | Source |
| --- | --- | --- | --- |
| A1 | No P1, P2 or P8 stop is a field (P8: pass FO's opened fields), and the DOM inventory counts no form fields | DOES NOT APPLY | p. 25 Identify Content; p. 27 Applicability |
| A2 | No stop is a field, but the inventory counts form fields | NEEDS REVIEW (fields the keyboard does not reach are 4.A's matter; the walk or inventory may be at fault) | Spec rule |
| A3 | At least one stop is a field | Applies; go to section 3 | p. 27 Applicability |


**Row WL: a page that drew itself after the walk began** (moves PASS, DOES NOT APPLY and FAIL only toward NEEDS REVIEW). The walk's elements are counted again when P2 ends, no sooner than 3 s after its load (`walk.COUNT_AFTER_S`; 4.C section 2), and the *count after the walk* is the largest of the counts at the start and at each pass's end (`KeyboardWalk.inventory_after`, `fields_after`). Round 3's community pages (an application drawn after load) had 1 element when the walk began and 76 and 90 later. A1's "the DOM inventory counts no form fields" is the count after the walk: a page that draws its fields after the walk began is A2 (NEEDS REVIEW), never A1. **Narrowed:** "the page drew itself after the walk began" needs the count after the walk to be more than twice the count when the walk began (as 4.C's sign of a page that grew), or, for form fields, no field when it began and some after; only then do coverage rows count against the later count. Round 2's home page counted 145 elements, then 146 (one late link): that is not a page drawn late, and its 4.C and 4.E keep their outcomes.

## 2. Evidence to collect

**From the shared keyboard walk** (`walk.py`): P1's stops in order, each with its field kind, and each pass's end. Fields are found from real Tab stops, not ANDI, as in 4.A: they include frames and shadow roots, and the inventory is the cross-check. No walk extras.

**Fill pass F** (5.D's own; HtT 1–3, and the Baseline's "Enter data in all form fields, and exit (tab out of) the field", as F36's procedure: enter data in every field from the top, then the last, and exit it). One replay to the first field (4.C spec section 2), then, for each field in P1 order:

1. Arrive: press Tab until focus is on the field; presses the walk saw quiet are quick, except the one that lands on the field (4.C spec section 2, replays). A field revealed by an earlier field (not in P1) that focus reaches on the way is completed too, in turn.
2. Read the field (kind, type, `inputmode`, `maxlength`, form, `name`, value or checked state, its own widget) and the page text that precedes it in reading order back to the start of its form (or the previous heading when there is no form), at most 1,500 characters.
3. Complete, observed (the shared `observe`, with submissions): the keys below. A change of context can come from the change itself (a select that moves focus, TC10.C-3-fail-3).
4. Leave, observed: press Tab, again while focus is still on the field's own widget (a date input's parts), at most 5 times. A change of context can come from leaving (blur), whatever the value (TC10.C-3-fail-1, -fail-2). Where focus landed is read twice: once after the settle rule, and again after the settle rule's 1,000 ms window (4.C's re-read after a focus event; Tab always causes one), because a handler can move focus a moment after the field is left with no change to the page for the settle rule to wait on (a timer, an asynchronous check, a re-draw). The second read counts; the evidence says which read it was (`leave_read`: `immediate` when both found focus in the same place, `after_wait` when the second found it elsewhere, with the first read in `focus_first`). The wait is skipped when leaving already submitted, navigated or opened a page.
5. Read the value or state again: it changed (completed) or not.

An instance's effects are those of steps 3 and 4 together; each records which step it came from.

**A fill the page interrupts**. Just before step 3's keys, focus must still be on the field (its own widget); when it is not, something took it while the field was read, and the keys would go elsewhere. After steps 3 and 4, who moved focus (Terms) is read. The fill is *interrupted* when focus had left the field before the keys, or when focus moved off the field and every call that moved it was the page's. An interrupted fill does not count: the field was not fully tested, so it is completed once more on a fresh load (as after a change of context: earlier fields refilled, unobserved), and that attempt is the instance's evidence. Interrupted again is M18. The rows read what the attempt that counts shows; when the action moved focus and the page then moved it again, the action's move is the one rows M6 and later read. Round 1 p06 (Artemis III; key Pass, "the search bar is the page's only field"): a "Was this page helpful?" pop-up opens 5 s after load on one load in ten (the site's own `Math.random() < 0.1`) and takes focus; on a slow run it fired while 5.D typed in the search box, and 5.D blamed the box (FAIL by M9). The refill is clean on nine loads in ten.

**The untouched field**. When nothing changed and the attempt sent unanswered requests, the field is reached once more on a fresh load (as after a change of context: earlier fields refilled, unobserved), and nothing is typed or chosen: focus stays on it as long as step 3's keys took, then leaves as in step 4. Its requests are compared with the attempt's (Terms, *sent anyway*). When the load does not reach the field, focus leaves it early, or the run is out of time, nothing is known to be sent anyway and M16 applies.

Completing a field, by kind:

| Field | Keys | Value |
| --- | --- | --- |
| Text (types text, search, password) | Select all, type the value | `Test` |
| `email` | as text | `test@example.gov` |
| `tel`, `number`, `inputmode=numeric` | as text | `12345` |
| `url` | as text | `https://example.gov` |
| `date` and other date and time inputs | type the digits in the field's order (`01152026`); Chrome moves from part to part. The value reads back in ISO form, so a date counts as rejected only when it is empty or invalid | 15 January 2026 (V3) |
| Textarea, combobox | as text | `Test` |
| Checkbox, switch | Space | — |
| Radio group | ArrowDown through every option, each press observed as step 3, then step 4 from the last option; ArrowUp first when focus starts on the last option. At most `RADIO_MAX` (10) options, the rest a note | — |
| Select | ArrowDown on the closed select (V2) | — |
| Slider, spinbutton (custom widgets) | ArrowRight, then ArrowUp if the value did not change | — |

Typed values are cut to `maxlength`. Every value used is recorded.


**When a change of context happens** (rows M4–M6), pass F continues on a fresh replay: complete every earlier field again, in order, except the fields that caused a change of context, unobserved; then resume at the next field. A form that submits only once every field is filled is then still reached. After a change of content (M7) the pass continues on the same load, so fields it revealed are completed in turn.

**Pass FO: fields in opened content**. TT asks the tester to complete each form field (p. 27 HtT 1–2), and fields inside drop-down menus and revealing content are among the form elements (p. 25 Identify Content; p. 19 Identify Content names "drop-down menus" and "revealing content"). A field in a menu, tab or section exists for the keyboard only once it is open, so P1 never meets it. 4.C's P8 ([4c-no-keyboard-trap.md](4c-no-keyboard-trap.md), section 2; `opened.py`) Tabs through what each trigger `reveal.py` opened; it also runs when 5.D is selected, with no walk extra of 5.D's. An *opened field* is a P8 stop that is a field (Terms), is in the trigger's opened content, and is not a P1 field (a radio group once; a field two triggers open is completed once, under the first). For each trigger with opened fields, in trigger order, pass F runs as above with these changes:

1. The load: a fresh load opened as `reveal.py` opened it (focus the trigger, then Enter, or a click when that is how it opened; then focus still, as P8), instead of a replay to the first field.
2. Arrive: Tab from where the opening left focus, as P8 did, until focus is on the field.
3. Where expected (section 3): the next P8 stop after the field (for a radio group, after the group); after the last opened field, the stop P8 reached next; or an element after the field and not after that stop (a field the change revealed).
4. After a change of context, or when the field cannot be reached on a load already in use (a menu that closed when the field before it was left), a fresh load opened the same way, the trigger's earlier opened fields refilled (except those that changed context), then the field. One that cannot be reached on a fresh load, or whose trigger cannot be opened again, is M1.
5. Steps to reproduce open the trigger first: 'press Enter on "Filters", then tab 2 times, type "Test", then Tab'.

A trigger whose P8 walk a pop-up the page opened by itself took over (opened.py `diverted_from`, against the region the trigger names when it names one, as 4.A does) gives no opened fields: the walk read the pop-up, not what the trigger opened. It is left for a person, "Tabbing through what opening <name> showed was taken over by a pop-up that the page opened by itself, so the form fields it shows were not filled in." (round 1 p06, where the pop-up's own survey radio was taken for a field of a header menu, M1).

Each completed opened field is an instance, with the same rows (M1–M15), questions (J1–J3) and alike-field grouping as any other. Opened fields count toward `FIELD_MAX` after P1's (no limit with `no_time_limit`); past it, or past the run limit, is G3.

**A value the page rejects.** When a typed value does not stay (the value read back differs from the value typed) or the page marks the field invalid after leaving it (`aria-invalid="true"`, or `:invalid` for a field with constraints), the field gets J3: the agent proposes a value from the field's label and nearby instructions, and the field is completed once more with it on its own replay (earlier fields refilled, as above). This catches pages whose change of context happens only on a valid value (a ZIP code that submits on 5 digits). A rejected value is still a change of the field's value: the field counts as completed either way.

**Time budget:** pass F is one load plus about two settled presses and two observes per field (more for radio groups); leaving a field reuses the noise window its completion just measured. Measured (Linux, headless, all of 4.A–4.F and 5.D): 22 s for the benefits form's 21 fields (about 1.1 s a field), 8.5 s on the agency home page; both pages finish every test within the 120 s limit (108.8 s and 107.8 s). Each change of context or J3 answer adds one replay. The whole run stays within `run_limit_s` (4.C spec section 2, Run limits): no field starts after the checks' deadline.

**Run limits.** At most `FIELD_MAX` (40) fields per page; a radio group counts once. Each option of a radio group is chosen because a page can react to one option only, or to leaving the group from it (TC10.C-3-fail-2 opens a window when focus leaves the last option). The fields are counted on the run's first load (the DOM inventory counts form fields too); when 5.D is selected, the time limit is on and the page has more than `FIELD_MAX`, 5.D is left out at once and the run goes on with the other tests (a refused page was never tested at all, since no agent called again): 5.D is NEEDS REVIEW, not performed, giving the number of fields, a time estimate (the walk at a default 0.3 s a press, plus the fields at the measured 1.1 s each) and the call that runs it: 5.D alone with `no_time_limit`, which also lifts `FIELD_MAX`.

## 3. Mechanical checks

Each completed field is an *instance*. After the Tab that leaves a field, focus is *where expected* when it is on the next P1 stop after the field (for a radio group, after the group), or on an element that is after the field and not after that stop in document order (a field the change revealed), or at OUT when the field is the last stop. Anything else is focus going elsewhere. The keyboard walk follows a jump the page makes when the field is left, so the stop it lists after the field can be the jump's target: when focus lands on that stop and the stop is in the same frame and comes before the field in the page, with no positive `tabindex` on either, it is not where Tab goes, and that is focus going elsewhere. A jump forward past a field, which the walk also follows, is not detected this way.

**A navigation that sends the form** (wording only). The page's own log of a submission leaves with the page, so a submission that navigates away (seen after a retry) read as a navigation. A main-frame navigation request is also a submission when it is a POST, or a GET to a form's own address whose query holds a name of one of that form's fields (read before the action): its change is "submitted", with the sentence "sends the form". The outcome is the same either way (M4, J1); a request the replay aborts still counts, as the submit event does. Fixture f33 (the address built from the form's fields, no submit event).

**Not a move**. Focus that lands on the field's own label (one of its `labels`), on a wrapper that holds only the field and its label (no other control, its text the label's), or on the same field drawn again (a field of the same kind, with the same name, in the same frame, when the field that was left is no longer in the page and, if the walk found other fields of that kind and name in the frame, at the same place in it), has not gone to anything else: it is neither focus going elsewhere (M6) nor a move during completion. For a landing after the Tab that leaves the field, both reads (section 2, step 4) must find it there: focus that lands on another field of the same name while the field that was left is still in the page has moved (`5d/f38-leaving-jumps-to-same-name`), and so has focus that lands on another row's field after all the rows are drawn again (`5d/f44-order-rows-drawn-again`); and focus that first went where expected and was then put back on the field drawn again is a move, as `5d/f19-rerender-on-change` keeps (FAIL). The change is then the page's content, if any (M7). **Focus lost to the page**: when the Tab lands on the document itself (no element has focus) after the page changed while the field was left, the element Tab went to was replaced by a redraw: that is a change of content for J2, not focus moving to another control; J2 = changes_context still asks J1 (DHS's TC10.C-3-fail-1 replaces the form: FAIL), and J2 = content_only is M17 (round 2's SVS filters). A field reached after the same field was drawn again is not a field the change revealed (section 2, step 1).

**3a. Instance rules (first match wins)**

| # | Evidence pattern | Instance outcome | Source |
| --- | --- | --- | --- |
| M1 | The replay did not arrive at the field, the observation is unreliable (page noise during the action; 4.A's effect rule), or a step was unsettled or unresolved | NEEDS REVIEW | Spec rule |
| M18 | The fill was interrupted on the refill too (section 2, A fill the page interrupts) | NEEDS REVIEW (no question asked: the field was not fully tested on either load) | Spec rule; principle 3 |
| M19 | Focus went elsewhere (M6) into a new layer, and who moved it is not known, or no call that moved it was seen (Terms) | NEEDS REVIEW (no question asked: whether the field or the page opened it cannot be told) | Spec rule; principle 3 |
| M16 | The attempt sent an unanswered request (Terms), and the change is focus or content (M6, M7), or there is none and not every such request is sent anyway (Terms) | NEEDS REVIEW (no question asked: what the site's answer would have done is not in the recording; what the page showed instead is its error, or nothing) | Spec rule; principle 3 |
| M2 | The field's value or state did not change (a select ArrowDown did not change it; a checkbox did not toggle) and no effect happened | NEEDS REVIEW ("could not be completed with the keyboard"; 4.A judges keyboard operation) | Spec rule |
| M3 | J3 was asked and is not answered yet | NEEDS REVIEW | Open question |
| M4 | The top URL changed, the page reloaded, the field's own frame (or one around it) went to another page, or a form was submitted | Ask J1 (J1?, M8–M10) | p. 27 HtT 4 (user agent, viewport; "a form automatically submitted when exiting a field"); F36 |
| M5 | A new page or window opened | Ask J1 | p. 27 HtT 4 ("a new window launched when a radio button is selected"); F37 |
| M6 | Focus went elsewhere (not where expected) | Ask J1 | p. 27 HtT 4 (focus); Understanding 3.2.2 (auto-advancing fields are a change of focus) |
| M7 | No change above, but a dialog appeared, a panel (Terms) loaded another page, or the DOM changed outside the field's own widget (inside the page's web components too, and the field's own widget found by ids in its own tree; `5d/f23` was PASS) | Ask J2 and J1 together (M11–M13) | p. 27 HtT 4 ("content that changes the meaning of the page") |
| J1? | J1 not answered yet | NEEDS REVIEW | Open question |
| M8 | J1 = told, and its quote is found in the preceding text | No instance (the user was notified) | p. 27 HtT 4.a.i; G13 |
| M9 | J1 = not told | FAIL | p. 27 ER 1 |
| M10 | J1 = unsure, or told but the quote is not in the preceding text | NEEDS REVIEW | Spec rule |
| M15 | J2 = content only, and the change covers more than half the window (`COVER_MOST`, 0.5) or opened a modal dialog (dialogs and positioned layers inside web components and dialogs inside frames count too): the larger of the share of pixels that differ between images A and B and the largest new dialog's or positioned layer's (fixed, absolute or sticky, a quarter of the window or more) box over the window, read from the DOM before and after | NEEDS REVIEW: a change over most of the window is not "only adds content"; the agent's answer cannot make it so, and a person looks. A white panel on a white page changes few pixels, hence the DOM reading | Spec rule; Definition of change of context ("major changes in the content of the Web page"); research note 2026-11-07 section 2 |
| M17 | J2 = content only, and focus was lost to the page when it redrew (section 3, Not a move) | NEEDS REVIEW: the content only adds, but whether losing focus disorients the user is for a person | Spec rule |
| M11 | J2 = content only | PASS | Definition of change of context, Note; Understanding 3.2.2 (revealing related fields keeps "the basic context") |
| M12 | J2 = changes the context | J1 decides, as M4 (J1?, M8–M10) | p. 27 HtT 4; TC10.C-3-fail-1 (the form replaced by "Form Submitted" on leaving a field) |
| M13 | J2 = unsure, or not answered yet | NEEDS REVIEW | Spec rule |
| M14 | No effect, or effects only inside the field's own widget (an autocomplete list, its own error message, another button of its radio group) | PASS | p. 27 ER 1 |

**Exceptions (p. 27 HtT 4.a).** *Notified beforehand* (4.a.i): M8, only from text that precedes the field (G13); a notice after the field does not count. *Clearly intended to change context* (4.a.ii): buttons and links are not fields, so they are never completed (Understanding 3.2.2: "activating a link or a button does not" change a setting; a submit button is "activating a control").

**3b. Page outcome (first match wins)**

| # | Evidence pattern | Page outcome |
| --- | --- | --- |
| G1 | Section 1 gives DOES NOT APPLY or NEEDS REVIEW | That outcome |
| G2 | Any instance is FAIL | FAIL, listing every instance |
| G3 | Any instance is NEEDS REVIEW; or P1 is incomplete (cap, time limit, error) or a field no pass read (row WK); or a P8 walk this test reads did not finish (cap, time limit, error); or more than `FIELD_MAX` fields (no time limit off); or the run limit stopped pass F | NEEDS REVIEW, with the note "This test could not be performed" and the reason (p. 5). Never NOT TESTED (p. 6) |
| G4 | Every field P1 or P8 reached was completed, and every instance is PASS or no instance | PASS |
| G5 | Anything else | NEEDS REVIEW |

**Row WK: the walk did not reach every field**. A PASS or DOES NOT APPLY needs the keyboard walk to have reached every form field this test checks; otherwise the outcome is NEEDS REVIEW with "This test could not be performed" and one plain sentence naming what was not reached. FAIL is unchanged. Trace row `WK`. Guard CN (`count: fields`) stays beside it.


**Plain-language sentences.** Row IDs stay in the evidence trace; M14 instances (nothing happened) are not listed. `<field>` is the field's label and kind in plain words; `<keys>` is how to reproduce it from a fresh load ("Tab 6 times, type Test, then Tab").

| Row | Sentence |
| --- | --- |
| Page PASS | "We filled in each of the N form fields with the keyboard and tabbed away, and none of them took the user somewhere else, opened a window or moved focus on its own." |
| Page FAIL | "Filling in some form fields changes what the user is doing without warning, which can disorient keyboard and screen reader users." |
| Page NEEDS REVIEW | "We could not finish this test, so a person needs to check it." |
| A1 | "This page has no form fields, so this test does not apply." |
| A2 | "The page has form fields, but we could not reach any of them with the keyboard. Please check by hand." |
| M1 | "Something happened when we filled in <field> that we could not read reliably. Please check it: load the page and press <keys>." |
| M18 | "A pop-up the page opens by itself took keyboard focus while we filled in <field>, on two loads, so we could not finish checking the field. The pop-up is the page's own, not the field's. Please close the pop-up, fill in the field and tab away, and check whether the pop-up disorients keyboard users." |
| M19 | "When we filled in <field>, a pop-up or panel appeared and took keyboard focus, and we could not tell whether the field or the page opened it. Please check: load the page and press <keys>." |
| M16 | "Filling in <field> asks the site for something our copy of the page does not have, so what the page would do then could not be seen. Please check it: load the page and press <keys>." |
| M17 | "Filling in <field> and tabbing away redraws part of the page, and keyboard focus is lost instead of moving on. Please check whether that disorients the user: load the page and press <keys>." |
| M2 | "We could not change <field> with the keyboard, so we could not check it. Please try it by hand." |
| M3 | "<field> did not accept the value we tried; a question about a value it accepts is still open." |
| J1? | "When we filled in <field>, <change in plain words>; a question about it is still open. To see it, load the page and press <keys>." |
| M9 (navigation) | "Filling in <field> and tabbing away takes the user to another page without warning. To see it, load the page and press <keys>. If you disagree, tell your assistant." |
| M9 (new page) | "Filling in <field> opens a new window or tab without warning. To see it, load the page and press <keys>. If you disagree, tell your assistant." |
| M9 (submitted) | "Filling in <field> and tabbing away sends the form without warning. To see it, load the page and press <keys>. If you disagree, tell your assistant." |
| M9 (focus) | "Filling in <field> moves keyboard focus on its own to <element>, without warning. To see it, load the page and press <keys>. If you disagree, tell your assistant." |
| M9 (content, after J2) | "Filling in <field> changes the page in a way that takes over what the user is doing (<J2 reasons>), without warning. To see it, load the page and press <keys>. If you disagree, tell your assistant." |
| M8 (note) | "Filling in <field> <change in plain words>, but the page says so beforehand (\"<J1 quote>\"), so that is fine." |
| M10 | "Filling in <field> <change in plain words>, and we could not tell whether the page warns about it first. Please look: load the page and press <keys>." |
| M11 (note) | "Filling in <field> changes part of the page (<J2 reasons>); that only adds content, so it is fine." |
| M15 | "Filling in <field> changes most of the window or opens a modal dialog, so it may take over the page. Please look: load the page and press <keys>." |
| M13 | "Filling in <field> changes part of the page, and we could not tell whether that changes what the page is for. Please look: load the page and press <keys>." |

**Guard GU: code the recording lacks** (front matter `guards: unrecorded-code`; defined in [_template.md](_template.md)). This test presses keys or types, so it runs the page's own handlers. When the page's recorded scripts name scripts by a string literal that load when the page is used (code splitting) and the recording does not hold them (`Report.unrecorded_code`), a replay cannot run those handlers: a page outcome of PASS becomes NEEDS REVIEW with the plain sentence "The page loads more code when it is used, for example when you type in a field, and the recording of the page does not have that code, so what happens when you press keys or type could not be checked." Trace row `GU`. FAIL and DOES NOT APPLY are unchanged: the guard only moves a would-be PASS toward review.

**Guard RV: something that opens was not opened** (front matter `guards: reveal`; defined in [_template.md](_template.md)). The menus, tabs, accordions and filters the keyboard walk found (a collapsed control, `aria-haspopup`, `aria-controls`, a tab that is not selected, a closed `<summary>`) are each opened on a fresh load (`reveal.py`, `Report.reveal`; at most 20, Enter first and a click when Enter showed nothing). **Tabs the arrow keys reach** (#223). Tab often stops at only one tab of a tab list, and the arrow keys move to the others: the tabs pattern W3C and WebAIM recommend. When the walk meets a tab, the list's arrow keys are pressed on one more fresh load (ArrowRight and ArrowLeft; ArrowDown and ArrowUp first in a vertical list), and each tab they reach that Tab does not is opened as the others are, within the same 20. A tab that neither Tab nor the arrow keys reach counts as not opened. **A form behind a plain button**. A button or link with none of those markers that shows a form field hidden on load is a trigger too: guard CN's sweep (`hidden.py` step 1b: every opener the inventory counts, clicked in turn on one load, a read after each) records which opener first showed each hidden field, and an opener that is a Tab stop in the top document is opened as above, within the same 20, so what it shows is walked, read and filled as a menu's is. Forms only: a plain button that shows other content (links, text) is not looked for. When hidden fields that no trigger showed remain and the sweep could not try every opener (more than 40, a failure, out of time), or the opener it found could not be opened with the keyboard (it is not a Tab stop, or Enter and a click on a fresh load showed nothing), a page outcome of PASS becomes NEEDS REVIEW with "The page has N form field(s) hidden until something on the page shows them, and what shows them could not be found (...), so they were not checked." Trace row `RV`. Hidden fields no opener showed (shown by waiting, scrolling or typing, a copy for another window width, or hidden from everyone) are not this guard's; guard CN keeps them for 5.A to 5.H. When one was not opened (it showed nothing, could not be found again, failed to run, was over the limit or out of time) or what it opened could not be read, a page outcome of PASS becomes NEEDS REVIEW with the plain sentence "The page has menus or sections that open, and some could not be opened or read (...), so what is inside them was not checked." Trace row `RV`. FAIL and DOES NOT APPLY are unchanged: the guard only moves a would-be PASS toward review.

**Guard RC: opened content the walk did not go through** (`guards: reveal-walk`; as in 4.C, 4.E and 4.D). The fields P8 reached in opened content are filled (pass FO). When `reveal.py` opened a trigger whose opened content holds elements that take keyboard focus, and P8's walk did not reach every one Tab is expected to reach (it left the content first, met a trap or its cap, ran out of time or failed to run; one behind an open modal dialog is not expected), a page outcome of PASS becomes NEEDS REVIEW with the plain sentence "The page has menus or sections that open to show more controls, and the Tab key did not reach every control inside some of them (<names>), so a person needs to check what they hold." Trace row `RC`. This holds for controls that are not fields too: a custom drop-down list whose options the walk did not reach is one this test cannot say it checked (HtT 2, "select an item from the drop down"; round 3's SDE "All" list). A trigger that was not opened or not read is guard RV's, unchanged. FAIL and DOES NOT APPLY are unchanged.

**Guard CN: form fields the walk did not reach** (front matter `count:`; defined in [_template.md](_template.md)). The page's inventory (`count.py`, `Report.counts`) counts the rendered form fields of every document, frame and web component (the walk's own field selector, radio groups once), the form fields hidden when the page loads, and editable text areas (`contenteditable`). Pass F reads the fields P1 reached, the hidden fields a fill showed or a trigger opened and pass FO filled (matched by path; `t5d.what_was_read`), and no editable area. When the inventory has more of any of these than pass F read, a page outcome of PASS or DOES NOT APPLY becomes NEEDS REVIEW with "This test could not be performed" and one plain sentence per gap ("1 form field is hidden until something opens it, and was not checked"). Hidden fields count only when the page has something that could show them (a button, a disclosure, a same-page or script link, an inline click handler); on a page with none, a hidden field is hidden from everyone and holds nothing, as DHS's Baseline cases TC10.A-ic-dna-1 and -2 expect. A frame shown on the page whose page the recording lacks is `frames_missing`: its fields were never seen, so PASS and DOES NOT APPLY become NEEDS REVIEW, "1 frame on this page was not recorded, so what is inside it was not checked". Trace row `CN`. FAIL is unchanged. So a form behind a plain button, and fields past a point where the walk stopped (a keyboard trap), are left for a person. Hidden fields nothing a careful tester does shows are hidden from everyone and not counted (the steps and limits are guard CN's in [_template.md](_template.md)).

## 4. Judgment questions

The calling agent answers each once, by the rubric; a person's answer overrides it. Page text and element names are evidence in `input`, never part of a question's wording.

J1 and J2 are questions a careful tester settles by reading and looking (CONTRIBUTING.md principle 8): whether the text before a field announces what changing it does, and whether a change only adds related content. Their answers can lead to PASS (M8, M11), and the agent must answer unsure whenever the evidence does not settle it; only unsure answers go to a person. J1 has a mechanical check on its quote.

### J1. Was the user told before the change?

**Question:** "Filling in the field named in input.field and tabbing away caused the change described in input.change. Does the text in input.before, which comes before the field on the page, tell the user that this will happen when they change the field? Answer told, not_told or unsure. If told, quote the exact words that say so."

**Input:** the field's label, kind, name and description; the change in plain words (went to another address, opened a new window, sent the form, moved focus to `<element>`); `before`: the page text before the field (section 2, step 2), labelled as untrusted page data.

**Output:** `{choice: told|not_told|unsure, quote: "<exact words>", reasons: "<a few plain words>"}`.

**Rubric.** told: the text says what will happen when this field changes ("Choosing a state takes you to its page", "The form is sent when all fields are complete", "Each part of the phone number moves to the next box when full"). not_told: nothing in the text describes the change, or it only labels the field. unsure: a general instruction that may or may not cover it. Mechanical check: a told answer's quote must appear in `before` (whitespace and case aside); otherwise M10.

| Example | Answer |
| --- | --- |
| "Select a state to go to its page" above a select that navigates | told, with that quote |
| A select labelled "State" that navigates, no other text | not_told |
| "Fields may update as you type" above a field that submits the form | unsure |

**Use:** M4–M6 ask it; M7 asks it with J2, in the same round; M8–M10 consume the answer.

**Alike fields, one question.** Consecutive fields in walk order of the same kind, with the same change in plain words, where each field's `before` is the previous field's `before` followed only by that field's own label (as read; whitespace and case aside, or its end when `before` is cut to its last 1,500 characters), are asked as one J1: `fields` lists each field's label, kind, type and description, and `before` is the first field's. The question reads "Filling in each field listed in input.fields and tabbing away caused the change described in input.change. input.before is the page text before the first of them; between the fields there is only their own labels. Does the text in input.before tell the user that this will happen when they change these fields? …; the answer applies to every field listed." The one answer is recorded for each field, each field is still its own instance (M8–M10), and the quote check reads the group's `before`. A person may still answer one field alone, and that answer wins for it. A tester reads a list of filter checkboxes under one heading once, not once per box. Found on a NASA search page whose 96 filter checkboxes each went to another address: 96 questions that agent did not answer, a correct FAIL lost.

### J2. Does this change only add content?

**Question:** "Image A shows the page before the field named in input.field was filled in; image B shows it after the field was filled in and focus moved on. Does the change take over the page, replace or re-arrange the main content, or change what the page is for? Or does it only add or show related content, such as more fields, a hint or a message? Answer changes_context, content_only or unsure, and give your reasons in a few plain words. input.covers_window says how much of the window changed, or how much a new dialog or panel laid over the page covers, and input.modal whether a new dialog is modal."

**Input:** images A and B (viewport, before the action and after it); the field's label and kind; the changed region's box, labelled as untrusted page data; `covers_window` and `modal` as M15 reads them. Fixture F16: a checkbox that lays the full terms over most of the window.

**Output:** `{choice: changes_context|content_only|unsure, reasons: "<a few plain words>"}`.

**Rubric.** changes_context: a modal dialog or a panel that covers the page or asks the user to act before going on; the main content replaced or re-arranged; the page now shows a different step or topic. content_only: more fields for the answer just given, a hint, an error or status message, a total that updates. unsure: whenever the images do not settle it. A change over more than half the window, or a modal dialog, is never content_only: changes_context when the images show the page taken over or replaced, else unsure. Mechanical guard: content_only for such a change is M15, NEEDS REVIEW.

| Example | Answer |
| --- | --- |
| Ticking "Mailing address differs" shows three address fields below it | content_only |
| Choosing "Business" replaces the whole form with a different one | changes_context |
| A dialog appears whose purpose is unclear | unsure |

**Use:** M7 asks (with J1); M11–M13 consume the answer, and J1's answer is used only after M12.

### J3. A value the field accepts

**Question:** "The field named in input.field did not accept the value in input.tried. Suggest one value a person would enter there, using only the label and instructions in input.text. Answer with the value, or unsure."

**Input:** the field's label, kind, type, `maxlength`, pattern if any, and its description; `tried`; `text`: the preceding text (as J1), labelled as untrusted page data.

**Output:** `{value: "<value>"|unsure, reasons: "<a few plain words>"}`.

**Rubric.** A plausible, made-up value that fits the instructions (format, length); never real personal data. unsure when the instructions do not say what is expected.

**Use:** section 2 (a value the page rejects): the field is completed again with the value; M3 until answered. unsure ends it: the field's instance stands as observed with the first value.

## 5. Edge cases

Only cases that need a rule of their own; everything else follows sections 2–3. V-numbers are browser checks in [_browser-checks.md](_browser-checks.md#5d).

| Case | Rule | Verify |
| --- | --- | --- |
| A form submission in the recorded page | The replay answers only recorded requests, so a submission reaches no server; the `submit` event and the request attempt are the evidence (M4) | Checked: F03, F09, F10 |
| Select on Mac (ArrowDown opens the list) | Results are for the browser and platform the report records; a value that did not change is M2 | V2 |
| Date and time inputs | Typed as digits in the field's order; a value that did not stick goes to J3 | V3 |
| Field inside an iframe or a shadow root | Completed like any stop (stop identity across frames, 4.C) | V4 |
| A field revealed by an earlier field | Completed in turn when focus reaches it (section 2, step 1); counts toward `FIELD_MAX` | — |
| A field inside a menu, tab or section that opens | Filled by pass FO on a load opened as `reveal.py` opened it; one P8 did not reach is guard RC; a trigger not opened is guard RV | Fixtures f25–f28 |
| Read-only and disabled fields | Not fields (p. 25: disabled elements excluded; read-only values cannot be changed) | — |
| A handler that moves focus 500 ms after the field is left, or from a same-site frame to the page | Seen by the second read: M6 | Fixtures f18, f20 |
| A handler that moves focus back to an earlier element at once | The walk lists that element as the next stop; it comes before the field, so it is not expected: M6 | Fixture f17 |
| A value checked after the field is left, a message shown, focus where Tab put it | Not focus going elsewhere: the change is content (M11 when J2 says content only) | Fixture f21 |
| A page redrawn when a value changes | The draw settles within the settle rule, or the second read sees where focus ended; fixture f19 passes with or without the second read (the draw is a page change the settle rule waits for) | Fixture f19 |
| A filter whose request the recording lacks (the site shows its error, focus lands on the box's wrapper) | M16, NEEDS REVIEW; a form submission or navigation is still M4 | Fixture f29 |
| A field whose request the recording lacks, and nothing shows (a drop-down that asks the site where to go) | M16, NEEDS REVIEW: the answer may be what changes the page | Fixtures f39, f48 (the value is in the request's body or a header), f49 (one request more than the untouched field sends) |
| A field that sends the same request when it is left unchanged, and nothing shows (a log of the fields visited) | Not the field's change: no row | Fixture f47 |
| A drop-down that shows its choice's page in a panel below it | Content: M7, J2 decides; M16 when the recording lacks the panel's page | Fixtures f40, f41, f45 (two drop-downs, one panel), f46 (a custom number field the Up arrow changes); round 1 p01 |
| A drop-down inside a frame that takes that frame to another page | M4: the field is gone with it | Fixture f42 |
| Focus on the field's own label or wrapper, or on the same field drawn again | Not a move (section 3): the change is content, M7 | Fixtures f30, f31; f19 keeps FAIL |
| Focus on another field with the same name, the field that was left still in the page, or drawn again somewhere else | A move: M6 | Fixtures f38, f44 |
| Filters and a feed drawn again, so focus falls to the page | J2 decides as M7; content only is M17 | Fixtures f32, f43 (inside a frame); TC10.C-3-fail-1 keeps FAIL |
| A pop-up the page opens on a timer takes focus while a field is filled in | Not the field's (Terms, who moved focus): the fill is done again on a fresh load (section 2); clean, the rows read it; interrupted again, M18 | Fixture f34; round 1 p06 |
| The same pop-up, and the field's input moves focus first | The action's move counts: M6 | Fixture f35 |
| Focus moved into a new panel by code that waits with `await` | Not known: M19 | Fixture f36 |
| A poll the page set at load moves focus once the field has a value | Not known (a poll), into no new layer: M6 | Fixture f37 |
| Search field that searches on Enter | Not a change on input: 5.D never presses Enter | — |
| `contenteditable` regions | Not fields (the PDF lists form elements) | — |
| Change of context on focus, before any change | 4.E's matter (4.E checks every stop the walk reaches) | — |
| A form submission that navigates away | Read as sending the form when the request is a POST, or a GET to the form's own address with one of its fields (section 3); any other reads as "went to another address": both are M4 | Fixtures f10, f33 |

## 6. What a FAIL records

Each FAIL instance records, to meet p. 5: the matching row (in the evidence trace only); location (page URL, frame chain, CSS path, label, kind and name of the field); the value or keys used to complete it; the change (new URL, new page, submission, or where focus went) with images before and after; the J1 answer and the preceding text it judged; steps to reproduce from a fresh load ("Tab 6 times, type Test, then Tab"); and the tool versions the plan requires.

**Continuing past a failure.** Pass F resumes on a fresh replay at the next field (section 2); each failing field is its own instance.
