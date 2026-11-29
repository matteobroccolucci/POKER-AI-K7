# G6 — Dashboard offline

G6 trasforma un oggetto PokerReport prodotto da G5 in una dashboard HTML statica e autonoma.

## Contenuti

- Indicatori principali: profit/loss, bankroll finale, ROI, profitto/ora e BB/100.
- Grafico SVG dell'andamento cronologico del bankroll.
- Grafico SVG del profit/loss per sessione, con barre sopra e sotto lo zero.
- Tabelle delle performance per limite e delle singole sessioni.
- Sezione facoltativa con raccomandazioni e avvertenze sul campione del Poker Coach G4.
- Layout responsive per desktop e dispositivi mobili.

## Utilizzo

La funzione pubblica è build_dashboard_html(report) in analysis/dashboard.py. Riceve un PokerReport G5 e restituisce una stringa HTML completa. Il chiamante può salvarla come file HTML e aprirla in un browser; il modulo non scrive file e non carica dati.

~~~python
from analysis.dashboard import build_dashboard_html
from analysis.poker_report import generate_poker_report

report = generate_poker_report(closed_session_records, initial_bankroll=500)
html = build_dashboard_html(report)
# Salvataggio locale a cura dell'applicazione chiamante, se desiderato.
~~~

## Sicurezza e limiti

- HTML, attributi SVG, etichette, ID sessione, limiti e testo del coaching vengono escapati prima del rendering.
- Nessun JavaScript, CDN, font remoto, analytics, backend o dipendenza aggiuntiva.
- I grafici sono SVG statici e i valori restano leggibili nelle tabelle.
- Importi e valuta mantengono le assunzioni del report G5; non vengono convertiti.
- La dashboard usa esclusivamente dati aggregati post-sessione: non legge hand history grezze, tavoli live o client di poker.
- Nessun overlay, suggerimento in tempo reale o automazione di puntate.

## Verifica

GitHub Actions run [46249881527](https://github.com/matteobroccolucci/POKER-AI-K7/actions/runs/46249881527): suite completa su Ubuntu e Python 3.12.16, **506 passed in 2.37s**.
