---
title: "{{ replace .File.ContentBaseName "-" " " | title }}"
date: {{ .Date }}
layout: story
place: ""
description: ""
cover: ""
draft: true
---

Γράψε εδώ. Για φωτογραφία μέσα στο κείμενο:

{{</* photo src="01.jpg" caption="Μια λεζάντα" */>}}
