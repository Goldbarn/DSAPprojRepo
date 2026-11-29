// Build from the repository root: typst compile --root . report/contributions.typ
// The text is the "Contribution statement" section of README.md; this file only sets the layout.
#import "@preview/cmarker:0.1.6"

#set document(title: "Keyed Text Watermarking: Contribution Statement", author: ("Rowan Ess", "Austin Sternberg", "Wil Nahra"))
#set page(paper: "us-letter", margin: 1in, numbering: "1")
#set text(font: "Times New Roman", size: 11pt)
#set par(justify: false, leading: 0.6em, spacing: 0.9em)
#show heading: set text(size: 12pt)
#show heading: set block(above: 1.1em, below: 0.6em)
#show link: set text(fill: rgb("#1a5fb4"))
#set table(stroke: 0.5pt + rgb("#c9c9c9"), inset: 5pt)
#show table: set text(size: 9.5pt)

#align(center)[
  #block(below: 0.8em, text(size: 16pt, weight: "bold")[Keyed Text Watermarking: Contribution Statement])
  Rowan Ess, Austin Sternberg, Wil Nahra

  #link("https://github.com/Goldbarn/DSAPprojRepo")
]

#cmarker.render(read("../README.md").split("## Contribution statement").at(1))
