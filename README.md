<p align="center">
  <a href="https://pivotek.mx"><img src="assets/pivotek-logo.svg" alt="PIVOTEK" width="200"></a>
</p>

<p align="center">
  <img src="assets/banner.svg" alt="verifica-citas: is the article you cite still in force? A linter for Mexican legal citations" width="100%">
</p>

<p align="center">
  <b>English</b> · <a href="README.es.md">Español</a>
</p>

<p align="center">
  <a href="https://github.com/BEG-lag/verifica-citas/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/BEG-lag/verifica-citas/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://beg-lag.github.io/verifica-citas/"><img alt="Web app" src="https://img.shields.io/badge/web-GitHub%20Pages-cfff45?labelColor=0a0c10"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-ffb648?labelColor=0a0c10">
  <a href="https://github.com/BEG-lag/leyes-mx"><img alt="Data: leyes-mx" src="https://img.shields.io/badge/data-leyes--mx-7fd8ff?labelColor=0a0c10"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-eceee6?labelColor=0a0c10"></a>
</p>

# verifica-citas

**Checks the legal citations in your document, and tells you how accurate it is.** Open a brief, a
legal opinion or a contract. It finds every citation to a Mexican federal law, compares it with
the text the law had **on the date you choose** (today by default), and gives you back the `.docx`
with a Word comment on each citation you need to review: amended, repealed or nonexistent.

### [Try it in your browser →](https://beg-lag.github.io/verifica-citas/)

Free, no account and nothing is uploaded: your text never leaves the browser.

<!-- cifras:inicio -->
| Measured blind, on random sentences | First 36 laws | Other 282 laws |
| --- | ---: | ---: |
| Citations it finds | **94.7%** | **84.2%** |
| With the right law and status | 88.9% | 79.8% |
| Of what it flags, how much is a real citation | 97.3% | 97.1% |

It knows **322 federal laws**, 245 of them with earlier versions, 138 regulations and 349 codes and laws of the 32 states; the last two have only been measured in one small test. What it does not flag has not been verified: use it as a second read, not as the last one. [Method and known failures](https://beg-lag.github.io/verifica-citas/exactitud.html).
<!-- cifras:fin -->

**On the web there are two checkers.** The [federal one](https://beg-lag.github.io/verifica-citas/) and the [state one](https://beg-lag.github.io/verifica-citas/estatal.html), which is in testing: it only has the latest text of each law, it is not an official source and it may miss a recent reform. Each one points to the other for the citations it does not cover. The command-line tool checks both kinds at once.

<!-- demo:start -->
<p align="center">
  <img src="assets/demo.gif" alt="Animation of the web app: a labor complaint in .docx is opened in the browser and checked as of 01-06-2020; each citation gets a status, article 123, section A, fraction IV of the Constitution shows the 2020 text next to the text in force since the 40-hour work week reform of 03-03-2026, the .docx is downloaded with comments, and Word shows each comment anchored on its citation." width="100%">
</p>
<p align="center"><sub>Real run, no mockups, recorded on an earlier version of the page: the web app on a .docx checked as of 01-06-2020, then the downloaded file opened in Word. <a href="assets/demo.mp4">MP4 version</a>.</sub></p>
<!-- demo:fin -->

> [!IMPORTANT]
> Unofficial. Not legal advice. Only the *Diario Oficial de la Federación* is authoritative;
> validate any conclusion against the official publication and with the competent authority.

## What it flags

| Status | Meaning |
| --- | --- |
| **Sin reforma posterior registrada** | No later reform on record. The article (or the cited *fracción*, *inciso* or *apartado*) is in the text for that date and the archive records no change since. It does not mean "in force": confirm it in the official source. |
| **Al texto le falta una reforma** | The article is in the text, but the archive lacks a published reform and it is not known whether it touches that article. |
| **Una reforma lo cambia el [fecha]** | It is in the text, but a published decree changes it from that date, which has not come yet. |
| **Entra en vigor el [fecha]** | The law is new and was not yet in force on the chosen date. |
| **Reformado después de la fecha** | It was in the text on that date, but a later version changed or repealed it. Your citation may need updating. |
| **Aparece como derogado** | On the date it reads «Se deroga». If it simply dropped out, it reads «Ya no aparece en el texto»; if the whole law was repealed, «Aparece como abrogado». |
| **Invalidado por la Suprema Corte** | A note in the text itself says the Supreme Court struck down the article or the whole law. |
| **Una parte está invalidada** | The Court struck down part of the article, not all of it. The warning says which part when known. |
| **No está en el texto consultado** | The archived text has no such article or fraction on that date. Usually a typo in the number or the law. |
| **Hay una reforma que este texto no incluye** | A published decree changes, adds or repeals that article and the archive does not have it yet. The citation was not checked. |
| **Fuera del archivo** | Not one of the laws it knows (a NOM, for example), or there is no archived version for that date. The citation was not checked. |
| **Ley no identificada** | The citation does not say which law («de esta Ley»). Set a default law. |

It reads date qualifiers the way a lawyer writes them: `artículo 47 de la LFT vigente hasta el 30
de noviembre de 2012` is checked on that date, not on the date of your document, and
`de la Ley del Impuesto sobre la Renta que se abroga` is reported as the repealed law, not the
current one. For laws that replaced a law with the same name (LISR 2014, Ley de Amparo 2013,
LFCE 2014, LFPDPPP 2025), a date before the new law took effect is reported as *fuera
del archivo*, because the citation then refers to the old law.

It also warns when reforms were published between the archived version it used and your date,
when an abbreviation is ambiguous (`LIE` is today the *Ley de Inversión Extranjera*, but used to
mean the repealed *Ley de la Industria Eléctrica*), and when a paragraph is cited (paragraphs are
shown, not checked separately).

## SJF case law (tesis)

Besides articles, it recognizes cited **tesis and jurisprudencia**: Supreme Court keys
(`2a./J. 58/2010`, `1a. CCLXXIV/2016 (10a.)`, `P./J. 11/2021 (11a.)`), collegiate circuit
courts (`I.4o.C.3 K (11a.)`, `XVI.1o.A. J/12 (10a.)`), circuit and regional plenaries
(`PC.I.A. J/123 A (10a.)`), and the **registro digital** (`Registro digital: 2023456`,
`No. Registro: 168,124`). It pairs each key with its registro even when the transcribed text of
the tesis sits between them, or when they come in the order of a record copied from the SJF.

| Status | Meaning |
| --- | --- |
| **Con registro digital** | It has a 5 to 7 digit registro, linked to its record in the *Semanario Judicial* (`sjf2.scjn.gob.mx/detalle/tesis/<registro>`). |
| **Sin registro digital** | The key was recognized, but not its registro. Add it so readers can open the tesis directly. |
| **Registro no válido** | The number next to «registro» does not have the SJF format. Usually a typo. |

It also warns when the text calls an isolated tesis key (no «J») *jurisprudencia*, or a
jurisprudencia an *isolated tesis*, and when the year in the key is impossible.

**What it does not do yet:** check that the tesis exists, that its heading matches or that it is
still binding. That needs the Supreme Court's tesis collection, which has no open bulk download;
meanwhile, open the record and read it before citing it. `--sin-tesis` turns this check off, and
`--estricto` also exits with code 1 when a registro is not valid.

## Quickstart

**Web:** <https://beg-lag.github.io/verifica-citas/>

**Command line.** You need [uv](https://docs.astral.sh/uv/). The first run downloads the index
of each cited law from the website into `~/.cache/verifica-citas`; after that it works offline.

```bash
uvx --from git+https://github.com/BEG-lag/verifica-citas verifica-citas revisar escrito.docx --fecha 2025-06-01
```

<!-- salida:inicio -->
```console
$ verifica-citas revisar escrito.md --fecha 2025-06-01
escrito.md:1:23  OK     art. 14 · CPEUM
    Sin reforma posterior registrada. Está en el texto del 01-06-2025 (versión DOF 15-04-2025) y no se registra cambio hasta la versión más reciente (DOF 07-10-2026).
escrito.md:1:23  OK     art. 16 · CPEUM
    Sin reforma posterior registrada. Está en el texto del 01-06-2025 (versión DOF 15-04-2025) y no se registra cambio hasta la versión más reciente (DOF 07-10-2026).
escrito.md:1:71  OK     art. 17-A · CFF
    Sin reforma posterior registrada. Está en el texto del 01-06-2025 (versión DOF 29-12-2023) y no se registra cambio hasta la versión más reciente (DOF 09-04-2026).
escrito.md:1:176  DER    art. 15-A · LFT
    Aparece como derogado. El artículo 15-A de la LFT está derogado (dice «Se deroga») desde el DOF 23-04-2021.
escrito.md:3:23  REF    art. 123, apartado A, fr. IV · CPEUM
    Reformado después de la fecha. Estaba en el texto del 01-06-2025, pero la fracción IV cambió en la versión DOF 03-03-2026.
escrito.md:3:113  NOEX   art. 1011 · LFT
    No está en el texto consultado. La LFT no tiene artículo 1011 en ninguna versión del archivo.
escrito.md:3:181  NOEX   art. 14, fr. XI · LFDA
    No está en el texto consultado. El artículo 14 de la LFDA no tiene fracción XI el 01-06-2025 (tiene fracciones I a X).

escrito.md: 7 cita(s) al 01-06-2025. Sin reforma posterior registrada: 3, Aparece como derogado: 1, Reformado después de la fecha: 1, No está en el texto consultado: 2.
```
<!-- salida:fin -->

**Word comments.** Add `--anotar` and it writes `escrito.verificado.docx` next to the original,
with a Word comment anchored exactly on each citation that is amended, repealed, missing or
unverifiable (status, reason, warnings and, for amended or repealed articles, the text in force),
plus a summary comment at the top. The rest of the document is untouched, byte for byte. Use
`--anotar-todas` to comment valid citations too. The web app does the same in your browser.

Other options: `--ley LFT` resolves «esta Ley» and citations without a law; `--formato json` or
`--formato markdown` for reports; `--solo-problemas` hides valid citations; `--texto` prints the
article text; `--estricto` exits with code 1 if any citation is repealed, amended or missing, so
you can use it in CI for a repository of contracts or templates. Use `-` to read standard input.

Manage the index with `verifica-citas datos descargar` (everything, about 211 MB),
`verifica-citas datos construir --leyes-mx ../leyes-mx` (build it yourself from a clone or the
git URL of leyes-mx) and `verifica-citas datos estado`.

**Library.**

```python
from verifica_citas import extraer, verificar
from verifica_citas.fuentes import abrir

datos = abrir()  # local cache; downloads each law the first time it is cited
for cita in extraer("Conforme al artículo 15-A de la LFT y al 27 constitucional"):
    r = verificar(cita, datos, "2020-06-01")
    print(cita.describir(), cita.ley.slug, r.estado, r.motivo)
```

## How well it works

The test set is [`evaluacion/casos.json`](evaluacion/casos.json) (built by
[`generar_casos.py`](evaluacion/generar_casos.py), which documents the method). Every expected
citation was annotated by hand, and every expected status was checked against the leyes-mx files
with an independent script (plain `git show` and regular expressions, none of this code). Real
citations come from the laws themselves; the held-out sets were drawn at random from leyes-mx
with a fixed seed. CI recomputes these numbers on every push and fails if this table is stale.

<!-- evaluacion:inicio -->
| Set | Cases | Expected citations | Detected | Right law and status |
| --- | ---: | ---: | ---: | ---: |
| Real: sentences from federal laws that cite another law | 34 | 57 | 57 (100.0%) | 57 (100.0%) |
| Drafted: brief, opinion and contract style, with dates | 34 | 57 | 55 (96.5%) | 55 (96.5%) |
| Held out 1: random sentences, used later to fix bugs | 24 | 41 | 41 (100.0%) | 36 (87.8%) |
| Held out 2: random sentences, measured blind once | 20 | 27 | 21 (77.8%) | 20 (74.1%) |
| Held out 3: random sentences, measured blind once, then used to fix bugs | 75 | 165 | 165 (100.0%) | 165 (100.0%) |
| Negative: numbers and contract clauses, no citations | 3 | 0 | 0 (n/a) | 0 (n/a) |

**Fourth and fifth blind measurements (the reference figures).** The fourth: 150 random sentences and 414 citations, protocol published before the draw ([`evaluacion/reservado4/PROTOCOLO.md`](evaluacion/reservado4/PROTOCOLO.md)), measured once. Annotated separately by two AI agents that never saw the code; they are copies of one model, so their agreement is weaker evidence than that of two people.

- The original 36 laws (fourth): **180 of 190 detected (94.7%, 95% CI 90.6 to 97.1)**, **169 with the right law and status (88.9%, 95% CI 83.7 to 92.7)**, precision 97.3%.
- The 282 laws added on 2026-12-18 (fifth, 150 new sentences, two different models annotating, [`evaluacion/reservado5/PROTOCOLO.md`](evaluacion/reservado5/PROTOCOLO.md)): **271 of 322 detected (84.2%, 95% CI 76.2 to 93.3)**, **257 with the right law and status (79.8%, 95% CI 75.1 to 83.8)**, precision 97.1%. 122 of 150 sentences had no error. The previous version scores 81.4% on the same sentences.
- The same 282 laws in the fourth: **162 of 224 detected (72.3%, 95% CI 66.1 to 77.8)**, **159 with the right law and status (71.0%, 95% CI 64.7 to 76.5)**, precision 97.6%. One sentence holds 100 of the 224 citations, and 43 of the 62 misses come from its range «40 a 84», fixed afterwards.

**Overall, 190 cases and 347 citations:** detection (recall) **97.7%**, precision **98.5%**, right law and status **96.0%** of all expected citations. Of the 31 citations that are wrong (repealed, amended after the date or nonexistent), **100.0%** are flagged with the right status; false alarms on correct citations: **0.4%** (1 of 269).

**Blind measurement.** The second held-out set was drawn at random after the last change to the extractor and measured once without touching the code: 21 of 27 citations detected (77.8%) and 19 with the right law and status (70.4%), with one false alarm (an *apartado* inside a *fracción*, CFF art. 28, fr. I, apartado B) that was fixed afterwards. Most misses come from lists whose law is only named in a heading outside the sentence.

**Third blind measurement.** 75 random sentences and 165 citations, with the protocol, seed and frozen commits written down before seeing the sentences ([`evaluacion/reservado3/PROTOCOLO.md`](evaluacion/reservado3/PROTOCOLO.md)), annotated by hand before running the tool and measured once: **139 of 165 detected (84.2%, 95% CI 77.9 to 89.0)**, precision 95.9%, and **130 with the right law and status (78.8%, 95% CI 71.9 to 84.3)**. After measuring, five annotation errors were found: two CPF articles that read «Derogado.» (the tool was right) and three LISR articles whose amendment was published but not yet in force (the tool was wrong too); with them fixed, 129 (78.2%). The official figure is the measured one. Misses: lists separated by semicolons in amending decrees, letter ranges («87-B a 87-Ñ»), «381 con las fracciones XI a XV», citations to «el presente Decreto» or to another law named only at the end of a list, and decree article labels («ARTICULO 2o.-») taken as citations. They were fixed after measuring; the table row shows the current code, the blind figure stays as measured.
<!-- evaluacion:fin -->

**Sixth blind measurement (2026-12-22), in the style of legal briefs.** 160 excerpts of complaints, amparo petitions, contracts, deeds and opinions, written without seeing the program and sealed before running it ([`evaluacion/ciega-2026-12-22`](evaluacion/ciega-2026-12-22/README.md)): **216 of 222 citations detected (97.3%, 95% CI 94.2 to 98.8)** and **208 with the right status (93.7%, 95% CI 89.7 to 96.2)**. It flagged all 24 wrong citations (95% CI 86.2 to 100) and none of the 189 valid ones was reported as wrong. It includes 45 citations to laws of 21 states. The excerpts were written by an AI model, are not real briefs, and are not comparable with the earlier measurements, which use sentences taken from laws.

Details and method on the [accuracy page](https://beg-lag.github.io/verifica-citas/exactitud.html) (Spanish).

## Broken cross-references in federal law

Running the linter over every article of the 36 laws reviewed by hand finds this
([Markdown](informes/remisiones-rotas.md), [JSON](docs/data/remisiones.json)):

<!-- remisiones:inicio -->
**[18 articles in force, in 8 laws](https://beg-lag.github.io/verifica-citas/remisiones.html)** cite, by name of the law, an article, *fracción* or *inciso* that is repealed or does not exist today (20 references). Another 4 will break when amendments already published enter into force.
<!-- remisiones:fin -->

For example, article 23 of the *Código Civil Federal* has cited article 435 since 27-03-2020, after it
was repealed on 03-06-2019; and article 1004-B of the *Ley Federal del Trabajo* fines breaches of
article 15-B, repealed in 2021. Each one was read against the Chamber of Deputies' current text on
18-12-2026. Citations whose law is only implied are left out to avoid false positives. The report
says what cites what and what the target says today; what such a reference means is a question of
interpretation, not something this tool answers.
`scripts/remisiones_rotas.py` regenerates it, and the weekly workflow keeps it current.

The same suite runs against the browser implementation, which must return exactly the same
citations, statuses, positions and messages as Python for every case; in development it also
matched on 20,390 citations extracted from nine full codes.

## How it works

```mermaid
flowchart LR
    T["Your text<br/>.docx · .md · .txt · paste"] --> X["Extractor<br/>regular expressions on a folded copy<br/>(lowercase, no accents, same length)"]
    N["Names and abbreviations<br/>322 laws and 138 regulations<br/>+ 35 known ones outside the archive"] --> X
    X --> C["Citations<br/>law · article · apartado · fracción · inciso"]
    L[("leyes-mx<br/>one git commit per reform,<br/>dated on its DOF publication")] -->|"indice.py: every version,<br/>split into articles"| I["Index per law (JSON)<br/>versions · spans of each article · distinct texts"]
    C --> V{"Verifier<br/>version in force on the date<br/>vs. latest version"}
    I --> V
    V --> R["Status · reason · warnings<br/>text on the date and text in force"]
```

- **Index.** `indice.py` walks the commits of each `leyes/<slug>.md` in leyes-mx (each one dated
  on the DOF publication of the reform it reflects), splits every version into articles using the
  same heading conventions as [mcp-leyes](https://github.com/BEG-lag/mcp-leyes), and stores for
  each article the spans of versions in which it had each text. 322 laws and 138 regulations, 1,933 versions, about 95 MB
  of JSON, one file per law.
- **Extractor.** Searches a *folded* copy of the text (lowercase, no accents, same length) so
  that positions map back to the original; abbreviations are matched on the original because
  case matters there (`LFT`, `CCom`, `LGAg`). It handles lists and ranges (`artículos 1o. a 5o.`,
  `fracciones I a X`), suffixes (`3o. Bis`, `139 Quáter`, `1390 bis 49`), details before or after
  the article (`fracción VIII del art. 14`, `artículo 123, apartado A, fracción IV`),
  `constitucional(es)`, lists where the law comes at the end, and backward references
  (`del mismo ordenamiento`, `del citado Código`, which look for the last law of that kind
  mentioned in the text). It skips transitory articles and references to contracts or bylaws.
- **One set of rules, two runtimes.** The regular expressions live in Python; the build writes
  them to [`docs/data/patrones.json`](docs/data/patrones.json) and the browser compiles exactly
  those. A test fails if the published file drifts from the code.
- **Verifier.** Picks the latest archived version on or before your date, cuts the article down
  to the cited *apartado*, *fracción* and *inciso*, and compares that unit (without the
  Chamber's editorial notes) with every later version.

## Limits

- **Coverage is leyes-mx's:** 322 federal laws and codes, and 138 regulations of those laws. 245 laws have history, where the
  Internet Archive kept copies; the rest have their current text only. It also has 349 codes and laws
  of the 32 states: 157 in the text published by each state congress and 192 in the text consolidated by the
  Supreme Court, 9 to 13 per state and only the latest one. No other state laws, NOMs or internal regulations: those citations are reported as *fuera del archivo*. When a state law shares its name with a federal one and the citation does not name the state, it is read as the federal law.
- Supreme Court rulings that strike down a provision are flagged only when the text itself carries the note.
- Tesis are recognized and
  linked to the SJF, but their content is not checked (see *SJF case law*).
- **Dates are DOF publication dates.** When a decree defers its entry into force to a fixed date («el
  1 de enero de 2027»), the previous text is used until that day. Periods in days and exceptions in
  the transitory articles are not computed, except those we counted by hand: the result says so. Between two archived versions there may be reforms without their
  own copy; the tool says so.
- **Paragraphs are not checked separately**; *fracciones*, *incisos* and *apartados* are.
- **Word comments** are anchored in the body of the document; citations in footnotes are listed
  in the summary comment instead.
- **It is a linter, not a reader.** It finds the citation forms it knows. A list whose law is only
  named in a heading outside the sentence will be reported as *ley no identificada* or, with a
  default law, attributed to the wrong law.
- Freshness depends on leyes-mx. A weekly workflow rebuilds the index; its latest run was on the
  date shown at the bottom of the web page.

## Privacy

The web app has no backend. Your text is processed in your browser tab; the only requests are
for the public index files under `data/` on the same site, and the page's Content Security
Policy (`connect-src 'self'`) blocks connections to any other origin. No analytics, no fonts or
scripts from third parties. The CLI and the library only download the public index.

## Disclaimer

Unofficial. This does not constitute legal opinion or tax advice. Only the *Diario Oficial de la
Federación* is authoritative. Not affiliated with the Chamber of Deputies, the DOF or the
Internet Archive. Verify any legal conclusion against the official publication and with the
competent authority.

## Author

Made by **Benjamín Esponda García**, Mexican corporate lawyer (energy, hydrocarbons and mining)
who builds with AI. More at [pivotek.mx](https://pivotek.mx). Sister projects:
[leyes-mx](https://github.com/BEG-lag/leyes-mx), the law as code that this tool reads, and
[mcp-leyes](https://github.com/BEG-lag/mcp-leyes), point-in-time federal law for AI agents.

Code under the [MIT license](LICENSE). Law texts come from leyes-mx; see its
[DATA-LICENSE](https://github.com/BEG-lag/leyes-mx/blob/main/DATA-LICENSE.md).
