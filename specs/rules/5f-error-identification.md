---
tt_test: 5.F
tt_name: 3.3.1-error-identification
spec_version: 1.18.0
guards: unrecorded-code, drawn-past-wait
count: fields_hidden, fields.shadow, fields.frames, frames_missing
source: DHS Section 508 Conformance Test Process for Web (Trusted Tester) v5.1.3, April 2024
owner: Abby Bowman
---

# Rules spec: Test 5.F (3.3.1-error-identification)

The tool gives each page one 5.F outcome: PASS, FAIL, DOES NOT APPLY or NEEDS REVIEW. It never emits NOT TESTED: the PDF allows NOT TESTED only where a test names it (p. 6), and 5.F does not.

**Citations.** Printed page numbers of TT 5.1.3 (text also in `tt://5.1.3/tests/5.F`). HtT = How to Test step; ER = Evaluate Results item. Input Error Identification and Suggestions, Identify Content, p. 28: identify form elements, their instructions and cues, and "intentionally enter values and/or make selections that violate format and/or other form instructions to reveal automatic notifications of input errors"; no automatic error detection: DOES NOT APPLY to 5.F and 5.G. 5.F, p. 28: violate formatting and other instructions, "e.g., leave a required form field empty, use a different date format than is required, and/or create a password that does not meet the password strength requirements" (HtT 1); "attempt to submit the form and/or move to the next page" (HtT 2); determine whether the field in error is identified in text ("Error: Password field.") and text describes the error (HtT 3.a, 3.b). p. 29: PASS if "the item that is in error is identified in text and sufficiently described to the user in text" (ER 1).

**Other sources.** [Understanding 3.3.1](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html): an input error is required information omitted, or information outside the required format or allowed values; any presentation is fine (inline, a list before the form, an alert or dialog) if it is text; color or an icon may add to text, never replace it; native HTML validation (the browser blocks the submission, focuses the first invalid field and shows its message) "meets the requirements of this success criterion". Sufficient techniques [G83](https://www.w3.org/WAI/WCAG22/Techniques/general/G83) (leave required fields blank, submit, check a text description identifies them), [G84](https://www.w3.org/WAI/WCAG22/Techniques/general/G84), [G85](https://www.w3.org/WAI/WCAG22/Techniques/general/G85), [ARIA18](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA18) (alertdialog), [ARIA19](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA19) (role alert or live region), [ARIA21](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA21) (aria-invalid with associated text), [SCR18](https://www.w3.org/WAI/WCAG22/Techniques/client-side-script/SCR18) (client-side validation and alert), [SCR32](https://www.w3.org/WAI/WCAG22/Techniques/client-side-script/SCR32) (error text added to the DOM, focus moved to it). No failure techniques. ACT: one proposed rule, [36b590](https://www.w3.org/WAI/standards-guidelines/act/rules/36b590/proposed/) (an error indicator identifies the field and describes the cause or the fix, in visible text that is in the accessibility tree); DHS publishes no ACT results for 3.3.1. ICT Testing Baseline 3.1 [10.D-ErrorIdentification](https://ictbaseline.access-board.gov/web-baselines/10Forms/): enter incorrect values (required fields, date format, state abbreviations, password); check "the user is made aware of the error (whether immediately upon shifting focus away from the item in error or when trying to submit the form)", the error is described in text, and the item in error is identified in text. Baseline Alignment cases TC10.D (seven; section 5). These inform rules and fixtures; the PDF stays the authority.

**Terms.** *Stop*, P1, the settle rule and replays to a stop: [4c-no-keyboard-trap.md](4c-no-keyboard-trap.md) (Terms, section 2). *Field*, a field's *own widget*, and the form-field reads (label, kind, value, own widget, the text before it): [5d-on-input.md](5d-on-input.md) (Terms, section 2). A *text field* is a field of kind text, email, tel, number, url, search, password, textarea or combobox. A field's *form* is its form owner; fields with no form owner in a document form one group (TC10.D's fields are not in a `form`). A form's *submit control* is chosen in section 2 (Submit control). An *error indicator* is anything that appears after an attempt and relates to a field: new visible text that *holds a word*, a JS dialog (`alert`, `confirm`, `prompt`), an open dialog element or `role=dialog|alertdialog`, `aria-invalid="true"` on the field, a native validation message (an `invalid` event that blocked the submission; the browser's message is the field's `validationMessage`), or a change to the field's own look (border, background, outline color; read with focus elsewhere, so focus styles are excluded). New text, or a JS dialog's message, *holds a word* when it has two letters in a row, in any script ("Required", "Error: 4"); "4", "12:04" and "0/500" hold none. Text with no word is not a candidate error message: it is not shown to J1, and an attempt whose only new text holds no word makes each of its candidate fields an instance of row M10 (NEEDS REVIEW), never a J1 question (Step 36 (1.14.0; round 2's 5340, where the text "4" was read as an error message and J1 failed 25 fields on it); a careful tester reads a number that appears as what it is, not as a message).

**Terms for row WK.** A form field is *reached* when P1 stopped on it (not read-only, not disabled; a radio group once; P2's stops are not read by this test, since its fields come from P1). The *fields to reach* are the form fields the page has when P1 ended (`PassResult.form_fields_end`: rendered, not disabled, not read-only; a radio group once). A pass that ended in a trap, a loop, a cap or out of time matters here only through what is left unreached. The sentence is built by `walk.field_coverage`, for example: "The keyboard reached 1 of the 2 form fields on this page, so 1 was not checked. Tab got stuck at "Search" (textbox)." It names only what ran.

## 1. Applicability

| # | Evidence | Outcome | Source |
| --- | --- | --- | --- |
| A1 | No P1 stop is a field, and the DOM inventory counts no form fields | DOES NOT APPLY | p. 25 Identify Content (5.A–5.H) |
| A2 | No stop is a field, but the inventory counts form fields | NEEDS REVIEW | Spec rule (as 5.D A2) |
| A3c | As A3, except that an attempt's submit press changed the page (the settle log counts a DOM change during the press, content pass T found changing by itself left out) and no read took the change as an error: a colour on a box around a field, a message gone within the 150 ms read, a change no read can name (1.11.0; review M-06: each read as "the page did not check") | NEEDS REVIEW | Spec rule (DOES NOT APPLY needs a page that did not check) |
| A3 | Pass E ran in full, no attempt sent a form to a server, and no field is an instance (section 3: no error indicator, or J1 and J2 found none), and every form's pressed control could have sent it (1.7.0, M-01: a submit button, Enter in a form of one field, or a control J0 named). A press of any other button on a form with no such control, with no error shown, proves nothing about the page's error checking: it is NEEDS REVIEW (G3), with "We pressed <button>, but it may not be the control that sends this form, so we could not tell whether the page checks it for errors. Please check how the form reports errors." Never DOES NOT APPLY | DOES NOT APPLY ("no automatic error detection") | p. 28 Identify Content, Applicability; TC10.D-ic-dna-1 |
| A3s | As A3, except that the forms the attempts tried include a *site search* and every other form is as A3 says: the page marks it as a search (a `role=search` landmark or `<search>` element holds it, "search" in the form's `action`, `type=search`, or "search" in a field's name, id, `aria-label`, placeholder or label); its only text field is one text or search box (attempt 2 types into it); any other field is a checkbox, radio button or select (a search's filters; 1.18.0, #137 step 30, Abby 2026-11-29); nothing limits its input (no `required` or `aria-required="true"`, no `pattern`, no `minlength`, no other input type; `maxlength` stops typing and raises no error) and the form shows no required marker ("*", "required"). Whether the pressed control sent it does not matter (1.18.0): a search accepts any input. No error indicator appeared on the page (else it is an instance) (1.2.0) | DOES NOT APPLY: a site search accepts any input, so there is nothing to get wrong. Each form is read on its own: a page with a site search and another form is decided by the other form (an error it shows is an instance; one sent with no error is A4), never by the search alone (fixture f38). Any other form that was sent stays A4: a field with no stated limit can still have one a server checks ("ZIP code", F02) | p. 28 Identify Content ("no automatic error detection"); TC10.D-ic-dna-1 (a form with no detection is DNA); Abby, 2026-11-05 (post-round 1 fix 17: NASA's header search was NEEDS REVIEW on 9 pages that the tester marked DNA); Abby, 2026-11-29 (round 3's search results page, keyed DNA) |
| A4 | An attempt sent a form (a `submit` event not cancelled, or a form submission request) and no error indicator appeared on the page before it left | NEEDS REVIEW: the recording cannot answer a submission, so errors a server would return cannot be seen. Never DOES NOT APPLY: the server may well detect errors | Spec rule (principle 3); 5.D spec section 5 (submission in a recorded page) |
| A5 | Otherwise | Applies; go to section 3 | |


**Row WL: a page that drew itself after the walk began** (1.15.0; step 22, plan after round 3 cause 2; moves PASS, DOES NOT APPLY and FAIL only toward NEEDS REVIEW). The walk's elements are counted again when P2 ends, no sooner than 3 s after its load (`walk.COUNT_AFTER_S`; 4.C section 2), and the *count after the walk* is the largest of the counts at the start and at each pass's end (`KeyboardWalk.inventory_after`, `fields_after`). Round 3's community pages (an application drawn after load) had 1 element when the walk began and 76 and 90 later. A1's "the DOM inventory counts no form fields" is the count after the walk: a page that draws its fields after the walk began is A2 (NEEDS REVIEW), never A1. 5.G and 5.H follow (5.G's A1; 5.H's A2). **Narrowed (step 22's first rerun, 2026-11-17):** "the page drew itself after the walk began" needs the count after the walk to be more than twice the count when the walk began (as 4.C's sign of a page that grew), or, for form fields, no field when it began and some after; only then do coverage rows count against the later count. Round 2's home page counted 145 elements, then 146 (one late link): that is not a page drawn late, and its 4.C and 4.E keep their outcomes.

**Guard WL: a page still drawing when the wait for it ended** (1.17.0; front matter `guards: drawn-past-wait`; defined in [_template.md](_template.md); #134). A load of the tested page waits for the page to draw itself, at most 10 s (`traverse.DRAW_MAX_S`; 4.C section 2, "Waiting for the page to draw"). When that wait ended at its ceiling with the count of elements that take focus changed in its last 2 s (`Report.drawn_past_wait`), the page was still drawing when the walk and the readers began, and a walk that ends in under 3 s can read the page as it stood then. A reading from such a load decides nothing: a page outcome of PASS or DOES NOT APPLY becomes NEEDS REVIEW with "This test could not be performed" and the plain sentence "The page was still drawing itself 10 seconds after it loaded, when we began to check it, so we may have checked it before it was finished." Trace row `WL`. FAIL is unchanged. Fixture `walk/drawn-after-wait.html`: a status link comes and goes every 400 ms and the controls appear 11 s after load (before the guard: 4.A and 4.C PASS, 5.A to 5.F DOES NOT APPLY, "no form fields").

## 2. Evidence to collect

**From the shared keyboard walk:** P1's stops with their field kind (`stop.control`), as 5.D. No walk extras.

**Error pass E** (5.F's own; 5.G reads the same evidence; collected once per run when both are selected). For each form, in P1 order of its first field, two attempts, each on its own fresh replay (4.C spec section 2):

| Attempt | What is done | TT and Baseline step |
| --- | --- | --- |
| 1. As loaded | Replay to the form's submit control and press it (Enter on a button; Space on a role button); with no button, replay to the form's last text field and press Enter there (1.1.0). No field is touched, so required fields are empty | p. 28 HtT 1 ("leave a required form field empty"), HtT 2; G83 |
| 2. Wrong values | Replay to the form's first text or date field. For each text field and each native `type=date` field of the form in P1 order: arrive (as 5.D section 2 step 1); a text field: select all, type the field's *wrong value* (below; `WRONG_VALUE` when the field's kind is not in the table); a date field: type the digits of `WRONG_DATE` in the field's order (as 5.D); press Tab (for a date, again while focus is still on the input's own parts, at most 5 times); read. Selects, checkboxes, radios, other date and time kinds and custom widgets are left as loaded. Then arrive at the submit control (Tab; Shift+Tab when it precedes the fields) and press it, read | p. 28 HtT 1 ("use a different date format", "a password that does not meet the password strength requirements"), HtT 2 ("and/or move to the next page"); Baseline 10.D ("shifting focus away from the item in error or when trying to submit"); Understanding 3.3.1 ("a birth date 2 years in the future") |

**The wrong value, by the field's kind** (1.5.0; Abby, 2026-11-08, replacing "no values from the field's instructions": a careful tester types a realistic mistake, not only letters; post-round 2 fix 3). The first row whose condition holds, from the field's `type`, `autocomplete`, `inputmode`, `min`, `max`, `name`, `id` and its label, as lower-case words. The value is cut to `maxlength`.

| Kind | Condition | Wrong value |
| --- | --- | --- |
| Email | `type=email`, `autocomplete` holds "email", or the words hold "email" or "e-mail" | `test@` |
| Phone | `type=tel`, `autocomplete` holds "tel", or the words hold phone, telephone, mobile or fax | `123` |
| Year | the words hold "year" (or `autocomplete` holds "bday-year") | one past `max` when it has one, else one before `min`, else `3000` |
| Number | `type=number` or `inputmode` numeric or decimal | one past `max` when it has one, else one before `min`, else `WRONG_VALUE` |
| Name | `autocomplete` is a name kind (name, given-name, additional-name, family-name, nickname) or the words hold first, last, given, family, full, middle, sur or nick followed by "name" | `J@n3#` |
| Other | | `WRONG_VALUE` |

A user name, a file name or a company name is not a person's name here: only the rows above count. `WRONG_VALUE` is `abc`, cut to `maxlength`: letters break every numeric, date, phone, ZIP, SSN, email and URL format, are not a valid state abbreviation, and are not a strong password; a field that accepts them (a name) is not in error, and attempt 1 covers its being required. A value from the field's own instructions (an agent proposing a wrong date format) is not tried: letters already break any stated format (principle 7).

`WRONG_DATE` is a date outside the field's range: a year after its `max`, else a year before its `min`, else 1 January 2999. A native date input cannot take a wrong format (the browser enforces it), but it can take a date the page must refuse (Understanding 3.3.1's example: a birth date in the future). A date field is read through its input: the walk's stop is its first part, inside the input's own shadow root (5.D V3).

**Submit control** (p. 28 HtT 2, "attempt to submit the form and/or move to the next page"). The form's buttons are its submit buttons (`button` without a type or `type=submit`, `input type=submit|image`) and then (1.7.0, review M-01, Abby 2026-11-13) every other visible button inside the form (`button`, `input type=button`, `[role=button]`; not `type=reset`; at most 10), since a form checked by script is usually built with `<button type="button" onclick="validate()">`; or, for fields with no form owner, the buttons after the group's last field in P1 order up to the next field or heading. Skip any whose accessible name matches `SKIP_WORDS` (draft, later, progress, exit, back, previous, cancel, reset, clear, delete, remove, sign out, log out, print; whole words, any case): this test checks sending, not saving a draft or going back. A plain "Save" is not skipped: it often sends the form, and "Save draft", "Save for later" and "Save and exit" are caught by their other words (Abby, 2026-11-01). Of the rest, the first submit button whose name matches `SUBMIT_WORDS` (submit, send, continue, next, apply, sign in, log in, register, search, validate, check, verify, save, done, finish, go), else the first submit button, else (1.7.0) the same two steps over the other buttons: a real submit button is always pressed before a `type=button` one. With no button at all, press Enter in the form's last text field (implicit submission). When the attempt shows no error indicator and sends nothing, J0 asks the agent which control on the form sends it (input: every button of the form with its name, in order); a control it names that was not pressed gets both attempts on fresh replays. J0 = none or unsure leaves the attempts as they are.

**What is read.** Error text seen after a Tab or after the submit press both count, even when the next key press clears it (Baseline 10.D: "whether immediately upon shifting focus away from the item in error or when trying to submit the form"; TC10.D-2-fail-1 clears its message on the next key press; no source requires an error message to persist). On the fresh load before any key (tabbing past a field can already show its error: TC10.D-2-fail-1 validates on leaving), and and after each Tab in attempt 2 and after the submit press: for every field of the form, `aria-invalid`, `validity.valid`, `validationMessage`, its look (computed border, background and outline colors, focus elsewhere), its description text (`aria-describedby`, `aria-errormessage`); the page's new visible text: the read on the fresh load notes every visible piece of text (its element's path and its words) and keeps the list in the browser's isolated world, and each later read returns only pieces not on that list (the fresh-load read also returns the first 200, which 5.H reads as the page's text), so an error message is found wherever it appears and however long the page is (1.1.0); JS dialog messages (recorded and dismissed); open dialogs; where focus is; whether a form was sent (`submit` event and request attempts, 5.D) and whether an `invalid` event fired and whether the page cancelled it (1.1.0). Each new piece of visible text is recorded with where it is (inside a live region, `role=alert` or `role=status`, a dialog, or a field's description; its text; its box) and a screenshot of the viewport after the action (`traverse.screenshot()`).

**Time budget:** two replays per form, one Tab and one read per text field, one submit press per attempt. Estimated 0.4 s a text field plus about 4 s a form; measured on the budget pages before 1.0.0 (plan step 7). No attempt starts after the checks' deadline (`ctx.out_of_time()`).

**Run limits.** A field the page reads cannot find (in a frame that could not be read, too) is not checked: a NEEDS REVIEW note, never DOES NOT APPLY. Fields inside frames are read in their frame (1.10.0). Fields count toward 5.D's `FIELD_MAX` (40); the early stop and `no_time_limit` are 5.D's (5.D spec section 2). At most `FORM_MAX` (5) forms, the rest a NEEDS REVIEW note.

## 3. Mechanical checks

An *instance* is a field an attempt showed in error. A field gets its own error indicator from `aria-invalid`, a native validation message, a change of look, or new text in its description. When an attempt showed new text or a JS dialog and no field has an indicator of its own (a message at the top of the form, an alert box), every field the attempt made wrong is a candidate and J1 says which the message is about (`no_error`: not an instance). When some fields have their own indicator, only those are instances. Attempt 1 makes every field of the form wrong (empty); attempt 2 the text fields it typed into.

An attempt's *notice* is how the user learns of its errors (Baseline 10.D "made aware"): a JS dialog; an open dialog or `role=alertdialog`; new text inside a live region (`aria-live` polite or assertive, `role=alert` or `role=status`) present before the attempt or added with the text; focus moved into the new text or onto a field whose description holds new text; or native validation the page did not cancel (the browser shows its message and focuses the field; a page that cancels the `invalid` event hides the message, 1.1.0). An attempt with none of these fails (M7): Baseline 10.D ("the user is made aware of the error"; TC10.D-2-fail-1) and Understanding 3.3.1 for WCAG 2.0, which Section 508 incorporates ("users are aware that an error has occurred"; screen reader users "will not know there was an error until they encounter one of the indicators"). The TT text itself asks only for text (p. 29 ER 1); announcing text without a focus move is otherwise WCAG 2.1's 4.1.3, outside Section 508.

**3a. Instance rules (first match wins)**

| # | Evidence pattern | Instance outcome | Source |
| --- | --- | --- | --- |
| M1 | The replay did not reach the field or the submit control, or a read was unsettled or unresolved. A read is unsettled when the submit press, or a Tab in attempt 2, hit the settle rule's 1,500 ms limit: the page was still changing, so an error shown later was not read (1.3.1, wording; the code ignored it before) | NEEDS REVIEW | Spec rule |
| M10 | The attempt showed new text or a JS dialog, and none of it holds a word (Terms), and no native message | NEEDS REVIEW: whether the page showed an error cannot be told from text with no word in it. Never FAIL or PASS from it; J1 is not asked | Spec rule (principle 3); Step 36 (1.14.0; round 2's 5340, where the text "4" was read as an error message and J1 failed 25 fields on it) |
| M3 | The field has an error indicator, and no new text with a word appeared anywhere and no JS dialog with one opened (the field is marked by `aria-invalid` or its look alone) | Ask J2 when only its look changed (is it marked as an error?); FAIL when `aria-invalid` is set, or J2 = error | p. 29 ER 1 ("in text"); Understanding 3.3.1 (color alone); TC10.D-2-fail-2 |
| M4 | J2 = not an error (a look that means valid, or unrelated) | No instance | Spec rule |
| M5 | J2 = unsure, or not answered | NEEDS REVIEW | Spec rule |
| J1? | New text or a JS dialog appeared and J1 is not answered | NEEDS REVIEW | Open question |
| M6 | J1 = described, its quote found in the error text, and the attempt had a notice | PASS | p. 29 ER 1; p. 28 HtT 3.a, 3.b; Baseline 10.D |
| M7 | J1 = described, quote found, and the attempt had no notice | FAIL | Baseline 10.D ("made aware"); TC10.D-2-fail-1 |
| M8 | J1 = not identified (the text does not say which field) or not described (it says only that something is wrong) | FAIL | p. 28 HtT 3.a, 3.b; TC10.D-2-fail-3 ("Error.") |
| M9 | J1 = unsure, or its quote is not in the error text | NEEDS REVIEW | Spec rule |

**The browser's own message** (1.18.0; #137, Abby 2026-11-29; replaces step 21's M2, which left it for a person). When the error came from native validation (the `invalid` event blocked the submission, the page did not cancel it, and the field has a `validationMessage`), that message is the field's error text: it is read on every run, as the browser the test ran in words it, and J1 judges it like a page's message (input.errors names it the browser's own, shown in a bubble by the field). M3 and M5 do not apply to it. Its notice (M6, M7) is the browser's: it moves focus to the field and shows the message there (Understanding 3.3.1). Where the bubble is shown does not name the field; its words must, so "this field" names it only when the form has only this one field, as J1's rubric already allows for a page's message (rubric line added after judge eval run 51, where the judge read the bubble's place as naming it). Chrome's "Please fill out this field." on a form with more than one field names no field: J1 not_identified, M8 FAIL (TT p. 28 HtT 3.a, "The form field with the error is identified in text"; round 3's contact page, keyed Fail). A page that words the message itself (`setCustomValidity`) is judged by its words. The report records the browser and its version, as every report does; another browser, or a later version, can word it otherwise, and its run reads its own words. The W3C's note that native validation "meets the requirements" of 3.3.1 because a screen reader reads the field's name is the other view; this test follows TT's "identified in text".

**Exceptions.** None in the PDF for 5.F. A message that names the field by its value ("abc is not a number") identifies it when the form has one such field; J1 judges that.

**3b. Page outcome (first match wins)**

| # | Evidence pattern | Page outcome |
| --- | --- | --- |
| G1 | Section 1 gives DOES NOT APPLY or NEEDS REVIEW | That outcome |
| G2 | Any instance is FAIL | FAIL, listing every instance |
| G3 | Any instance is NEEDS REVIEW; P1 incomplete before the last field, or a field no pass read (row WK, 1.8.0); more forms than `FORM_MAX`; an attempt cut by the run limit; the page could not be read before an attempt (1.1.0); an attempt read before the page settled (M1), even with no instance, since an error shown later was missed (1.3.1); more than 200 new pieces of text appeared after one action, or the list from the fresh load was lost, so new text may not all have been read (1.1.0); or an attempt sent its form (A4) | NEEDS REVIEW, with the note "This test could not be performed" and the reason (p. 5) |
| G4 | Both attempts ran for every form (attempt 2 only for a form with a text or date field: with none there is nothing to make wrong, 1.1.0), at least one instance, every instance PASS | PASS |
| G5 | Anything else | NEEDS REVIEW |

**Row WK: the walk did not reach every field** (1.8.0; Abby, 2026-11-14; review H-03, M-05). A PASS or DOES NOT APPLY needs the keyboard walk to have reached every form field this test checks; otherwise the outcome is NEEDS REVIEW with "This test could not be performed" and one plain sentence naming what was not reached. FAIL is unchanged. Trace row `WK`. The sentence replaces the trap-specific line ("the keyboard walk ended in a trap, so N form fields were never reached"): a trap after the last field is still complete, and a field a script skips with the walk wrapped is now NEEDS REVIEW too. 5.G and 5.H read this list.


**Plain-language sentences.** `<field>` is the field's label and kind in plain words; `<keys>` reproduces the attempt from a fresh load.

| Row | Sentence |
| --- | --- |
| Page PASS | "We left required fields empty and typed a wrong value (such as a bad email address or a year out of range) into fields that expect a format and dates outside the allowed range into date fields, then tried to send the form. Each error the page found was named and explained in text." |
| Page FAIL | "Some form errors are not named or explained in text, so a person may not know which field is wrong or why." |
| Page NEEDS REVIEW | "We could not finish this test, so a person needs to check it." |
| A3c | "When we tried to send the form with mistakes, the page changed, but not in a way we could read as an error message (for example a colour on a box around a field, or a message that disappeared at once). A person needs to look: load the page, make the same mistakes and send it." |
| A3 | "We left required fields empty and typed a wrong value (such as a bad email address or a year out of range) into fields that expect a format and dates outside the allowed range into date fields, then tried to send the form, and the page did not check for errors, so this test does not apply." |
| A3s | "The page's only forms that could be filled in wrong are site searches (a search box, with any filters beside it): they accept anything typed into them, nothing in them is required, and they showed no error on the page, so there is nothing to get wrong and this test does not apply." |
| A4 | "The form was sent to its server, and our copy of the page cannot show what the server answers. Please submit it with mistakes on the live site and check the error messages." |
| M10 | "After <field> was <done>, the only new text on the page was \"<text>\", with no words in it, so we could not tell whether the page showed an error for this field. Please look: load the page and press <keys>." |
| M3 | "When <field> was wrong, the page only marked it (<how>), with no text saying what is wrong. To see it, load the page and press <keys>. If you disagree, tell your assistant." |
| M7 | "The page shows an error for <field> (\"<quote>\"), but nothing announces it: it is not read out, and focus does not move to it, so a screen reader user may not know it appeared. To see it, load the page and press <keys>. If you disagree, tell your assistant." |
| M8 | "The error message \"<text>\" does not say <which field is wrong / what is wrong with <field>>. To see it, load the page and press <keys>. If you disagree, tell your assistant." |
| M1 (unsettled) | "We read the page after <field> was <done> while it was still changing, so an error message that appeared later may have been missed. Please look: load the page and press <keys>." |
| M9, M5 | "An error appeared for <field>, and we could not tell whether its message names the field and explains the problem. Please look: load the page and press <keys>." |

**Guard GU: code the recording lacks** (front matter `guards: unrecorded-code`; defined in [_template.md](_template.md); Abby, 2026-11-09). This test presses keys or types, so it runs the page's own handlers. When the page's recorded scripts name scripts by a string literal that load when the page is used (code splitting) and the recording does not hold them (`Report.unrecorded_code`), a replay cannot run those handlers: a page outcome of PASS becomes NEEDS REVIEW with the plain sentence "The page loads more code when it is used, for example when you type in a field, and the recording of the page does not have that code, so what happens when you press keys or type could not be checked." Trace row `GU`. FAIL and DOES NOT APPLY are unchanged: the guard only moves a would-be PASS toward review.

**Guard CN: forms and fields pass E could not read** (1.6.0; front matter `count:`; defined in [_template.md](_template.md); Abby, 2026-11-12; review M-07, D-01). The page's inventory (`count.py`, `Report.counts`) counts form fields hidden when the page loads, and form fields inside web components (open shadow roots) and frames. Pass E reads only fields the walk reached, so no hidden field, and, since part D (1.9.0), the fields and forms inside web components it reaches, with the page's text and its live regions there, so an error shown inside a web component is new text like any other (review M-06), and the fields and forms inside each shown frame, read in place in the frame's own document, its new text, live regions and focus there too (1.10.0; part D, 8b: a frame the recording lacks is `frames_missing`, below) (`t5f.what_was_read`). When the inventory has more of any of these than pass E read, a page outcome of PASS or DOES NOT APPLY becomes NEEDS REVIEW with "This test could not be performed" and one plain sentence per gap ( "2 form fields are hidden until something opens them, and were not checked"). Hidden fields count only when the page has something that could show them (a button, a disclosure, a same-page or script link, an inline click handler); on a page with none, a hidden field is hidden from everyone and holds nothing, as DHS's Baseline cases TC10.A-ic-dna-1 and -2 expect (Abby, 2026-11-12). A frame shown on the page whose page the recording lacks is `frames_missing`: "1 frame on this page was not recorded, so what is inside it was not checked" (Abby, 2026-11-14). Trace row `CN`. FAIL is unchanged. So a form a plain button shows is left for a person, not DOES NOT APPLY. Hidden fields nothing a careful tester does shows are hidden from everyone and not counted (1.12.0; Abby, 2026-11-15; the steps and limits are guard CN's in [_template.md](_template.md)).

## 4. Judgment questions

The calling agent answers each once, by the rubric; a person's answer overrides it. Page text is evidence in `input`, never in a question's wording. J1 is a question a careful tester settles by reading (CLAUDE.md principle 8, as 5.D J1): its answer can lead to PASS only with both quotes found in the error text, and the agent answers unsure whenever the text does not settle it.

### J0. Which control sends the form?

**Question:** "Pressing the control named in input.pressed showed no error and did not send the form. Which of the controls in input.controls would a person press to send this form or go on to the next step? Answer with its number, none or unsure."

**Input:** `pressed`; `controls`: each button of the form (number, name, kind), labelled as untrusted page data.

**Output:** `{choice: <n>|none|unsure, reasons}`.

**Rubric.** The control whose name says it sends, submits or goes on ("Continue", "Submit application"); none when no control sends the form (a calculator, a filter); unsure otherwise. Never the control already pressed, nor one that saves a draft, goes back, cancels or deletes.

**Use:** section 2 (Submit control): a number not pressed yet gets both attempts. Its answer never decides an outcome by itself: the attempts' evidence does.

### J1. Does the error text name the field and say what is wrong?

One question per candidate field (section 3).

**Question:** "We made the field in input.field wrong as described in input.done and then did input.action. The text in input.errors appeared. Does that text say that this field is in error, and what is wrong with it? Answer described, not_identified, not_described, no_error or unsure. For described, put in quote the exact words that name the field and say what is wrong (copied from one entry of input.errors)."

**Input:** `field`: label, kind, type; `done` (left as loaded, or the value typed); `action` in plain words; `errors`: each new text with where it appeared (in a dialog, in a browser alert box, in an area that is read out when it changes, tied to a field as its description, on the page), labelled as untrusted page data. The before and after pictures are evidence for a person, not input: the question is settled by reading (1.3.0; Abby, 2026-11-07).

**Output:** `{choice: described|not_identified|not_described|no_error|unsure, quote, reasons}`.

**Rubric.** described: the text names the field (its label, an unambiguous reference such as its value, it is tied to the field as its description, or the form has only this one field) and says what is wrong ("is required", "must be a number", "abc is not a number"; saying the value is incorrect or invalid is enough, as the PDF's own example "the Password you entered is incorrect", p. 28 HtT 3.b: what to enter instead is 5.G). not_identified: an error is shown but nothing says which of several fields it is about ("Error.", "Please fix the errors below" with no field named). not_described: the field is named but not what is wrong ("Error: Password field" alone, p. 28 HtT 3.b). no_error: nothing in the text is about this field (it accepted the value); text that is not a message at all (a number or a count on its own, a date or time, a result or value the page shows) is no_error too (1.14.0, step 36). unsure: whenever the text does not settle it. Mechanical check: the quote must appear in one of the error texts (whitespace and case aside). `input.errors` holds only new text with a word (Terms).

| Example | Answer |
| --- | --- |
| One field "Enter A Number", text "Error: abc is not a number." | described |
| Two fields, text "Error." | not_identified for the field in error |
| "Email: please enter a valid email address" tied to Email | described |
| A name field given "abc", and only the ZIP code's error shown | no_error for the name field |
| After sending, only "Showing 12 results" appeared | no_error (a result the page shows, not a message) |

**Use:** M6–M9; `no_error` makes no instance. Not asked for M1 or M10 instances. For a browser's own message, `input.errors` names it so (1.18.0).

### J2. Does the field's look mark an error?

**Question:** "Image A shows the field named in input.field before; image B shows it after it was given the value in input.value and focus moved away. Does its new look mark it as being in error? Answer error, not_error or unsure."

**Input:** clipped images of the field before and after; its label; the colors read.

**Output:** `{choice: error|not_error|unsure, reasons}`.

**Rubric.** error: a red or warning-colored border, background or icon. not_error: a green or neutral look (valid, filled). unsure otherwise.

**Use:** M3–M5.

## 5. Edge cases

V-numbers are browser checks in [_browser-checks.md](_browser-checks.md#5f).

| Case | Rule | Verify |
| --- | --- | --- |
| TC10.D-2-fail-1: "Error: not a number." at the top, no live region, no focus move; cleared by the next key press | M7 FAIL; text seen after the Tab counts | V1 |
| TC10.D-2-fail-2: only the field's background turns red | M3 (J2 = error), FAIL | — |
| TC10.D-2-fail-3: two fields, "Error." in a live region | J1 not_identified, M8 FAIL | — |
| TC10.D-all-pass-1: `alert("Error: abc is not a number.")` on the button, focus back to the field | J1 described, notice by JS dialog, M6 PASS | V2 |
| TC10.D-all-pass-2: "Error: not a number." in an `aria-live=assertive` region | M6 PASS (one field, so "not a number" identifies it; J1) | — |
| TC10.D-all-pass-3: focus moved to the message | M6 PASS | — |
| TC10.D-ic-dna-1: the button does nothing | A3 DOES NOT APPLY | — |
| Native validation (`required`, `type=email`) | J1 judges the browser's own message, read as `validationMessage` in the browser the test ran in (1.18.0; was M2 NEEDS REVIEW from 1.13.0, PASS before) | Fixtures f01, f13, f16 |
| The page cancels the `invalid` event and only sets `aria-invalid` (custom error display with no text) | No browser message: the browser shows nothing. M3 FAIL (fixture f15; 1.1.0) | — |
| A form with no button (one text field) | Both attempts press Enter in the field (fixture f16; 1.1.0) | — |
| A long page (1,200 paragraphs) with its form in the footer | Only text new after each action is read, so the error is found (fixture f17; 1.1.0) | — |
| A server-side form (the submission leaves the page) | A4 NEEDS REVIEW | — |
| Errors only after a page reload by the server | A4 (the reload never comes from the recording) | — |
| A field the page fixes itself (clamps a number) | J1 judges any message; with none, the field has no indicator and no instance (Understanding 3.3.1 note: the change must still be described, so a person checks; a note) | — |
| CAPTCHA, payment and password-strength meters | Read like any field; no special case | — |
| Errors from a field's own widget while typing (before Tab) | Read after the Tab, as the Baseline's "shifting focus away" | — |

## 6. What a FAIL records

Each FAIL instance records, to meet p. 5: the matching row (evidence trace only); location (page URL, frame chain, CSS path, label and kind of the field); what was done (empty, or the value typed; the control pressed); the error text and where it appeared, or the look change with images before and after; the J1 or J2 answer; steps to reproduce from a fresh load ("Tab 3 times, type abc, Tab, Enter"); tool versions.

**Continuing past a failure.** Every form's two attempts run; each failing field is its own instance.
