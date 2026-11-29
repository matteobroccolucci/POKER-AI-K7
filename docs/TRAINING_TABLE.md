# H1 — Training Table

H1 aggiunge un controller di sessione sopra il simulatore F1/F2 e un renderer HTML autonomo per visualizzare il tavolo e l'ultima mano simulata.

## Funzionalità

- Tavoli da 2 a 9 agenti con gli stessi profili disponibili nel simulatore: tight, balanced, aggressive, calling_station e random.
- Stack persistenti tra le mani, small blind/big blind configurabili e seed riproducibile.
- Avanzamento di una mano alla volta o in batch fino a 10.000 mani per chiamata.
- Snapshot immutabili con stack correnti, profili, numero di mani e stato del tavolo.
- Reset della sessione con ripristino degli stack e ripetizione deterministica della sequenza.
- Renderer HTML responsive per board, piatto, giocatori, stack e cronologia delle azioni dell'ultima mano.
- Le carte private vengono mostrate solo per i giocatori non foldati quando la mano arriva allo showdown; le carte dei giocatori che hanno foldato restano nascoste.

## API essenziale

~~~python
from simulation.holdem import PlayerSpec
from training import TrainingTable, render_training_table_html

table = TrainingTable([
    PlayerSpec("hero", 100, "balanced"),
    PlayerSpec("tight", 100, "tight"),
    PlayerSpec("aggressive", 100, "aggressive"),
], small_blind="0.5", big_blind=1, seed=42)

hand = table.play_next_hand()       # una mano
snapshot = table.snapshot()         # stato aggiornato del tavolo
html = render_training_table_html(snapshot)
# L'applicazione chiamante può salvare html come file .html e aprirlo nel browser.
~~~

## Limiti attuali

- H1 è una base di simulazione e visualizzazione: gli agenti giocano automaticamente usando i profili esistenti. Non è ancora una modalità human-vs-AI con input manuale di fold/check/call/bet/raise.
- Il renderer visualizza uno snapshot; non incorpora un server o un motore JavaScript per comandare la simulazione dal browser.
- Le decisioni dei profili sono euristiche del simulatore, non una strategia GTO né un modello addestrato.
- Nessun accesso a client poker, tavoli live, OCR, overlay, RTA o automazione di puntate.

## Verifica

GitHub Actions run [46250480796](https://github.com/matteobroccolucci/POKER-AI-K7/actions/runs/46250480796): full regression su Ubuntu e Python 3.12.16, **518 passed in 3.67s**. I test includono riproducibilità, reset, conservazione delle chips, limiti di configurazione, escaping HTML e occultamento delle carte private/foldate.
