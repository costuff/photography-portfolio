---
title: "{{ replace .File.ContentBaseName "-" " " | title }}"
date: {{ .Date }}
layout: series
place: ""
description: ""
cover: ""
draft: true
# Η σειρά των καρέ. Ένα καρέ μόνο με text (χωρίς src) γίνεται παύση με κείμενο ανάμεσα στις φωτογραφίες.
# Αν το αφήσεις άδειο, δείχνει όλες τις φωτογραφίες του φακέλου κατά όνομα.
frames:
  - src: 01.jpg
    text: ""
  - text: ""
  - src: 02.jpg
---

Μια-δυο προτάσεις για τη σειρά.
