# Costas — photography & writing

Το site στο https://costuff.work. Φτιαγμένο με [Hugo](https://gohugo.io) και μια προσαρμοσμένη έκδοση του theme [Bridget](https://github.com/Sped0n/bridget) στο `themes/bridget`. Self-hosted σε Raspberry Pi στο σπίτι. Δες «Δημοσίευση» πιο κάτω.

## Περιεχόμενο

**Φωτογραφίες, galleries, ιστορίες, visual stories, πρόχειρα: όλα στον
[Οδηγό περιεχομένου](docs/content-guide.md).** Είναι ο μόνος οδηγός. Το ίδιο κείμενο υπάρχει και δίπλα στις
φωτογραφίες σου, ως `HOWTO.md` στον φάκελο `Photography/Website` του δίσκου, μαζί με φακέλους `example-…`
που δείχνουν κάθε δυνατότητα στην πράξη.

Όταν αλλάζεις τον οδηγό: άλλαξε το `docs/content-guide.md` και τρέξε `deploy/publish-guide.sh`
για να ενημερωθεί και το `HOWTO.md` στον δίσκο.

Στο repo μένουν μόνο ό,τι δεν είναι περιεχόμενο του δίσκου: About (`content/About/index.md`),
Contact (`content/Contact/index.md`, email στο `config/_default/params.toml`), σχέδιο και ρυθμίσεις.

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

## Περιεχόμενο από τον δίσκο (λειτουργία)

Το Pi παίρνει το περιεχόμενο από τον δίσκο του Mac mini: share `ExtHDD-8TB`, φάκελος `Photography/Website`,
σαν guest με `smbclient`, και **δεν γράφει ποτέ** στον δίσκο. Τι μπαίνει στον φάκελο: [Οδηγός περιεχομένου](docs/content-guide.md).

Κρατάει μόνο `.jpg` `.jpeg` `.png` `.webp` και `.md` (όχι RAW/TIFF/βίντεο). Τα πρωτότυπα της μηχανής γίνονται
αντίγραφο εργασίας έως 3000 px, JPEG q90, με όλο το EXIF (Pillow), οπότε το Pi δεν κρατάει τα 13 MB.
Οι αλλαγές ελέγχονται με το μέγεθος και την ώρα του πρωτότυπου (`drive-copy/.manifest.json`), άρα τίποτα
δεν ξανακατεβαίνει ούτε ξαναμικραίνει χωρίς λόγο.

Πώς δουλεύει: κάθε 2 λεπτά ο updater παίρνει τη λίστα των αρχείων από τον δίσκο. Όταν κάτι άλλαξε και ο φάκελος
έχει μείνει ήσυχος για 2 λεπτά (για να μη χτίσει μισοαντιγραμμένα αρχεία), κατεβάζει **μόνο** τα νέα ή αλλαγμένα αρχεία
στο αντίγραφό του, τα μικραίνει (και σβήνει όσα έσβησες), παίρνει τον κώδικα του τελευταίου release tag, χτίζει με Hugo και αλλάζει
έκδοση ατομικά. Οι μικρότερες εκδόσεις των φωτογραφιών κρατιούνται, οπότε σε κάθε build μετατρέπονται μόνο οι καινούργιες. Η έκδοση λέγεται π.χ. `v1.0.0+3f9a1c2b7d` (tag + αποτύπωμα του περιεχομένου).
Νέο tag στο GitHub ξαναχτίζει με το ίδιο περιεχόμενο. Αν το Mac mini είναι κλειστό, το site μένει όπως ήταν
και χτίζεται από το τελευταίο αντίγραφο. Αν το build αποτύχει (π.χ. `photo` με αρχείο που δεν υπάρχει),
μένει live η προηγούμενη έκδοση και το λάθος φαίνεται στο `journalctl -u photo-site-update`.

Ενεργοποίηση στο Pi (μία φορά, μετά το `install.sh`):

```bash
cd ~/photography-portfolio && git pull
cd deploy/pi && sudo ./install.sh && sudo ./enable-drive.sh
```

Επιστροφή σε σκέτα releases: `sudo rm /etc/photo-site.conf`.

### Χώρος στο Pi

Όλα είναι στο `DATA_DIR` (στο `/etc/photo-site.conf`, αρχικά `/srv/photo-site`): `drive-copy/` (οι φωτογραφίες σου, έως 3000 px), `hugo-resources/` (οι μικρότερες εκδόσεις), `releases/` (οι 2 τελευταίες εκδόσεις του site, που μοιράζονται
με hard links ό,τι είναι ίδιο), `code/`. Μετά από κάθε build το log γράφει πόσο χώρο πιάνουν.
Χοντρικά: ~1,2 MB ανά φωτογραφία στο αντίγραφο + ~0,5 MB για τις εκδόσεις του site. 1.000 φωτογραφίες ≈ 1,7 GB, 10.000 ≈ 17 GB.

Μεταφορά σε εξωτερικό δίσκο (π.χ. USB SSD στο `/mnt/ssd`):

```bash
sudo systemctl stop photo-site-update.timer
sudo mkdir -p /mnt/ssd/photo-site
sudo rsync -aH /srv/photo-site/ /mnt/ssd/photo-site/      # -H κρατάει τα hard links
sudo chown -R photosite:photosite /mnt/ssd/photo-site
sudo sed -i 's|^DATA_DIR=.*|DATA_DIR=/mnt/ssd/photo-site|' /etc/photo-site.conf
sudo ln -sfn /mnt/ssd/photo-site/releases/$(cat /srv/photo-site/current/VERSION) /srv/photo-site/current
sudo systemctl start photo-site-update.timer
```

Ο Caddy συνεχίζει να σερβίρει το `/srv/photo-site/current`, που απλά δείχνει στον νέο δίσκο.
Όταν όλα δουλεύουν, σβήσε τα παλιά: `sudo rm -rf /srv/photo-site/{drive-copy,hugo-resources,hugo-cache,releases,code}`.

### Χρήσιμα

```bash
journalctl -u photo-site-update -f          # τι κάνει ο updater
cat /srv/photo-site/current/VERSION         # ποια έκδοση είναι live
sudo -u photosite /usr/local/bin/update-site.sh   # έλεγχος τώρα, χωρίς αναμονή
```

**Rollback:** κρατιούνται οι 2 τελευταίες εκδόσεις στο `releases/` του `DATA_DIR`.
`sudo ln -sfn /srv/photo-site/releases/v1.0.0 /srv/photo-site/current`. Ο updater θα ξαναβάλει την τελευταία στον επόμενο έλεγχο, οπότε για μόνιμο rollback σβήσε το release στο GitHub ή βγάλε νέο tag (με τον δίσκο: βγάλε ή διόρθωσε το αρχείο στον δίσκο).

Για ξαναχτίσιμο υπάρχοντος tag: Actions → Release site → Run workflow.
