"""Pass L: form components, their visible labels and ANDI's output, shared by
5.A and 5.C (specs/rules/5c-programmatic-label.md section 2). One fresh load
after the walk: inventory every form component of the top document, read
its label candidates, table headers and list context, focus each
data-entry field and take a clipped image of it with what is around it,
then inject the vendored ANDI and read its output. Fields that appear only
after interaction are read the same way at the end of 4.F's pass R and
5.D's fill pass replays (`read_revealed`). Facts only; no outcome is
decided here (CONTRIBUTING.md principle 2).
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlsplit

from pydantic import BaseModel, Field

from tobi508.andi import andi_output, inject_andi, install_andi_routes
from tobi508.browser import NavigationGuard
from tobi508.jslib import JSLIB, PATH_JS, FrameDoc, frame_docs
from tobi508.traverse import Session, screenshot

COMPONENT_MAX = 60
# The image and the nearby-text region around a field (5.A spec section 2).
LEFT, UP, RIGHT, DOWN = 240, 120, 160, 160
NEARBY_CHARS = 400
# Where a component's programmatic name comes from inside a web component.
AX_SOURCE = "accessibility tree"

_SHARED_JS = """
  const doc = document;
  const SEL = 'input,select,textarea,button,[role=button],[role=checkbox],[role=radio],[role=switch],' +
    '[role=combobox],[role=textbox],[role=searchbox],[role=slider],[role=spinbutton],[role=listbox]';
  const vis = (e) => !!(e && e.checkVisibility && e.checkVisibility({ visibilityProperty: true }));
  const shown = (e) => {
    if (!vis(e)) return false;
    const r = e.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) return false;
    const cs = getComputedStyle(e);
    if (parseFloat(cs.opacity) < 0.1) return false;
    if ((cs.clip || '').startsWith('rect(0') || (cs.clipPath || '').includes('inset(50%')) return false;
    return true;
  };
  // Visible text only (review H-01: words hidden with screen-reader-only CSS
  // or pushed off screen, and a wrapped select's options, are not a label's).
  const txt = (e) => J.text(e);
  // A button's words: its text, or an <input> button's value. A <button>'s
  // value is never shown (a Radix checkbox's value="on"; #137, round 2's 5340).
  const words = (o) => txt(o) || (o.tagName === 'INPUT' ? o.value || '' : '');
  const isOpt = (o) => {
    const t = (o.type || '').toLowerCase(), ro = o.getAttribute('role') || '';
    return t === 'radio' || t === 'checkbox' || ['radio', 'checkbox', 'switch'].includes(ro);
  };
  const isBtn = (o) => {
    const t = (o.type || '').toLowerCase();
    return o.tagName === 'BUTTON' || (o.tagName === 'INPUT' && ['submit', 'reset', 'button'].includes(t)) ||
      o.getAttribute('role') === 'button';
  };
  // A menu or disclosure button opens content; it does not act on form data.
  const isMenu = (o) => o.hasAttribute('aria-expanded') ||
    !['', 'false'].includes((o.getAttribute('aria-haspopup') || '').toLowerCase());
  // Inside open shadow roots too (part D): a web component's fields are
  // the page's fields.
  const comps =() => J.all(SEL).filter((el) => {
    if (el.closest('#ANDI508')) return false;
    const t = (el.type || '').toLowerCase();
    if (el.tagName === 'INPUT' && ['hidden', 'image'].includes(t)) return false;
    if (el.matches(':disabled') || el.getAttribute('aria-disabled') === 'true') return false;
    return vis(el);
  });
  const ids = (el, a) => (el.getAttribute(a) || '').split(/\\s+/).filter(Boolean)
    .map((id) => J.byId(el, id)).filter(Boolean);
  const labelEls = (el) => {
    const out = [...(el.labels ? Array.from(el.labels) : []), ...ids(el, 'aria-labelledby')];
    return out;
  };
  const groupEls = (el) => {
    const fs = el.closest('fieldset');
    const lg = fs && Array.from(fs.children).find((c) => c.tagName === 'LEGEND');
    if (lg) return [lg];
    const g = el.closest('[role=radiogroup],[role=group]');
    return g ? ids(g, 'aria-labelledby') : [];
  };
"""

COMPONENTS_JS = (
    "(function () {"
    + JSLIB
    + PATH_JS
    + _SHARED_JS
    + """
  const els = comps();
  window.__a11yLabelEls = els;
  const ownText = (li) => Array.from(li.childNodes).filter((n) => n.nodeType === 3)
    .map((n) => n.textContent).join(' ').replace(/\\s+/g, ' ').trim();
  // The text of the row a button sits in, without the button's own text: what
  // tells same-named buttons apart (5.C, fix 9b).
  const rowText = (el) => {
    const row = el.closest('li, tr, [role=row], [role=listitem], article');
    if (!row) return '';
    const own = txt(el);
    let t = (row.innerText || '').replace(/\\s+/g, ' ').trim();
    if (own && t.includes(own)) t = t.split(own).join(' ');
    return t.replace(/\\s+/g, ' ').trim().slice(0, 120);
  };
  const headers = (el) => {
    const cell = el.closest('td,th');
    if (!cell || !cell.closest('table')) return [];
    const out = [];
    const hdr = (cell.getAttribute('headers') || '').split(/\\s+/).filter(Boolean)
      .map((id) => J.byId(cell, id)).filter(Boolean);
    if (hdr.length) return hdr.map(txt).filter(Boolean);
    const tr = cell.parentElement, table = cell.closest('table');
    const rowTh = Array.from(tr.children).find((c) => c.tagName === 'TH' && c !== cell);
    if (rowTh) out.push(txt(rowTh));
    const idx = Array.from(tr.children).indexOf(cell);
    for (const row of Array.from(table.rows)) {
      if (row === tr) break;
      const c = row.children[idx];
      if (c && c.tagName === 'TH') { out.push(txt(c)); break; }
    }
    return out.filter(Boolean);
  };
  // The visible heading over an option (5.C 1.3.0): the nearest heading
  // before it in the page, inside its form (or its section or landmark).
  const HEAD = 'h1,h2,h3,h4,h5,h6,[role=heading]';
  const headingOf = (el) => {
    const scope = el.form || el.closest('form') ||
      el.closest('section,aside,nav,main,[role=region],[role=search],[role=complementary]') || J.scope(el);
    let best = null;
    for (const h of scope.querySelectorAll(HEAD)) {
      if (h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING && !h.contains(el) && vis(h)) best = h;
    }
    return best ? txt(best) : '';
  };
  // The heading sits directly over the option's set (5.C 1.7.0, M3h): no
  // visible text between the heading and the set's first option, so the
  // heading is the question the set answers, not a section title further up.
  const headingEl = (el) => {
    const scope = el.form || el.closest('form') ||
      el.closest('section,aside,nav,main,[role=region],[role=search],[role=complementary]') || J.scope(el);
    let best = null;
    for (const h of scope.querySelectorAll(HEAD)) {
      if (h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING && !h.contains(el) && vis(h)) best = h;
    }
    return best;
  };
  const headingDirect = (el, first) => {
    const h = headingEl(el);
    if (!h || headingEl(first) !== h) return false;
    const range = doc.createRange();
    range.setStartAfter(h); range.setEndBefore(first);
    const tw = doc.createTreeWalker(range.commonAncestorContainer, NodeFilter.SHOW_TEXT);
    for (let n = tw.nextNode(); n; n = tw.nextNode()) {
      if (!range.intersectsNode(n) || h.contains(n)) continue;
      const p = n.parentElement;
      if (!p || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE'].includes(p.tagName) || p.closest('#ANDI508')) continue;
      if (n.textContent.trim() && vis(p)) return false;
    }
    return true;
  };
  return els.map((el, i) => {
    const tag = el.tagName.toLowerCase(), type = (el.type || '').toLowerCase(), role = el.getAttribute('role') || '';
    const button = tag === 'button' || (tag === 'input' && ['submit', 'reset', 'button'].includes(type)) || role === 'button';
    const option = isOpt(el);
    // Options under one legend or group label, whatever their names: the
    // legend labels an option only when it is the set's only one (5.A 1.1.0).
    const cont = option ? el.closest('fieldset,[role=radiogroup],[role=group]') : null;
    const set_size = cont ? els.filter((o) => cont.contains(o) && isOpt(o)).length : 1;
    let group = null;
    if (type === 'radio' || type === 'checkbox') group = (el.form ? path(el.form) : '') + ':' + type + ':' + (el.name || path(el));
    else if (role === 'radio') { const g = el.closest('[role=radiogroup]'); group = g ? 'rg:' + path(g) : null; }
    const r = el.getBoundingClientRect();
    return {
      i, css: path(el), tag, type, role, button, option, group, set_size,
      // Where it is, and whether the page's inventory counts it as a field
      // (count.py; guard CN compares the two): radio groups once.
      where: J.where(el), host: J.hostOf(el), counted: J.field(el),
      radio_key: el.matches('input[type=radio]') && el.name ? (el.form ? 'f' : '') + el.name : null,
      form: (el.form || el.closest('form')) ? path(el.form || el.closest('form')) : '',
      // The page's header, a navigation region or the page's footer it sits
      // in, outermost (5.B 1.14.0, step 35a): on a page with no <form>, a
      // button there counts with a field only in the same one. A <header> or
      // <footer> inside an article, aside, main, nav or section is not the
      // page's.
      bar: (() => {
        let out = '';
        for (let n = el.parentElement; n; n = n.parentElement) {
          const t = n.tagName.toLowerCase(), r = n.getAttribute('role') || '';
          const page = (t === 'header' || t === 'footer') && !(n.parentElement && n.parentElement.closest('article,aside,main,nav,section'));
          if (t === 'nav' || ['navigation', 'banner', 'contentinfo'].includes(r) || page) out = path(n);
        }
        return out;
      })(),
      readonly: el.readOnly === true || el.getAttribute('aria-readonly') === 'true',
      required: el.required === true || el.getAttribute('aria-required') === 'true',
      labels: labelEls(el).map(txt).filter(Boolean),
      group_labels: groupEls(el).map(txt).filter(Boolean),
      placeholder: el.getAttribute('placeholder') || '',
      // A drop-down's shown option, and whether it is the first (5.A 1.19.0).
      shown_option: el.tagName === 'SELECT' && el.selectedOptions[0] ? (el.selectedOptions[0].text || '').trim().slice(0, 120) : '',
      shown_first: el.tagName === 'SELECT' && el.selectedIndex === 0,
      aria_label: el.getAttribute('aria-label') || '',
      title: el.getAttribute('title') || '',
      own_text: button ? words(el) : '',
      row_text: button ? rowText(el) : '',
      menu: button && isMenu(el),
      heading: isOpt(el) ? headingOf(el) : '',
      // Hidden from screen readers and out of the Tab order (5.C 1.8.0).
      aria_hidden: !!el.closest('[aria-hidden="true"]'),
      tabbable: el.tabIndex >= 0,
      heading_direct: (() => {
        if (!isOpt(el) || !el.name) return false;
        const first = els.find((o) => isOpt(o) && o.name === el.name && (o.form || null) === (el.form || null));
        return !!first && headingDirect(el, first);
      })(),
      table_headers: headers(el),
      list_text: Array.from((function* () { for (let li = el.closest('li'); li; li = li.parentElement && li.parentElement.closest('li')) yield li; })())
        .map(ownText).filter(Boolean),
      box: [Math.round(r.left + scrollX), Math.round(r.top + scrollY), Math.round(r.width), Math.round(r.height)],
    };
  });
})()"""
)

# Focus component i of the last COMPONENTS_JS read; what is visible around it.
FOCUS_JS = (
    "(function (i) {"
    + JSLIB
    + PATH_JS
    + _SHARED_JS
    + """
  const els = window.__a11yLabelEls || [];
  const el = els[i];
  if (!el) return null;
  el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
  try { el.focus({ preventScroll: true }); } catch (e) {}
  const vw = innerWidth, vh = innerHeight;
  // A checkbox or radio button the page's style hides and draws itself
  // (opacity 0, clipped, a pixel wide, off screen) is seen as its own label:
  // its label[for] is what people see and click (5.A 1.18.0, 5.B 1.16.0;
  // #137 step 35d, round 3's FITS verifier). Region and picture follow it.
  let anchor = el;
  const off = (b) => b.right <= 0 || b.bottom <= 0 || b.left >= vw || b.top >= vh;
  if (isOpt(el) && (!shown(el) || off(el.getBoundingClientRect()))) {
    const lab = Array.from(el.labels || []).find((l) => shown(l));
    if (lab) {
      lab.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
      if (!off(lab.getBoundingClientRect())) anchor = lab;
    }
  }
  const r = anchor.getBoundingClientRect();
  const reg = { l: Math.max(0, r.left - LEFT), t: Math.max(0, r.top - UP),
                r: Math.min(vw, r.right + RIGHT), b: Math.min(vh, r.bottom + DOWN) };
  const inReg = (b) => b.right > reg.l && b.left < reg.r && b.bottom > reg.t && b.top < reg.b;
  const mine = new Set([...labelEls(el), ...groupEls(el)]);
  const others = [];
  for (const o of els) {
    if (o === el) continue;
    others.push(o);
    for (const x of labelEls(o)) if (!mine.has(x)) others.push(x);
  }
  // Fieldsets that do not hold this field belong to other fields (their
  // legend and content); outside the field's form is not its cue.
  for (const fs of J.all('fieldset')) if (!fs.contains(el)) others.push(fs);
  const form = el.form || el.closest('form');
  const inOther = (n) => others.some((o) => o === n || o.contains(n)) || (form && !form.contains(n));
  const grp = groupEls(el);
  const labels = [...labelEls(el).map((l) => [l, false]), ...grp.map((l) => [l, true])].map(([l, g]) => ({
    text: txt(l), shown: shown(l) && inReg(l.getBoundingClientRect()), group: g }));
  // A button's text beside the field can label it (G167: a "Search" button
  // by a search box); kept apart, it is not the field's own text (5.C).
  // Only a button that acts on this field's form can label it: not one in
  // another form or outside the field's form, and not a menu or disclosure
  // button (a site header's "Explore" beside its search box; 5.A 1.2.0).
  const btns = [];
  for (const o of els) {
    if (o === el || !isBtn(o) || !shown(o) || !inReg(o.getBoundingClientRect())) continue;
    if ((form && !form.contains(o)) || (o.form && o.form !== form) || isMenu(o)) continue;
    const t = words(o);
    if (t && !btns.includes(t)) btns.push(t);
  }
  // Buttons with no text (an icon: a magnifier, a clear button) in the
  // field's input group (the same parent) or in its search form: a picture
  // may label the field, so M3 asks J1 instead of failing (5.A 1.5.0; fix 8).
  // The same filter as above: a menu button never counts.
  const srch = !!((form || el).closest('[role=search],search'));
  let icons = 0;
  // Text buttons there too (a search box's "Go"): any button that is part of
  // the field is a label provided, whatever it says (5.A 1.8.0; its words
  // are 5.B's).
  const attached = [];
  for (const o of els) {
    if (o === el || !isBtn(o) || !shown(o) || !inReg(o.getBoundingClientRect())) continue;
    if ((form && !form.contains(o)) || (o.form && o.form !== form) || isMenu(o)) continue;
    if (!(srch || o.parentElement === el.parentElement)) continue;
    const words_ = words(o);
    if (words_) { if (!attached.includes(words_)) attached.push(words_); } else icons++;
  }
  // A picture drawn inside the field itself: its own background image, or
  // an image whose centre lies in the field's box (a magnifier in a search
  // box; 5.A 1.18.0, #137 step 29). It may be the field's visible label.
  const fb = el.getBoundingClientRect();
  let inside = /url\(/.test(getComputedStyle(el).backgroundImage || '');
  if (!inside) for (const m of J.all('img,svg,[role=img]')) {
    if (el.contains(m) || !shown(m)) continue;
    const b = m.getBoundingClientRect();
    const mx = (b.left + b.right) / 2, my = (b.top + b.bottom) / 2;
    if (b.width < fb.width && mx > fb.left && mx < fb.right && my > fb.top && my < fb.bottom) { inside = true; break; }
  }
  // Pictures near the field, not another field's: one may be its label
  // (J1's "graphic"), so a field with one is never failed for having no text.
  let imgs = 0;
  for (const m of J.all('img,svg,[role=img],input[type=image]')) {
    if (el.contains(m) || inOther(m) || !shown(m) || !inReg(m.getBoundingClientRect())) continue;
    imgs++;
  }
  // An option's nearby text is its own row's (5.C 1.7.0, post-round 2 fix
  // 9c): text in a block that holds a link or another option, and not this
  // option, belongs to that block (a result card added inside a filter form:
  // "ID: 15116"). A question in a block of its own stays.
  const opt = isOpt(el);
  const otherRow = (p) => {
    let b = p;
    while (b.parentElement && !b.parentElement.contains(el)) b = b.parentElement;
    if (b.contains(el)) return false;
    if (b.matches('a[href]') || b.querySelector('a[href]')) return true;
    return els.some((o) => o !== el && isOpt(o) && b.contains(o));
  };
  const near = [];
  const cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
  // The page's text and its web components' (part D).
  J.texts(doc.body, (n) => {
    const p = n.parentElement;
    if (!p || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'OPTION', 'TEXTAREA'].includes(p.tagName)) return;
    if (p.closest('#ANDI508') || el.contains(p) || inOther(p) || !shown(p)) return;
    // Section headings need no association (5.C p. 27 Note 5): not field text.
    if (p.closest('h1,h2,h3,h4,h5,h6,[role=heading]')) return;
    const t = n.textContent.replace(/\\s+/g, ' ').trim();
    if (!t) return;
    const range = doc.createRange(); range.selectNodeContents(n);
    const b = range.getBoundingClientRect();
    if (!b.width || !inReg(b)) return;
    if (opt && otherRow(p)) return;
    near.push({ t, g: grp.some((x) => x.contains(p)),
                d: Math.hypot((b.left + b.right) / 2 - cx, (b.top + b.bottom) / 2 - cy) });
  });
  near.sort((a, b) => a.d - b.d);
  // Text the page's style draws (::before / ::after content: a red "*", a
  // "(required)"), which no text node holds (5.C 1.4.0). Quoted strings
  // only; counters, attr() and images are left out. Kept apart: 5.C counts
  // it as visible, 5.A and 5.B do not read it.
  const css = [];
  const root = form || J.scope(el);
  let seen = 0;
  for (const p of root.querySelectorAll('*')) {
    if (++seen > 3000) break;
    if (p === el || p.closest('#ANDI508') || inOther(p) || !shown(p)) continue;
    const b = p.getBoundingClientRect();
    if (!b.width || !inReg(b)) continue;
    for (const pseudo of ['::before', '::after']) {
      const cs = getComputedStyle(p, pseudo);
      if (!cs || cs.display === 'none' || cs.visibility === 'hidden') continue;
      const lit = (cs.content || '').match(/"(?:[^"\\\\]|\\\\.)*"/g);
      if (!lit) continue;
      const unq = (x) => x.slice(1, -1)
        .replace(/\\\\([0-9a-fA-F]{1,6}) ?/g, (_, h) => String.fromCodePoint(parseInt(h, 16)))
        .replace(/\\\\(.)/g, '$1');
      const t = lit.map(unq).join('').replace(/\\s+/g, ' ').trim();
      if (t && !css.some((x) => x.t === t)) {
        css.push({ t, d: Math.hypot((b.left + b.right) / 2 - cx, (b.top + b.bottom) / 2 - cy) });
      }
    }
  }
  css.sort((a, b) => a.d - b.d);
  // Visible labels of other fields in the region: a set of fields (a phone
  // number in three boxes) may share one label (F82); 5.A's J1 may quote them.
  const nbr = [];
  for (const o of els) {
    if (o === el) continue;
    for (const l of labelEls(o)) {
      const t = txt(l);
      if (t && shown(l) && inReg(l.getBoundingClientRect()) && !nbr.includes(t)) nbr.push(t);
    }
  }
  return {
    focused: J.active() === el,
    seen_as_label: anchor !== el,
    picture_inside: inside,
    labels, nearby: near.map((x) => x.t), nearby_other: nbr.slice(0, 6),
    nearby_own: near.filter((x) => !x.g).map((x) => x.t), nearby_buttons: btns.slice(0, 6), nearby_images: imgs, icon_buttons: icons, attached_buttons: attached.slice(0, 6),
    nearby_css: css.slice(0, 6).map((x) => x.t),
    placeholder_shown: !!el.getAttribute('placeholder') && !el.value,
    // Viewport coordinates: a viewport screenshot's clip is relative to it.
    clip: { x: reg.l, y: reg.t, width: Math.max(1, reg.r - reg.l), height: Math.max(1, reg.b - reg.t) },
  };
})""".replace("LEFT", str(LEFT))
    .replace("UP", str(UP))
    .replace("RIGHT", str(RIGHT))
    .replace("DOWN", str(DOWN))
)


class Comp(BaseModel):
    n: int
    css: str
    # "light": the page's own document; "shadow": inside a web component
    # (an open shadow root), whose tag is `host` (part D).
    where: str = "light"
    host: str = ""
    # Inside a frame: the iframe elements' CSS paths, top first (the walk's
    # frame chain), the frame's address and title. Pass L reads a frame on a
    # page of its own (TT 12.D), so `css` is its path in
    # the frame's document.
    frame_chain: list[str] = Field(default_factory=list)
    frame_url: str = ""
    frame_title: str = ""
    # The page's inventory counts it as a field (count.py, `J.field`); radio
    # buttons by group, as the inventory counts them.
    counted: bool = False
    radio_key: str | None = None
    tag: str = ""
    type: str = ""
    role: str = ""
    button: bool = False
    option: bool = False
    group: str | None = None
    form: str = ""  # form owner's path; "" outside any form (5.B)
    # Outside any form: the page's header, navigation region or footer it
    # sits in, outermost ("" if none; 5.B 1.14.0, step 35a)
    bar: str = ""
    set_size: int = 1  # options under the same legend or group label
    readonly: bool = False
    required: bool = False
    labels: list[str] = Field(default_factory=list)
    group_labels: list[str] = Field(default_factory=list)
    placeholder: str = ""
    # A drop-down: the text of the option it shows, and whether that is its
    # first option (5.A 1.19.0: a prompt such as "Choose a file format").
    shown_option: str = ""
    shown_first: bool = False
    aria_label: str = ""
    title: str = ""
    own_text: str = ""
    row_text: str = ""  # a button: the text of the row it sits in, without its own
    menu: bool = False  # a menu or disclosure button (aria-expanded, aria-haspopup)
    # A press only shows and hides content: a second press restores it
    # (reveal.toggles; 5.B 1.17.0). None: not tried.
    toggles: bool | None = None
    heading: str = (
        ""  # an option's nearest visible heading in its form or section (5.C)
    )
    # The heading sits directly over the option's set: no visible text
    # between it and the set's first option (5.C M3h)
    heading_direct: bool = False
    aria_hidden: bool = False  # itself or an ancestor has aria-hidden="true"
    tabbable: bool = True  # tabIndex >= 0 (in the sequential focus order)
    table_headers: list[str] = Field(default_factory=list)
    list_text: list[str] = Field(default_factory=list)
    # With focus (data-entry fields only)
    focused: bool | None = None
    label_shown: list[dict[str, Any]] = Field(default_factory=list)
    nearby: list[str] = Field(default_factory=list)
    nearby_other: list[str] = Field(default_factory=list)  # other fields' labels
    nearby_own: list[str] = Field(default_factory=list)  # nearby, minus the legend
    nearby_buttons: list[str] = Field(default_factory=list)  # buttons' text nearby
    nearby_images: int = 0  # pictures nearby that are not another field's
    # Buttons with no text in the field's input group or search form (5.A M3)
    icon_buttons: int = 0
    # Text of buttons with words in the field's input group or search form
    attached_buttons: list[str] = Field(default_factory=list)
    # Text drawn by CSS (::before / ::after) nearby: 5.C counts it as shown
    nearby_css: list[str] = Field(default_factory=list)
    # A checkbox or radio button the page's style hides, pictured and read
    # from its shown label[for] (5.A 1.18.0, 5.B 1.16.0).
    seen_as_label: bool = False
    # A picture is drawn inside the field (its background image, or an image
    # over its box): it may be its label (5.A 1.18.0).
    picture_inside: bool = False
    # A frame field's picture was taken in the frame on its page (True), or
    # could not be (False; no picture then); None outside frames (5.A 1.18.0).
    pictured_in_place: bool | None = None
    # The page's visible text beside the frame, in the picture's region;
    # also added at the end of `nearby` (5.A 1.18.0).
    beside_frame: list[str] = Field(default_factory=list)
    placeholder_shown: bool = False
    image: str | None = None
    # name, desc, group, dangers, warnings; inside a web component, which
    # ANDI does not analyse, Chrome's accessibility tree's name and
    # description instead, with source "accessibility tree"
    andi: dict[str, Any] | None = None
    origin: str = "load"  # or how a replay revealed it
    tab_index: int | None = None  # P1 step index, when it is a walk stop

    @property
    def entry(self) -> bool:
        """A data-entry field (5.A): takes input; not a button, not read-only."""
        return not self.button and not self.readonly

    @property
    def kind(self) -> str:
        if self.button:
            return "button"
        if self.option:
            return self.type or self.role or "option"
        if self.tag == "select":
            return "drop-down"
        return self.role or (
            "text field" if self.tag in ("input", "textarea") else self.tag
        )


class LabelsPass(BaseModel):
    components: list[Comp] = Field(default_factory=list)
    andi_ran: bool = False
    andi_version: str | None = None
    andi_aborted: list[str] = Field(default_factory=list)
    incomplete: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    revealed_from: list[str] = Field(default_factory=list)
    # What this pass read, by the page inventory's keys (count.py; guard CN):
    # the page's document and its web components, not frames, and no
    # editable areas; hidden fields only those an opened section showed.
    read: dict[str, dict[str, int]] = Field(default_factory=dict)


def _norm(t: str) -> str:
    return " ".join((t or "").split())


async def read_session(
    ctx, s: Session, origin: str, images: bool, tag: str
) -> LabelsPass:
    """Inventory, focus reads and images, then ANDI, on one session (its
    page is changed by ANDI: call this last on a session)."""
    out = LabelsPass()
    page = s.page
    try:
        got = await s.traversal.reader.evaluate_top(COMPONENTS_JS)
    except Exception as exc:
        out.incomplete.append(
            f"The form fields could not be read ({type(exc).__name__})."
        )
        return out
    # Pass L reads the page's frames as pages of their own (labels_pass).
    # On a replay that revealed content they are not read: say so, never
    # treat them as absent.
    framed = 0
    for fr in page.frames[1:] if origin != "load" else []:
        try:
            framed += await fr.evaluate(
                "document.querySelectorAll('input:not([type=hidden]),select,textarea,button').length"
            )
        except Exception:
            continue
    if framed:
        out.incomplete.append(
            f"{framed} form field(s) or button(s) inside frames were not checked."
        )
    for c in got or []:
        out.components.append(
            Comp(
                n=len(out.components) + 1,
                origin=origin,
                **{k: v for k, v in c.items() if k not in ("i", "box")},
            )
        )
    if len(out.components) > COMPONENT_MAX:
        out.incomplete.append(
            f"The page has {len(out.components)} form fields and buttons; only the first {COMPONENT_MAX} were checked."
        )
        out.components = out.components[:COMPONENT_MAX]
    for i, c in enumerate(out.components):
        if not c.entry:
            continue
        if ctx.out_of_time():
            out.incomplete.append(
                "The run time limit was reached before every form field was looked at."
            )
            break
        try:
            r = await s.traversal.reader.evaluate_top(f"{FOCUS_JS}({i})")
        except Exception:
            r = None
        if not r:
            continue
        c.focused = r.get("focused")
        c.label_shown = r.get("labels") or []
        c.placeholder_shown = bool(r.get("placeholder_shown"))
        near, total = [], 0
        for t in r.get("nearby") or []:
            if total >= NEARBY_CHARS:
                break
            near.append(t)
            total += len(t)
        c.nearby = near
        c.nearby_other = r.get("nearby_other") or []
        c.nearby_own = r.get("nearby_own") or []
        c.nearby_buttons = r.get("nearby_buttons") or []
        c.nearby_images = r.get("nearby_images") or 0
        c.icon_buttons = r.get("icon_buttons") or 0
        c.attached_buttons = r.get("attached_buttons") or []
        c.nearby_css = r.get("nearby_css") or []
        c.seen_as_label = bool(r.get("seen_as_label"))
        c.picture_inside = bool(r.get("picture_inside"))
        if images:
            try:
                ctx.shots.mkdir(parents=True, exist_ok=True)
                p = ctx.shots / f"5a-{tag}-{c.n}.png"
                await screenshot(
                    page, path=str(p), clip=r["clip"], animations="disabled"
                )
                c.image = p.resolve().relative_to(ctx.rel.resolve()).as_posix()
            except Exception:
                c.image = None
    # Inside a web component ANDI analyses nothing (checked 2026-11-14): the
    # name and description come from Chrome's accessibility tree, the tree a
    # screen reader reads (5.C Terms, ANDI output).
    for i, c in enumerate(out.components):
        if c.where != "shadow":
            continue
        try:
            ax = await s.traversal.reader.ax_top(f"(window.__a11yLabelEls || [])[{i}]")
        except Exception:
            ax = None
        if ax is not None:
            c.andi = {
                **ax,
                # ANDI's group label is the legend or the group's label;
                # the same read here (`group_labels`).
                "group": " ".join(c.group_labels),
                "dangers": [],
                "warnings": [],
                "source": AX_SOURCE,
            }
    # ANDI last: it changes the page.
    if ctx.third_party is not None:
        try:
            # Mark each component before ANDI wraps the page (its wrapper
            # changes CSS paths that do not start at an id): match by mark.
            await s.traversal.reader.evaluate_top(
                "(window.__a11yLabelEls || []).forEach((e, i) => e.setAttribute('data-a11y-c', String(i)))"
            )
            out.andi_aborted = await install_andi_routes(
                s.traversal.context, ctx.third_party
            )
            out.andi_version = await inject_andi(page, ctx.third_party)
            await page.wait_for_timeout(500)
            rows = await andi_output(page)
            if rows is not None:
                out.andi_ran = True
                by_mark = {r.get("mark"): r for r in rows if r.get("mark") is not None}
                for i, c in enumerate(out.components):
                    if c.where != "shadow":
                        c.andi = by_mark.get(str(i))
        except Exception as exc:
            out.notes.append(f"ANDI could not run on this page ({type(exc).__name__}).")
    return out


async def _read_frames(ctx, s: Session, docs: list[FrameDoc], lp: LabelsPass) -> None:
    """Each frame the page shows, opened as a page of its own on this replay
    and read like the page: the inventory, the visible labels, the pictures
    and ANDI (TT 12.D "test in new tab"; Appendix D; Abby, 2026-11-14: ANDI
    inside an embedded frame is not accurate). Only addresses this replay
    showed as frames (principle 5's frame-page exception); at most
    `FRAME_PAGES_MAX`. A frame not read is said, never left out."""
    from tobi508.traverse import open_session

    guard = NavigationGuard.of(s.traversal.context)
    context = s.traversal.context
    skipped = 0
    for k, d in enumerate(d for d in docs if d.shown and not d.missing and d.url):
        if ctx.out_of_time() or guard is None or not guard.allow_frame_page(d.url):
            skipped += 1
            continue
        page = None
        try:
            page = await context.new_page()
            await guard.goto(page, d.url)

            async def opener(p=page):
                return context, p

            fs = await open_session(opener, ctx.quiet_ms)
            got = await read_session(ctx, fs, "load", True, f"lf{k + 1}")
        except Exception:
            skipped += 1
            continue
        finally:
            if page is not None:
                await page.close()
        for c in got.components:
            lp.components.append(
                c.model_copy(
                    update={
                        "n": len(lp.components) + 1,
                        "frame_chain": d.chain,
                        "frame_url": d.url,
                        "frame_title": d.title,
                    }
                )
            )
        lp.incomplete += [
            f"In the frame {frame_name(d.title, d.url)}: {x}" for x in got.incomplete
        ]
        lp.notes += [
            f"In the frame {frame_name(d.title, d.url)}: {x}" for x in got.notes
        ]
        if ctx.third_party is not None and not got.andi_ran:
            lp.incomplete.append(
                f"ANDI could not run in the frame {frame_name(d.title, d.url)}."
            )
    await _picture_in_place(ctx, lp)
    if skipped:
        lp.incomplete.append(
            f"{skipped} frame{'' if skipped == 1 else 's'} could not be opened as a "
            "page of its own, so the form fields inside "
            f"{'it' if skipped == 1 else 'them'} were not checked."
        )


# Visible text of the top document (not inside its frames) in a region of the
# window: the words beside a frame (5.A 1.18.0). Headings are left out, as
# FOCUS_JS leaves them out.
BESIDE_FRAME_JS = """(function (reg) {
  const out = [];
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const p = n.parentElement;
    if (!p || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'OPTION'].includes(p.tagName)) continue;
    if (p.closest('h1,h2,h3,h4,h5,h6,[role=heading]')) continue;
    if (!p.checkVisibility || !p.checkVisibility({ visibilityProperty: true })) continue;
    const t = n.textContent.replace(/\\s+/g, ' ').trim();
    if (!t) continue;
    const rg = document.createRange(); rg.selectNodeContents(n);
    const b = rg.getBoundingClientRect();
    if (!b.width) continue;
    if (b.right > reg.l && b.left < reg.r && b.bottom > reg.t && b.top < reg.b) out.push(t);
  }
  return out.slice(0, 6);
})"""


# What to picture for a style-hidden option: its first shown label (FOCUS_JS).
SHOWN_LABEL_JS = """(el) => Array.from(el.labels || []).find((l) => {
  const b = l.getBoundingClientRect();
  return l.checkVisibility({ visibilityProperty: true }) && b.width >= 4 && b.height >= 4;
}) || el"""


async def _picture_in_place(ctx, lp: LabelsPass) -> None:
    """Picture each frame field where people see it: in the frame on its page
    (5.A 1.18.0; #137 step 37). The frame opened alone (above) is still what
    is read, ANDI included; only the picture changes, for every frame field,
    so the judge sees the text beside the frame whatever it then answers
    (round 2's 4914, 5340, 5144). One fresh load of the page; a field not
    found there, or one there was no time for, keeps no picture, never the
    frame-alone one. A frame is found by its place in the page and its
    address: two frames can have one address."""
    from tobi508.traverse import open_session

    framed = [c for c in lp.components if c.frame_chain and c.entry and c.image]
    for c in framed:
        # The path of the frame-alone picture: it goes unless replaced below.
        c.image = None
        c.pictured_in_place = False
    if not framed or ctx.out_of_time():
        return
    s = await open_session(ctx.new_page, ctx.quiet_ms)
    try:
        page = s.page
        vw, vh = page.viewport_size["width"], page.viewport_size["height"]
        docs = await frame_docs(page)
        for c in framed:
            if ctx.out_of_time():
                break
            same = [d for d in docs if d.url == c.frame_url]
            here = [d for d in same if d.chain == c.frame_chain]
            # Its place changed on this load: only an address no other frame
            # has still says which frame it is.
            doc = here[0] if here else same[0] if len(same) == 1 else None
            fr = doc.frame if doc else None
            box = None
            if fr is not None:
                try:
                    h = await fr.query_selector(c.css)
                    if h is not None:
                        await h.scroll_into_view_if_needed(timeout=2000)
                        await h.focus()
                        await page.wait_for_timeout(100)
                        if c.seen_as_label:
                            # The page's style hides the option: people see
                            # its label (35d), in a frame too.
                            h = (
                                await h.evaluate_handle(SHOWN_LABEL_JS)
                            ).as_element() or h
                            await h.scroll_into_view_if_needed(timeout=2000)
                        box = await h.bounding_box()  # in the page's window
                except Exception:
                    box = None
            if not box:
                continue
            left = max(0.0, box["x"] - LEFT)
            top = max(0.0, box["y"] - UP)
            right = min(float(vw), box["x"] + box["width"] + RIGHT)
            bottom = min(float(vh), box["y"] + box["height"] + DOWN)
            reg = {"l": left, "t": top, "r": right, "b": bottom}
            try:
                beside = await s.traversal.reader.evaluate_top(
                    f"{BESIDE_FRAME_JS}({json.dumps(reg)})"
                )
            except Exception:
                beside = None
            c.beside_frame = [t for t in beside or [] if t not in c.nearby][:6]
            c.nearby = c.nearby + c.beside_frame
            try:
                p = ctx.shots / f"5a-lp-{c.n}.png"
                await screenshot(
                    page,
                    path=str(p),
                    clip={
                        "x": left,
                        "y": top,
                        "width": max(1.0, right - left),
                        "height": max(1.0, bottom - top),
                    },
                    animations="disabled",
                )
                c.image = p.resolve().relative_to(ctx.rel.resolve()).as_posix()
                c.pictured_in_place = True
            except Exception:
                c.image = None
    finally:
        await s.close()


def frame_name(title: str, url: str) -> str:
    """How a person is told which frame: its title, and its host."""
    host = urlsplit(url).hostname or url
    return f"'{title}' ({host})" if title else f"at {host}"


def wanted(ctx) -> bool:
    return bool({"5.A", "5.B", "5.C"} & set(ctx.selected))


async def read_revealed(ctx, s: Session, origin: str) -> bool | None:
    """At the end of a replay that revealed content (4.F pass R, 5.D pass F,
    reveal.py): read its form components with ANDI, for 5.A-5.C (spec 5.C
    section 2, fields revealed by interaction). Only when one of them runs in
    this call (None: not asked); call it last on the session (ANDI changes
    the page). True when read, False when it could not be."""
    if not wanted(ctx):
        return None
    if ctx.out_of_time():
        return False
    try:
        got = await read_session(
            ctx, s, origin, True, f"r{len(ctx.cache.get('labels-revealed', [])) + 1}"
        )
    except Exception:
        return False
    ctx.cache.setdefault("labels-revealed", []).append(got)
    return True


def _signature(c: Comp) -> tuple:
    """What makes a control the same control across opened states."""
    return (
        tuple(c.frame_chain),
        c.tag,
        c.type,
        c.role,
        c.own_text,
        c.row_text,
        tuple(c.labels),
        tuple(c.group_labels),
        c.heading,
        c.aria_label,
        (c.andi or {}).get("name") if isinstance(c.andi, dict) else None,
    )


async def labels_pass(ctx, walk) -> LabelsPass:
    """Pass L, once per call (5.A and 5.C both read it)."""
    if "labels-pass" in ctx.cache:
        return ctx.cache["labels-pass"].model_copy(deep=True)
    from tobi508.traverse import open_session

    s = await open_session(ctx.new_page, ctx.quiet_ms)
    try:
        # The frames as loaded, before ANDI changes the page.
        try:
            docs = await frame_docs(s.traversal.page)
        except Exception:
            docs = []
        lp = await read_session(ctx, s, "load", True, "l")
        await _read_frames(ctx, s, docs, lp)
    finally:
        await s.close()
    seen = {(tuple(c.frame_chain), c.css) for c in lp.components}
    # The same control read in another opened state has another path (a list
    # that grew above it moved its position): it is the same control when its
    # kind, text, group, heading and row are the same. Compared with what was
    # read before that state, so identical controls inside one state stay.
    sigs = {_signature(c) for c in lp.components}
    for extra in ctx.cache.get("labels-revealed", []):
        fresh: set[tuple] = set()
        for c in extra.components:
            sig = _signature(c)
            if (tuple(c.frame_chain), c.css) in seen or sig in sigs:
                continue
            seen.add((tuple(c.frame_chain), c.css))
            fresh.add(sig)
            lp.components.append(c.model_copy(update={"n": len(lp.components) + 1}))
            if c.origin not in lp.revealed_from:
                lp.revealed_from.append(c.origin)
        sigs |= fresh
    if walk is not None:
        # The first time the walk reached it: the walk goes round to the
        # first stop again, which is not how a person reaches it.
        idx: dict[tuple, int] = {}
        for i, st in enumerate(walk.p1.steps):
            if st.stop.kind == "element":
                idx.setdefault((tuple(st.stop.frame_chain), st.stop.css_path), i)
        for c in lp.components:
            c.tab_index = idx.get((tuple(c.frame_chain), c.css))
        # Step 22 (plan after round 3, cause 2): pass L read the page as it
        # loaded and found no field, but the walk counted fields later (the
        # page draws itself after load): never "no form fields".
        n = walk.fields_after
        if n and not any(c.entry for c in lp.components):
            lp.incomplete.append(
                f"The page drew {n} form field{'' if n == 1 else 's'} after it "
                "loaded, after we had read its labels, so they were not checked."
            )
    lp.read = {"page": what_was_read(lp, ctx.cache.get("count"))}
    ctx.cache["labels-pass"] = lp
    return lp.model_copy(deep=True)


def what_was_read(lp: LabelsPass, count) -> dict[str, int]:
    """Pass L's reading by the inventory's keys. Fields inside web components
    are those it read on the page as loaded, counted as the inventory counts
    them (radio groups once). Hidden fields are matched by path: one is read
    when an opened section showed it and it was read."""
    opened = {c.css for c in lp.components if c.origin != "load"}
    hidden = set(count.hidden_field_paths) if count is not None else set()
    shadow = {
        c.radio_key or f"#{c.n}"
        for c in lp.components
        if c.where == "shadow"
        and c.counted
        and c.origin == "load"
        and not c.frame_chain
    }
    framed = {
        (tuple(c.frame_chain), c.radio_key or f"#{c.n}")
        for c in lp.components
        if c.frame_chain and c.counted and c.origin == "load"
    }
    return {
        "fields.shadow": len(shadow),
        "fields.frames": len(framed),
        "contenteditable": 0,
        "fields_hidden": len(hidden & opened),
    }
