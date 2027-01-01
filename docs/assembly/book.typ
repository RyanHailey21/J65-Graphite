// Typst counterpart of docs/j65.sty for both print and offline reading.
#let book = json("book.json")
#let navy = rgb("102f43")
#let blue = rgb("126567")
#let gray = rgb("496476")
#let orange = rgb("f39a35")
#let count = book.pages.len()
#let width = 468pt
#set document(title: book.title + " • " + book.edition, author: "Engineering")
#set page(paper: "us-letter", margin: 1in, numbering: "1", number-align: center)
#set text(font: "New Computer Modern", size: 11pt, fill: navy, lang: "en", hyphenate: false)
#set par(leading: 5pt, spacing: 5pt)

#let pos(x, y, body) = place(top + left, dx: x * 1pt, dy: y * 1pt, body)
#let centerline(y, body) = pos(0, y, box(width: width, align(center, body)))
#let hr(x, y, w, t: 0.5pt) = pos(x, y, line(length: w * 1pt, stroke: t + navy))
#let title(s) = {
  centerline(0, text(size: 19pt, weight: "bold", s))
  hr(0, 27, 468)
}
#let tag(letter) = circle(radius: 8pt, fill: navy, inset: 0pt,
  align(center + horizon, text(size: 9pt, weight: "bold", fill: white, letter)))
#let running(section) = {
  pos(0, -32, text(size: 9pt, style: "italic", fill: gray, book.title + " · " + book.edition))
  pos(0, -32, box(width: width, align(right, text(size: 9pt, style: "italic", fill: gray, section))))
}
#let heading(s) = text(weight: "bold", fill: blue, s)
#let cell(x, y, limit, body) = pos(x, y, context {
  assert(measure(body).width <= limit * 1pt, message: "Table text too long: " + repr(body))
  body
})
#let swatch(color) = box(baseline: 0.5pt, circle(radius: 4pt, fill: color, stroke: none))

#title(book.title + " — Assembly guide")
#centerline(42, text(style: "italic", book.edition + " · " + book.subtitle))
#pos(18, 72, block(width: 432pt, book.scope))
#centerline(110, image("cover.svg", width: 408pt, height: 352pt, fit: "contain"))
#centerline(467, text(size: 10pt)[#book.title (#book.edition). #h(3pt) #text(fill: gray)[CAD #book.hash]])
#let sections = book.pages.map(p => p.section).dedup()
#let section-pitch = calc.min(16, 112 / sections.len())
#hr(0, 500, 222, t: 0.8pt)
#pos(0, 507, heading("Assembly sequence"))
#pos(150, 507, box(width: 72pt, align(right, heading("Steps"))))
#hr(0, 522, 222)
#for (i, part) in sections.enumerate() {
  let y = 531 + i * section-pitch
  let first = book.pages.position(p => p.section == part)
  let total = book.pages.filter(p => p.section == part).len()
  pos(0, y, part)
  pos(150, y, box(width: 72pt, align(right, if total == 1 { str(first + 1) } else {
    str(first + 1) + "–" + str(first + total)
  })))
}
#hr(0, 527 + sections.len() * section-pitch, 222, t: 0.8pt)
#pos(254, 507, heading("Reading the figures"))
#pos(254, 532, [#swatch(orange) #h(3pt) Parts to add])
#pos(254, 552, [#swatch(rgb("adbfce")) #h(3pt) Installed parts])
#pos(254, 576, block(width: 214pt, text(size: 10pt)[
  Letters mark one example. #if book.pages.any(p => p.repeat > 1) [Use *per drive* quantities once for J1 and again for J2. ]A *fit print* is a substitute. Fabricate *custom* parts.
  #if book.hardware.len() > 0 { [See p. #(count + 2) for hardware totals.] }
]))
#for (i, p) in book.pages.enumerate() {
  pagebreak()
  if "card" in p {
    running(p.section + " · bench only")
    centerline(-14, text(size: 12pt, weight: "bold", fill: blue)[Step #(i+1)])
    pos(-47, 1, image(p.card, width: 562pt))
    continue
  }
  running(if p.repeat > 1 { p.section + " · quantities per drive · build " + str(p.repeat) } else { p.section })
  title([#text(fill: blue)[Step #(i+1).] #p.title])

  // The SVG and its label anchors share the same 532 by 315 coordinate system.
  let scale = 468 / 532
  pos(0, 40, image(p.id + ".svg", width: width))
  for chip in p.chips {
    pos(chip.x * scale - 8, 40 + chip.y * scale - 8, tag(chip.letter))
  }
  pos(0, 331, block(width: width)[*Figure #(i+1).* #p.body])

  let rows = p.parts.len()
  let pitch = calc.min(37, 181 / rows)
  hr(0, 390, 302, t: 0.8pt)
  pos(0, 398, heading("Ref."))
  pos(59, 398, heading("Component / specification"))
  pos(222, 398, heading("Source"))
  pos(269, 398, box(width: 33pt, align(right, heading(if p.repeat > 1 { "Each" } else { "Qty." }))))
  hr(0, 414, 302)
  for (k, part) in p.parts.enumerate() {
    let y = 415 + (k + 0.5) * pitch
    pos(2, y - 8, tag(part.letter))
    let h = calc.min(pitch - 2, 32)
    if part.image != "" {
      pos(22, y - h/2, image(part.image, width: 33pt, height: h * 1pt, fit: "contain"))
    }
    cell(59, y - 9, 159, text(size: 10pt, weight: "bold", part.label))
    cell(59, y + 2, 159, text(size: 8.8pt, fill: gray, part.spec))
    cell(222, y - 3, 55, text(size: 9pt, fill: if part.route == "Off-the-shelf" { navy } else { blue }, part.route))
    pos(270, y - 4, box(width: 31pt, align(right, str(part.qty))))
  }
  let end = 416 + rows * pitch
  hr(0, end, 302, t: 0.8pt)
  if p.inset != "" {
    let detail = p.detail != ""
    let mid = (390 + calc.max(end, 530)) / 2
    pos(316, mid - 62, image(p.id + "-inset.svg", width: 152pt, height: 105pt, fit: "contain"))
    pos(316, mid + 39, box(width: 152pt, align(center, text(size: 9pt, style: "italic")[
      #p.inset#if detail { [ · #text(fill: blue)[→ #p.detail ←]] }
    ])))
  }
  pos(0, calc.max(end, 530) + 17, block(width: width)[#heading("Check.") #p.check])
}
#for (index, stock) in book.hardware.enumerate() {
  pagebreak()
  running("Hardware")
  title("Off-the-shelf hardware" + if book.hardware_titles.len() > 0 {
    " — " + book.hardware_titles.at(index)
  } else { "" })
  pos(0, 43, block(width: width, text(size: 10pt)[
    Installed quantities by specification. Dimensions are in mm. Bearings use bore × outside diameter × width.
    AF means across flats. PCD means pitch circle diameter.
  ]))
  hr(0, 80, 468, t: 0.8pt)
  pos(0, 88, heading("Specification"))
  pos(309, 88, heading("Steps"))
  pos(430, 88, box(width: 34pt, align(right, heading("Qty."))))
  hr(0, 104, 468)
  for (k, part) in stock.enumerate() {
    let y = 112 + k * 14
    cell(0, y, 300, text(size: 10pt, part.spec))
    cell(309, y, 119, text(size: 10pt, fill: gray, part.steps))
    pos(430, y, box(width: 37pt, align(right, text(size: 10pt, str(part.qty)))))
  }
  let end = 113 + stock.len() * 14
  hr(0, end, 468, t: 0.8pt)
  if index == book.hardware.len() - 1 and book.notes != "" {
    pos(0, end + 14, block(width: width, text(size: 10pt)[#heading("Before ordering.") #book.notes]))
  }
}
