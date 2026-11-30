# Costas — photography

Portfolio site built with [Hugo](https://gohugo.io) and the [Bridget](https://github.com/Sped0n/bridget) theme, deployed to GitHub Pages on every push to `main`.

## Πώς προσθέτω φωτογραφίες

1. Στο Lightroom Classic κάνε Export τις 4–5 αστέρια φωτογραφίες του project: JPEG, sRGB, Long Edge 2500 px, Quality 80.
2. Βάλε τα JPEG μέσα στον φάκελο του project, π.χ. `content/Greece/`. Η σειρά ακολουθεί το όνομα αρχείου, οπότε ονόμασέ τα `01.jpg`, `02.jpg` κ.λπ.
3. Commit και push. Σε 1–2 λεπτά το site ενημερώνεται μόνο του.

## Νέο project

Αντέγραψε έναν φάκελο (π.χ. `content/Utrecht/`), άλλαξε στο `index.md` τα `url`, `identifier`, `title` και το `weight` (σειρά στο μενού). Το `identifier` πρέπει να είναι ίδιο με το όνομα του φακέλου.

## Τοπική προεπισκόπηση

```bash
brew install hugo go
hugo server
```
