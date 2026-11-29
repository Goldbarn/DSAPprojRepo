// Build: typst compile report/MS2report.typ. The text lives in MS2report.md; this file only sets the layout.
#import "@preview/cmarker:0.1.6"

#set document(title: "Keyed Text Watermarking: Milestone 2 Report", author: ("Rowan Ess", "Austin Sternberg", "Will Nahra"))
#set page(paper: "us-letter", margin: 1in, numbering: "1")
#set text(font: "Times New Roman", size: 11pt)
#set par(justify: true, leading: 0.6em, spacing: 0.9em)
#show heading: set text(size: 12pt)
#show heading: set block(above: 1.1em, below: 0.6em)
#show raw: set text(size: 10pt)
#show link: set text(fill: rgb("#1a5fb4"))
#set table(stroke: 0.5pt + rgb("#c9c9c9"), inset: 4pt)
#show table: set text(size: 9pt)
#show table: set par(justify: false)

#align(center)[
  #block(below: 0.8em, text(size: 16pt, weight: "bold")[Keyed Text Watermarking: Milestone 2 Report])
  Rowan Ess, Austin Sternberg, Will Nahra

  #link("https://github.com/Goldbarn/DSAPprojRepo")
]

#cmarker.render(read("MS2report.md"))
