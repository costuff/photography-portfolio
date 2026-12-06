# Costas — photography & writing

Το site στο https://costuff.work. Φτιαγμένο με [Hugo](https://gohugo.io) και μια προσαρμοσμένη έκδοση του theme [Bridget](https://github.com/Sped0n/bridget) στο `themes/bridget`. Self-hosted σε Raspberry Pi στο σπίτι. Δες «Δημοσίευση» πιο κάτω.

## Τι έχει

| Σελίδα | Τι είναι | Φάκελος |
|---|---|---|
| Greece, Utrecht | Galleries. Όταν ανοίγεις μια φωτογραφία, φαίνονται ISO, f, ταχύτητα, mm | `content/Greece/` κ.λπ. |
| Stories | Κείμενα, με ή χωρίς φωτογραφίες | `content/writing/<όνομα>/` |
| Visual | Visual stories: σειρά φωτογραφιών με λίγες γραμμές κειμένου ανάμεσα | `content/series/<όνομα>/` |
| About | Λίγα λόγια, gear, το Pushed B&W recipe | `content/About/index.md` |
| Contact | Email, Instagram (ρυθμίζονται στο `config/_default/params.toml`) | `content/Contact/index.md` |

## Export από Lightroom Classic

- File Settings: JPEG, Quality 80, sRGB
- Image Sizing: Long Edge 2500 px
- **Metadata: All Except Camera Raw Info.** Χωρίς αυτό χάνονται τα ISO/f/shutter και δεν εμφανίζονται στο site.
- Ονόματα αρχείων `01.jpg`, `02.jpg`… γιατί η σειρά ακολουθεί το όνομα.

## Νέο gallery

Αντέγραψε τον φάκελο `content/Utrecht/` και άλλαξε στο `index.md` τα `url`, `identifier` (ίδιο με το όνομα του φακέλου) και `title`. Τα `weight` του μενού πρέπει να είναι 1, 2, 3… χωρίς κενά, οπότε μετακίνησε και τα υπόλοιπα.

## Νέο story / visual story

```bash
hugo new content writing/nychterini-volta/index.md
hugo new content series/sunday-market/index.md
```

Βάλε τις φωτογραφίες στον ίδιο φάκελο με το `index.md`. Μέσα στο κείμενο: `{{</* photo src="01.jpg" caption="..." */>}}`. Για visual story γράφεις τη σειρά των καρέ στο `frames:`. Όταν είναι έτοιμο, σβήσε το `draft: true`.

## Τοπική προεπισκόπηση

```bash
brew install hugo go
hugo server -D
```

## Αλλαγές στο theme

Ό,τι είναι σε `themes/bridget/assets/` χρειάζεται rebuild: `cd themes/bridget && pnpm install && pnpm vite`, και commit του φακέλου `bundled/`.

## Δημοσίευση (Raspberry Pi)

Ένα push στο `main` **δεν** αλλάζει το live site. Μόνο ελέγχει ότι το site χτίζεται (workflow *Build check*).
Για να βγει νέα έκδοση, βάζεις major version tag:

```bash
git tag v1.0.0     # μετά v2.0.0, v3.0.0 …
git push origin v1.0.0
```

1. Το GitHub Action *Release site* χτίζει το site και το ανεβάζει ως `site.tar.gz` σε GitHub Release.
2. Το Raspberry Pi ελέγχει κάθε 2 λεπτά για νέο release, το κατεβάζει, ελέγχει το checksum και αλλάζει έκδοση ατομικά (χωρίς downtime).
3. Ο Caddy σερβίρει το `/srv/photo-site/current` με HTTPS για το costuff.work.

Το Pi κάνει μόνο εξερχόμενες κλήσεις στο GitHub, οπότε δεν χρειάζεται κανένα token ούτε self-hosted runner.

### Πρώτη ρύθμιση στο Pi

```bash
git clone https://github.com/costuff/photography-portfolio
cd photography-portfolio/deploy/pi
sudo ./install.sh
```

Για να φτάνει το site από το internet υπάρχουν δύο δρόμοι:

- **Cloudflare Tunnel (προτείνεται):** δεν ανοίγεις πόρτες στο router και δεν φαίνεται η IP του σπιτιού. Το domain πρέπει να είναι στο Cloudflare DNS. Στο `Caddyfile` αλλάζεις την πρώτη γραμμή σε `:8080` και στρέφεις το tunnel στο `http://localhost:8080`.
- **Port forwarding:** 80 και 443 από το router προς το Pi, A record του costuff.work στην IP σου (με dynamic DNS αν αλλάζει). Ο Caddy βγάζει μόνος του το HTTPS certificate.

## Φωτογραφίες και ιστορίες από τον δίσκο

Αντί να μπαίνουν οι φωτογραφίες στο git, το Pi μπορεί να τις παίρνει από τον δίσκο του Mac mini:
share `ExtHDD-8TB` (σαν guest, **μόνο για ανάγνωση**), φάκελος `Photography/Website`.
Γράφεις και αντιγράφεις εκεί από το Finder. Ούτε git ούτε tag.

```
Photography/Website/
  galleries/Greece/01.jpg, 02.jpg …     ένα gallery ανά φάκελο, μπαίνει στο μενού
  galleries/Greece/gallery.md           προαιρετικό: title, weight (σειρά στο μενού), κείμενο
  stories/nychterini-volta/story.md     κείμενο + οι φωτογραφίες του στον ίδιο φάκελο
  visual/sunday-market/story.md         visual story + τα καρέ του
  _drafts/                              δεν δημοσιεύεται ποτέ
```

`story.md`: ό,τι θες στην αρχή, όλα προαιρετικά (χωρίς title παίρνει το όνομα του φακέλου, χωρίς date την ημερομηνία του αρχείου):

```markdown
---
title: Νυχτερινή βόλτα
date: 2026-11-20
place: Utrecht
description: Μια πρόταση για τη λίστα
cover: 01.jpg
---

Το κείμενο. Φωτογραφία μέσα στο κείμενο:

{{< photo src="01.jpg" caption="Λεζάντα" >}}
```

Για visual story μπαίνει και `frames:` όπως στο `archetypes/series.md`, αλλιώς δείχνει όλες τις φωτογραφίες κατά όνομα.
Αν υπάρχει έστω ένα gallery στον δίσκο, τα galleries του δίσκου αντικαθιστούν τα Greece/Utrecht του repo. Stories, Visual, About, Contact μένουν μετά στο μενού.

Πώς δουλεύει: κάθε 2 λεπτά ο updater κοιτάει τον δίσκο. Όταν κάτι άλλαξε και ο φάκελος έχει μείνει ήσυχος για 2 λεπτά
(για να μη χτίσει μισοαντιγραμμένα αρχεία), κάνει αντίγραφο στο Pi, παίρνει τον κώδικα του τελευταίου release tag,
χτίζει με Hugo και αλλάζει έκδοση ατομικά. Η έκδοση λέγεται π.χ. `v1.0.0+3f9a1c2b7d` (tag + αποτύπωμα του περιεχομένου).
Νέο tag στο GitHub ξαναχτίζει με το ίδιο περιεχόμενο. Αν το Mac mini είναι κλειστό, το site μένει όπως ήταν
και χτίζεται από το τελευταίο αντίγραφο. Αν το build αποτύχει (π.χ. `photo` με αρχείο που δεν υπάρχει),
μένει live η προηγούμενη έκδοση και το λάθος φαίνεται στο `journalctl -u photo-site-update`.

Ενεργοποίηση στο Pi (μία φορά, μετά το `install.sh`):

```bash
cd ~/photography-portfolio && git pull
cd deploy/pi && sudo ./install.sh && sudo ./enable-drive.sh
```

Επιστροφή σε σκέτα releases: `sudo rm /etc/photo-site.conf`.

### Χρήσιμα

```bash
journalctl -u photo-site-update -f          # τι κάνει ο updater
cat /srv/photo-site/current/VERSION         # ποια έκδοση είναι live
sudo -u photosite /usr/local/bin/update-site.sh   # έλεγχος τώρα, χωρίς αναμονή
```

**Rollback:** κρατιούνται οι 3 τελευταίες εκδόσεις στο `/srv/photo-site/releases/`.
`sudo ln -sfn /srv/photo-site/releases/v1.0.0 /srv/photo-site/current`. Ο updater θα ξαναβάλει την τελευταία στον επόμενο έλεγχο, οπότε για μόνιμο rollback σβήσε το release στο GitHub ή βγάλε νέο tag (με τον δίσκο: βγάλε ή διόρθωσε το αρχείο στον δίσκο).

Για ξαναχτίσιμο υπάρχοντος tag: Actions → Release site → Run workflow.
