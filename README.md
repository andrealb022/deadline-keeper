<h1 align="center">Deadline Keeper</h1>

<p align="center">
  An agent skill that turns your documents into a <b>calendar of deadlines with reminders</b>,
  including the dates that aren't printed anywhere.
  <br>
  Works in any country, with a <b>complete rule pack for Italy</b>.
</p>

<p align="center">
  <a href="#english">English</a> · <a href="#italiano">Italiano</a>
</p>

<p align="center">
  <a href="https://github.com/andrealb022/deadline-keeper/actions/workflows/ci.yml"><img src="https://github.com/andrealb022/deadline-keeper/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license">
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+">
</p>

<p align="center">
  Part of <a href="https://github.com/andrealb022/skills"><b>andrealb022/skills</b></a>, a catalog of agent skills for everyday work and life.
</p>

---

## English

### Why

Some deadlines are printed on a document. Many aren't: the next vehicle
inspection, the day your ID card expires (your birthday, years from now),
the last day to cancel a gym contract before it renews itself. Share your
documents with the agent and **Deadline Keeper** gives you back one `.ics`
file to import into Google Calendar, Apple Calendar or Outlook, with a
reminder before every date.

### What you get

From a car registration, an ID card, a passport, two subscriptions, a
contract, a receipt and a few yes/no answers ([example input](examples/facts.example.json)):

| Date | Deadline | Reminders |
|---|---|---|
| 2026-12-15 | Netflix renews (repeats monthly) | 3 days before |
| 2026-12-16 | IMU property tax (balance) | 14 and 3 days before |
| 2027-01-10 | Car insurance expires: Fiat Panda | 30 and 7 days before |
| 2027-01-29 | Last day to cancel: gym | 14 and 3 days before |
| 2027-03-31 | Vehicle inspection: Fiat Panda *(computed)* | 45 and 14 days before |
| 2027-04-30 | Car tax: Fiat Panda *(computed, check the date)* | 20 and 5 days before |
| 2027-06-10 | Legal guarantee ends: washing machine *(computed)* | 30 days before |
| 2030-05-20 | ID card expires *(computed: on your birthday)* | 180 and 30 days before |
| … | 19 deadlines in total | |

Output: [examples/deadlines.example.ics](examples/deadlines.example.ics).

### What makes it different

- **Computes the dates nobody prints.** Inspections, birthday-based expiry,
  tax dates moved off weekends and public holidays, contract notice periods.
- **Every rule has a source.** Each computed date carries the rule, an
  official source and the date the rule was verified, right in the calendar
  event. Dates that change every year or by region are flagged.
- **Private by design.** Standard-library Python, no network, nothing leaves
  your computer. Plates, document numbers and tax codes are kept out of the
  calendar, with a safety net that masks them if they slip through.
- **Asks only what it needs.** The engine reports missing facts; the agent
  asks for them in one message and never guesses.
- **Re-run safely.** Events keep the same IDs between runs, so calendars
  that support updates replace them instead of adding copies.
- **Any country.** Rules are plain TOML files: one per country, extending
  shared EU and core rules.

### Countries

| Pack | Covers |
|---|---|
| `core` | Anywhere: printed expiry dates, subscriptions and free trials, contract notice periods, one-off deadlines from bills |
| `eu` | EU members: everything in `core` + the 2-year legal guarantee |
| `it` 🇮🇹 | Everything in `eu` + vehicle inspection, car tax (with regional exceptions), car insurance, driving licence, ID card (including over-70 and paper cards), passport, residence permit, IMU, 730 tax return, TV licence exemption, boiler checks |

Your country isn't there? [Add it](skills/deadline-keeper/references/adding-a-country.md): it's one TOML file.

### Installation

<details open>
<summary><b>Claude Code: plugin (recommended)</b></summary>

```text
/plugin marketplace add andrealb022/skills
/plugin install deadline-keeper@andrealb022-skills
```

The first command adds the [whole catalog](https://github.com/andrealb022/skills),
so you can install the other skills from it later.
</details>

<details>
<summary><b>Claude Code: manual copy</b></summary>

```bash
git clone https://github.com/andrealb022/deadline-keeper.git
mkdir -p ~/.claude/skills
cp -r deadline-keeper/skills/deadline-keeper ~/.claude/skills/
```
</details>

<details>
<summary><b>claude.ai and Claude Desktop</b></summary>

1. Download `deadline-keeper.zip` from the [latest release](https://github.com/andrealb022/deadline-keeper/releases/latest).
2. Make sure **Code execution and file creation** is enabled in *Settings → Capabilities*.
3. Go to *Customize → Skills*, click **+**, then **Create skill → Upload a skill**, and choose the zip.
4. Toggle the skill on.
</details>

<details>
<summary><b>Cursor, Codex, Gemini CLI, Copilot and other agents</b></summary>

Using the open [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add andrealb022/deadline-keeper        # current project
npx skills add andrealb022/deadline-keeper -g     # all projects
```

The agent needs to be able to run Python 3.11+.
</details>

<details>
<summary><b>Agensi: one-click install</b></summary>

Deadline Keeper is also on [Agensi](https://agensi.io), the skill marketplace for
Claude Code, Codex, Cursor and other agents. Install it from there and new
versions reach your agent automatically.
</details>

### Usage

Share your documents (PDFs, photos, screenshots) and ask, for example:

- *"Here are my car papers and my ID card: make me a calendar of deadlines."*
- *"Netflix renews on the 15th, Prime every year on 3 March, and my gym contract ends on 28 February with 30 days' notice. Remind me in time."*
- *"When do I have to renew my driving licence?"*

### How dates are computed

1. **A printed date always wins.** If a document shows an expiry date, that
   is the date used.
2. **Otherwise a rule computes it** from the facts in your documents (for
   example registration date + 4 years, end of month). Each rule lives in
   [`rules/`](skills/deadline-keeper/rules) with its official sources and the
   date it was last verified.
3. **Dates that depend on the calendar** (taxes, payments) move to the next
   business day when they fall on a weekend or public holiday.
4. **Confidence** is shown on every date: *high*, *medium* (set again every
   year, check it) or *check* (regional rules may differ).

For core rules (subscriptions, contracts, printed expiry dates) the source is
the document the date was read from.

> Deadline Keeper is a reminder tool, not legal or tax advice. Always confirm
> important dates with the official source linked in each event.

### Repository layout

```text
skills/deadline-keeper/
├── SKILL.md                 instructions for the agent
├── scripts/deadlines.py     the engine (standard library only)
├── rules/                   core.toml, eu.toml, it.toml
├── references/              facts format, how to add a country
└── evals/                   test cases for the agent (not in the zip)
tests/                       unit tests for every rule
examples/                    sample facts and the .ics they produce
```

### Development

```bash
python3 -m unittest discover -s tests                         # unit tests
python3 skills/deadline-keeper/scripts/deadlines.py --check   # validate rule packs
python3 scripts/validate.py                                   # validate the skill
./scripts/package.sh                                          # build dist/deadline-keeper.zip
cd skills/deadline-keeper && claude plugin eval .             # agent test cases (Claude Code)
```

Contributions are welcome, especially new countries and corrections to
rules. Please include an official source for every rule.

### License

[MIT](LICENSE) © andrealb022

---

## Italiano

### Perché serve

Alcune scadenze sono scritte sui documenti. Molte no: la prossima
revisione, il giorno in cui scade la carta d'identità (il tuo compleanno, tra
qualche anno), l'ultimo giorno per disdire la palestra prima che si rinnovi
da sola. Condividi i documenti con l'agente e **Deadline Keeper** ti
restituisce un file `.ics` da importare in Google Calendar, Apple Calendar o
Outlook, con un promemoria prima di ogni data.

### Cosa ottieni

Da libretto, carta d'identità, passaporto, due abbonamenti, un contratto,
uno scontrino e qualche risposta sì/no ([esempio](examples/facts.example.json)):

| Data | Scadenza | Promemoria |
|---|---|---|
| 2026-12-15 | Rinnovo Netflix (ogni mese) | 3 giorni prima |
| 2026-12-16 | IMU (saldo) | 14 e 3 giorni prima |
| 2027-01-10 | Scade l'assicurazione RC: Fiat Panda | 30 e 7 giorni prima |
| 2027-01-29 | Ultimo giorno per disdire: Palestra | 14 e 3 giorni prima |
| 2027-03-31 | Revisione: Fiat Panda *(calcolata)* | 45 e 14 giorni prima |
| 2027-04-30 | Bollo: Fiat Panda *(calcolata, da verificare)* | 20 e 5 giorni prima |
| 2027-06-10 | Fine garanzia legale: Lavatrice *(calcolata)* | 30 giorni prima |
| 2030-05-20 | Scade la carta d'identità *(calcolata: al compleanno)* | 180 e 30 giorni prima |
| … | 19 scadenze in tutto | |

Risultato: [examples/deadlines.example.ics](examples/deadlines.example.ics).

### Cosa la rende diversa

- **Calcola le date che nessuno scrive.** Revisioni, documenti che scadono al
  compleanno, tasse spostate dopo weekend e festivi, termini di disdetta.
- **Ogni regola ha una fonte.** Ogni data calcolata riporta la regola, una
  fonte ufficiale e la data di verifica, direttamente nell'evento del
  calendario. Le date che cambiano ogni anno o da regione a regione sono
  segnalate.
- **Privacy prima di tutto.** Python standard, niente rete, niente esce dal
  tuo computer. Targhe, numeri di documento e codici fiscali restano fuori dal
  calendario, con una rete di sicurezza che li maschera se sfuggono.
- **Chiede solo il necessario.** Il motore segnala i dati mancanti; l'agente
  li chiede in un solo messaggio e non tira a indovinare.
- **Si può rilanciare.** Gli eventi mantengono lo stesso ID tra un uso e
  l'altro, quindi i calendari che gestiscono gli aggiornamenti li sostituiscono
  invece di duplicarli.
- **Per ogni Paese.** Le regole sono semplici file TOML: uno per Paese, che
  estende le regole comuni UE e generali.

### Paesi

| Pacchetto | Copre |
|---|---|
| `core` | Ovunque: scadenze stampate sui documenti, abbonamenti e prove gratuite, termini di disdetta, scadenze singole da bollette |
| `eu` | Paesi UE: tutto `core` + la garanzia legale di 2 anni |
| `it` 🇮🇹 | Tutto `eu` + revisione, bollo (con le eccezioni regionali), RC auto, patente, carta d'identità (anche over 70 e cartacea), passaporto, permesso di soggiorno, IMU, 730, esonero canone RAI, controlli caldaia |

Il tuo Paese non c'è? [Aggiungilo](skills/deadline-keeper/references/adding-a-country.md): basta un file TOML.

### Installazione

<details open>
<summary><b>Claude Code: plugin (consigliato)</b></summary>

```text
/plugin marketplace add andrealb022/skills
/plugin install deadline-keeper@andrealb022-skills
```

Il primo comando aggiunge l'[intero catalogo](https://github.com/andrealb022/skills),
così in seguito puoi installare da lì anche le altre skill.
</details>

<details>
<summary><b>Claude Code: copia manuale</b></summary>

```bash
git clone https://github.com/andrealb022/deadline-keeper.git
mkdir -p ~/.claude/skills
cp -r deadline-keeper/skills/deadline-keeper ~/.claude/skills/
```
</details>

<details>
<summary><b>claude.ai e Claude Desktop</b></summary>

1. Scarica `deadline-keeper.zip` dall'[ultima release](https://github.com/andrealb022/deadline-keeper/releases/latest).
2. Controlla che **Esecuzione di codice e creazione di file** sia attiva in *Impostazioni → Funzionalità*.
3. Vai in *Personalizza → Skill*, clicca **+**, poi **Crea skill → Carica una skill** e scegli lo zip.
4. Attiva la skill.
</details>

<details>
<summary><b>Cursor, Codex, Gemini CLI, Copilot e altri agenti</b></summary>

Con la [skills CLI](https://github.com/vercel-labs/skills) open source:

```bash
npx skills add andrealb022/deadline-keeper        # progetto corrente
npx skills add andrealb022/deadline-keeper -g     # tutti i progetti
```

L'agente deve poter eseguire Python 3.11 o successivo.
</details>

<details>
<summary><b>Agensi: installazione in un clic</b></summary>

Deadline Keeper è anche su [Agensi](https://agensi.io), il marketplace di skill per
Claude Code, Codex, Cursor e altri agenti. Installala da lì e le nuove
versioni arrivano all'agente in automatico.
</details>

### Come si usa

Condividi i documenti (PDF, foto, screenshot) e chiedi, per esempio:

- *"Ecco il libretto e la carta d'identità: fammi il calendario delle scadenze."*
- *"Netflix si rinnova il 15, Prime ogni anno il 3 marzo, e la palestra scade il 28 febbraio con 30 giorni di preavviso. Avvisami in tempo."*
- *"Quando devo rinnovare la patente?"*

### Come vengono calcolate le date

1. **Una data stampata vince sempre.** Se il documento riporta una scadenza,
   si usa quella.
2. **Altrimenti la calcola una regola** a partire dai dati dei documenti (per
   esempio immatricolazione + 4 anni, fine mese). Ogni regola è in
   [`rules/`](skills/deadline-keeper/rules) con le fonti ufficiali e la data
   dell'ultima verifica.
3. **Le scadenze legate al calendario** (tasse, pagamenti) slittano al primo
   giorno lavorativo se cadono di sabato, domenica o festivo.
4. **L'affidabilità** è indicata per ogni data: *high*, *medium* (viene
   fissata ogni anno, da verificare) o *check* (le regole regionali possono
   essere diverse).

Per le regole generali (abbonamenti, contratti, scadenze stampate) la fonte è
il documento da cui è stata letta la data.

> Deadline Keeper è uno strumento di promemoria, non una consulenza legale o
> fiscale. Verifica sempre le date importanti con la fonte ufficiale indicata
> in ogni evento.

### Sviluppo

```bash
python3 -m unittest discover -s tests                         # test unitari
python3 skills/deadline-keeper/scripts/deadlines.py --check   # valida i pacchetti di regole
python3 scripts/validate.py                                   # valida la skill
./scripts/package.sh                                          # crea dist/deadline-keeper.zip
cd skills/deadline-keeper && claude plugin eval .             # casi di test per l'agente (Claude Code)
```

I contributi sono benvenuti, soprattutto nuovi Paesi e correzioni alle
regole. Indica sempre una fonte ufficiale per ogni regola.

### Licenza

[MIT](LICENSE) © andrealb022
