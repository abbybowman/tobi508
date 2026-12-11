---
tt_test: 5.H
tt_name: 3.3.4-error-prevention
spec_version: 1.11.1
guards: unrecorded-code
count: forms_with_button, fields_hidden, fields.shadow, fields.frames, frames_missing
source: DHS Section 508 Conformance Test Process for Web (Trusted Tester) v5.1.3, April 2024
owner: Abby Bowman
---

# Rules spec: Test 5.H (3.3.4-error-prevention)

The tool gives each page one 5.H outcome: PASS, FAIL, DOES NOT APPLY or NEEDS REVIEW. It never emits NOT TESTED (p. 6).

**Citations.** Printed pages 30–31 of TT 5.1.3 (text also in `tt://5.1.3/tests/5.H`). Identify Content, p. 30: "multi-page forms" that result in legal commitments or financial transactions, modify or delete user-controllable data in a data storage system, or submit user test responses; none: DNA. Applicability: DNA "if the form is only on one page OR does not do any of the following upon submission" (legal or financial obligations; modify or delete user-controlled data; submit test responses). HtT 1: "Complete the required form fields with intentional errors and submit the content." ER (any): the user can reverse the submission (1); is presented with an option to review, confirm and correct before finalizing (2); the page checks data for input errors and allows correction (3). Notes: "Because the user can review a one-page form before pressing the submit button on the page, another review mechanism is not required"; user-controllable data per Understanding 3.3.4 (mass loss such as deleting a record; not each save).

**Other sources.** [Understanding 3.3.4](https://www.w3.org/WAI/WCAG22/Understanding/error-prevention-legal-financial-data.html): legal commitments are "transactions where the person incurs a legally binding obligation or benefit" (marriage license, stock trade, will, loan, contract); input errors include information "omitted by the user" or outside "the required data format or values"; examples: an order summary to inspect and confirm or change; a stock sale alert with cancel or confirm. [G98](https://www.w3.org/WAI/WCAG22/Techniques/general/G98) (review and confirm; return to previous steps; a summary before committing), [G99](https://www.w3.org/WAI/WCAG22/Techniques/general/G99) (deleted data can be recovered), [G164](https://www.w3.org/WAI/WCAG22/Techniques/general/G164) (a stated period to cancel or change an order), [G155](https://www.w3.org/WAI/WCAG22/Techniques/general/G155) (a confirm checkbox beside the submit button: unticked, the input is rejected and the user prompted to review), [G168](https://www.w3.org/WAI/WCAG22/Techniques/general/G168) (a confirmation request naming the action, which can be confirmed or cancelled). No ACT rule; no DHS data. ICT Testing Baseline 3.1 10.G-ErrorPrevention: "Complete the form components necessary to submit. Include errors"; at least one of reversible, checked, confirmed; advisory: a simple one-page form needs no other review. Baseline Alignment TC10.G (six one-page scripted order forms): Baseline expects PASS or FAIL on them; the TT makes a one-page form DNA, and the TT governs (Abby, 2026-11-02), so ours are DNA except where the page itself shows a step (TC10.G-2.c: "Add to Cart" shows a cart to review before "Submit Payment").

**Terms.** *Error pass E*: [5f-error-identification.md](5f-error-identification.md) section 2 (HtT 1 exactly: attempt 1 presses the submit control as loaded, attempt 2 with wrong values; reads before and after). 5.H reads it from the run cache; it presses nothing of its own (1.5.0: it reads 5.F's list of what was not tested too, so a form whose only pressed control may not send it, 5.F's M-01 sentence, is NEEDS REVIEW here as there). A *consequence hint*: the tested page's text, a form's button names or field labels contain pay, payment, purchase, order, checkout, cart, buy, donate, transfer, credit card, card number, agree, terms, sign and submit, delete, remove, exam, quiz, test answers, legal, contract, application, or (1.1.0, Abby 2026-11-02: changes to saved data and benefits) update, change, save changes, apply, claim, renew, enroll, withdraw, deposit. The page's text is all of its visible text, not only the first 60 strings J1 sees (1.1.0). A form *shows a step* when submitting it shows another stage before the end (a summary or review with a further submit control, "Step 2 of 3", a "Next" or "Continue" control), or the page says it is one step of several. *Checked* (Abby, 2026-11-02): after a pass E submit that stayed on the form (not sent, and the form still there: at least one of its fields is shown and every field that was shown before still is, so a next step that hides the first step's fields is not the form and its "required" text is not a check; 1.1.0, and 1.4.0 for shown: review M-08, which had counted a hidden field as there) the page showed new error text (error, invalid, required, must, incorrect, missing, "please enter/select/choose/provide"), an alert with such words, or native validation (`invalid` events).

**Terms for row WK.** A form field is *reached* when P1 stopped on it (not read-only, not disabled; a radio group once; P2's stops are not read by this test, since its fields come from P1). The *fields to reach* are the form fields the page has when P1 ended (`PassResult.form_fields_end`: rendered, not disabled, not read-only; a radio group once). A pass that ended in a trap, a loop, a cap or out of time matters here only through what is left unreached. The sentence is built by `walk.field_coverage`, for example: "The keyboard reached 1 of the 2 form fields on this page, so 1 was not checked. Tab got stuck at "Search" (textbox)." It names only what ran.

## 1. Applicability

| # | Evidence | Outcome | Source |
| --- | --- | --- | --- |
| A1 | Pass E found no form with a submit control | DOES NOT APPLY | p. 30 Identify Content |
| A2 | Pass E did not run or could not read the forms, or it is incomplete (a cut walk, a form in a frame or over the cap, an unread or capped read: 5.F's G3 notes) and no hint was found (1.1.0) | NEEDS REVIEW | Spec rule |
| A3 | No consequence hint, and pass E read every form and the page (an incomplete pass E is A2: NEEDS REVIEW, 1.1.0) | DOES NOT APPLY, with a note naming what was looked for | p. 30 Applicability (Abby, 2026-11-02: no sign of legal, financial, data or test consequences) |
| J1? | A hint, J1 not answered | NEEDS REVIEW | Open question |
| A4 | J1 = not_consequential or one_page | DOES NOT APPLY | p. 30 Applicability (Abby, 2026-11-02: the TT governs over Baseline TC10.G) |
| A5 | J1 = unsure | NEEDS REVIEW | Spec rule |
| A6 | J1 = multi_step | Applies; go to section 3 | |

**A site search is never what makes pass E incomplete** (1.11.0; #137 step 30, Abby 2026-11-29). A form 5.F's A3s calls a site search (a search box with any filters beside it, nothing required or limited) sets up no obligation and changes no stored data, so whether the control the tool pressed sends it does not leave pass E incomplete (A2). Round 3's search results page was A2 for "Published Date may not be the submit control" (keyed DNA).

## 2. Evidence to collect

Error pass E (5.F; cached; run by 5.H if 5.F is not selected). **Hidden forms** (1.9.0; Abby, 2026-11-15, roadmap step 6e): the inventory's forms with a button that pass E did not take, and its hidden form fields pass E did not reach (`Count.form_paths`, `hidden_field_paths`), are read on one fresh load, from the page's elements, without opening or submitting anything (`t5h.read_hidden_forms`): each form's field names (`aria-label`, `aria-labelledby`, its label, placeholder, title, name), its buttons and its own words (scripts left out); a hidden field outside any form is read alone with the words around it. They join the consequence hint and J1's input as forms marked hidden and not submitted. A careful tester answers 5.H's applicability (TT p. 30 Identify Content: a form's legal, financial, data or test consequences) by opening the panel and reading the form; submitting it is not needed for that. Such a form is never an instance of section 3 on its own evidence: it has no after-submit view, so J2 is unsure (M4). For J1 and J2: the page's visible text (first 60 strings), each form's fields and buttons, and per attempt what appeared after submitting (new text, alerts, whether it was sent, where focus went), with pass E's before and after images.

**Time budget:** none beyond pass E (measured 0.1 s on both budget pages, 2026-11-02).

## 3. Mechanical checks

The instance is the form J1 named (or every hinted form).

**3a. Instance rules (first match wins)**

| # | Evidence pattern | Instance outcome | Source |
| --- | --- | --- | --- |
| M1 | Checked | PASS | p. 31 ER 3 |
| J2? | J2 not answered | NEEDS REVIEW | Open question |
| M2 | J2 = review_step or reversible | PASS | p. 31 ER 1, 2 |
| M3 | J2 = none | FAIL | p. 31 ER |
| M4 | Anything else (J2 unsure, the page left on submit and nothing could be seen) | NEEDS REVIEW | Spec rule |

**3b. Page outcome (first match wins)**

| # | Evidence pattern | Page outcome |
| --- | --- | --- |
| G1 | Section 1 gives DOES NOT APPLY or NEEDS REVIEW | That outcome |
| G2 | Any instance is FAIL | FAIL |
| G3 | Any instance is NEEDS REVIEW | NEEDS REVIEW, with the note "This test could not be performed" and the reason (p. 5) |
| G4 | Every instance is PASS | PASS |

**Row WK: the walk did not reach every field** (1.6.0; Abby, 2026-11-14; review H-03, M-05). A PASS or DOES NOT APPLY needs the keyboard walk to have reached every form field this test checks; otherwise the outcome is NEEDS REVIEW with "This test could not be performed" and one plain sentence naming what was not reached. FAIL is unchanged. Trace row `WK`. 5.H reads 5.F's whole list (A2), so its sentence is 5.F's.


**Plain-language sentences.**

| Row | Sentence |
| --- | --- |
| A1 | "This page has no form to submit, so this test does not apply." |
| A3 | "No form on this page looks like it makes a payment, a legal agreement, a change to saved data or a test submission, so this test does not apply." |
| A4 | "This form either has no such consequences or is completed on one page, where people can review it before submitting, so this test does not apply." |
| M1 | "The form checks what was entered and lets people fix mistakes before it is sent." |
| M2 | "People can review and change their answers before the final submission (or undo it afterwards)." |
| M3 | "After submitting, the form neither lets people review their answers first, nor undo the submission, nor checks for mistakes." |

**Guard GU: code the recording lacks** (front matter `guards: unrecorded-code`; defined in [_template.md](_template.md); Abby, 2026-11-09). This test presses keys or types, so it runs the page's own handlers. When the page's recorded scripts name scripts by a string literal that load when the page is used (code splitting) and the recording does not hold them (`Report.unrecorded_code`), a replay cannot run those handlers: a page outcome of PASS becomes NEEDS REVIEW with the plain sentence "The page loads more code when it is used, for example when you type in a field, and the recording of the page does not have that code, so what happens when you press keys or type could not be checked." Trace row `GU`. FAIL and DOES NOT APPLY are unchanged: the guard only moves a would-be PASS toward review.

**Guard CN: forms and fields pass E could not read** (1.3.0; front matter `count:`; defined in [_template.md](_template.md); Abby, 2026-11-12; review M-07, M-02, D-01). The page's inventory (`count.py`, `Report.counts`) counts forms with a button (a `form` holding any button, whether or not it has a field: "Delete my account"), form fields hidden when the page loads, and form fields inside web components (open shadow roots) and frames. Pass E reads a form when pass E took it (matched by path; a form with no field the walk reached is not taken), only fields the walk reached, so no hidden field, and, since part D (1.7.0), the fields and forms inside web components it reaches, with the page's text and its live regions there, so an error shown inside a web component is new text like any other (review M-06), and the fields and forms inside each shown frame, read in place in the frame's own document, its new text, live regions and focus there too (1.8.0; part D, 8b: a frame the recording lacks is `frames_missing`, below) (`t5f.what_was_read`), plus, for 5.H only, the forms and hidden fields read for applicability (1.9.0; section 2). When the inventory has more of any of these than were read, a page outcome of PASS or DOES NOT APPLY becomes NEEDS REVIEW with "This test could not be performed" and one plain sentence per gap ( "1 form with a button was not tested", "2 form fields are hidden until something opens them, and were not checked"). Hidden fields count only when the page has something that could show them (a button, a disclosure, a same-page or script link, an inline click handler); on a page with none, a hidden field is hidden from everyone and holds nothing, as DHS's Baseline cases TC10.A-ic-dna-1 and -2 expect (Abby, 2026-11-12). A frame shown on the page whose page the recording lacks is `frames_missing`: "1 frame on this page was not recorded, so what is inside it was not checked" (Abby, 2026-11-14). Trace row `CN`. FAIL is unchanged. Since 1.9.0 a form a plain button shows is read for applicability: with no consequence hint it is DOES NOT APPLY (A3); with one, J1 is asked. Hidden fields nothing a careful tester does shows are hidden from everyone and not counted (1.10.0; Abby, 2026-11-15; the steps and limits are guard CN's in [_template.md](_template.md)).

## 4. Judgment questions

J1 and J2 are settled by looking (AGENTS.md principle 8); the agent answers unsure whenever the evidence does not settle it.

### J1. Does this form have consequences, and is it more than one step?

**Question:** "input.page_text is the page's text; input.forms lists its forms with their fields and buttons and what appeared after the tool submitted each one with wrong or empty values (after_submit). Does a form make a payment or purchase, create a legal agreement, change or delete saved account data, or submit test answers? If so, does completing it take more than one step (a review or summary stage, 'Step 1 of 3', a Next or Continue button), or is it all on one page and sent at once? Answer multi_step, one_page, not_consequential or unsure, and put the form's number in element."

**Output:** `{choice: multi_step|one_page|not_consequential|unsure, element, reasons}`.

**Input** (1.9.0): a form read for applicability only (section 2, hidden forms) has `hidden: "not shown when the page loaded; not submitted"` and `words` (its own text), and no `after_submit`.

**Rubric.** not_consequential: search, newsletter sign-up, contact or feedback forms, filters, logins. one_page: a consequential form whose submit button finishes it, with no stage in between. multi_step: a summary or review stage appears after the first button, or the page says it is one step of several. unsure: whenever the evidence does not settle it.

### J2. After submitting, can people review or undo?

Asked when J1 = multi_step and the form was not checked.

**Question:** "For form input.form, input.after_submit is what appeared after the tool submitted it, and input.alerts any dialog it showed. Does it show a review or confirmation stage before the final submission (a summary with a way to change the answers, an 'Are you sure?' confirmation, or a box to tick confirming the entries are correct: review_step), or a way to cancel or undo the submission afterwards, or a stated period to cancel (reversible), or neither (none)? Answer review_step, reversible, none or unsure."

**Output:** `{choice: review_step|reversible|none|unsure, reasons}`.

**Rubric.** review_step: a summary of the entries with a Change, Edit or Back control and a separate final submit (G98); a confirmation that names the action and lets people confirm or cancel it ([G168](https://www.w3.org/WAI/WCAG22/Techniques/general/G168)); or a required box to tick confirming the entries are correct, without which the form is not sent ([G155](https://www.w3.org/WAI/WCAG22/Techniques/general/G155)). reversible: a Cancel order or Undo control, a refund or cancellation period stated on the page. none: a final confirmation only ("non-refundable", "your card has been charged"). unsure: whenever it does not settle it.

## 5. Edge cases

| Case | Rule |
| --- | --- |
| Submitting leaves the page (a server step not in the recording) | The after-submit view is empty: J2 unsure, NEEDS REVIEW (M4) |
| Checked on one attempt, not the other | M1: checked is enough (ER 3) |
| Several hinted forms | J1 names the form; the others are not tested |

## 6. What a FAIL records

The form (fields, buttons), J1 and J2 with reasons, pass E's attempts (values, what appeared, sent), images.
